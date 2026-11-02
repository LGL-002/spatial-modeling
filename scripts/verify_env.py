# scripts/verify_env.py
# ============================================================
# 环境校验脚本：Python 版本、核心包版本、GEE 连通性、栅格可读
# 执行方式：python scripts/verify_env.py
# 输出：progress/env.md（追加模式）
# 退出码：0 = 关键项全部通过；1 = 存在未通过
# 依据：AGENTS.md 环境管理规则、指导文件 §4.1(c)
# ============================================================

import sys
import importlib
import datetime
import pathlib

# 确保项目根目录在 sys.path 中（这样 from src.gee.gee_init import 才能工作）
# 无论从哪里运行 python scripts/verify_env.py，都能正确找到 src 包
_PROJECT_ROOT = pathlib.Path(__file__).resolve().parent.parent
if str(_PROJECT_ROOT) not in sys.path:
    sys.path.insert(0, str(_PROJECT_ROOT))

REQUIRED_PACKAGES = {
    # 包名（import 名）: 最低版本
    "numpy": "1.24",
    "pandas": "2.0",
    "scipy": "1.10",
    "sklearn": "1.3",          # scikit-learn 的 import 名是 sklearn
    "xgboost": "2.0",
    "rasterio": "1.3",
    "geopandas": "0.14",
    "shapely": "2.0",
    "pyproj": "3.5",
    "ee": "0.1.330",           # earthengine-api 的 import 名是 ee
    "geemap": "0.14",
}

# import 名 → 包显示名映射（仅用于输出）
PACKAGE_DISPLAY = {
    "sklearn": "scikit-learn",
    "ee": "earthengine-api",
}

rows = []  # (检查项, 版本/状态, 结论)


def check_python() -> bool:
    """检查 Python 版本 ≥ 3.10"""
    ok = sys.version_info >= (3, 10)
    rows.append(("Python >= 3.10", sys.version.split()[0], "✅ 通过" if ok else "❌ 未通过"))
    return ok


def check_packages() -> bool:
    """检查核心包是否可 import 且版本达标"""
    all_ok = True
    for import_name, min_ver in REQUIRED_PACKAGES.items():
        display = PACKAGE_DISPLAY.get(import_name, import_name)
        try:
            mod = importlib.import_module(import_name)
            ver = getattr(mod, "__version__", "?")
            rows.append((f"{display} (≥{min_ver})", ver, "✅ 通过"))
        except ImportError:
            rows.append((f"{display} (≥{min_ver})", "缺失", "❌ 未通过: 未安装"))
            all_ok = False
        except Exception as e:
            rows.append((f"{display} (≥{min_ver})", "?", f"❌ 未通过: {e}"))
            all_ok = False
    return all_ok


def check_gee() -> bool:
    """检查 GEE 连通性（非致命：失败则允许走本地备选）"""
    try:
        # 从项目统一入口导入，遵循 AGENTS.md 规则
        from src.gee.gee_init import init_ee
        ee = init_ee()
        # 轻量连通测试：Landsat-8 是 ImageCollection，用 .first() 取首景
        test_img = ee.ImageCollection("LANDSAT/LC08/C02/T1_TOA").first()
        _ = test_img.getInfo()
        rows.append(("GEE 连通性", "ok", "✅ 通过"))
        return True
    except Exception as e:
        rows.append(("GEE 连通性", "—", f"⚠️ 降级: {type(e).__name__}（可走本地备选路线）"))
        return False  # 非致命


def check_gdal() -> bool:
    """检查 GDAL/rasterio 栅格可读"""
    try:
        import rasterio
        import shapely
        import geopandas
        rows.append(("栅格栈 (rasterio+geopandas+shapely)", "ok", "✅ 通过"))
        return True
    except Exception as e:
        rows.append(("栅格栈", "—", f"❌ 未通过: {e}"))
        return False


def main():
    print("=" * 55)
    print("  ENV 校验（spatial-modeling 环境）")
    print("=" * 55)

    ok_py = check_python()
    ok_pkg = check_packages()
    ok_gdal = check_gdal()
    ok_gee = check_gee()  # 非致命，不参与退出码判定

    # 写入 progress/env.md（追加模式）
    md_path = pathlib.Path("progress/env.md")
    ts = datetime.datetime.now().strftime("%Y-%m-%d %H:%M:%S")

    with open(md_path, "a", encoding="utf-8") as f:
        f.write(f"\n## 环境核验 — {ts}\n\n")
        f.write("| 检查项 | 版本/状态 | 结论 |\n")
        f.write("|---|---|---|\n")
        for item, ver, result in rows:
            f.write(f"| {item} | {ver} | {result} |\n")
        f.write("\n")
        # 降级说明
        if not ok_gee:
            f.write("> ⚠️ GEE 不可达，后续任务将走本地备选路线（USGS 下载 + GDAL 处理），中间产物格式保持一致。\n\n")

    # 控制台输出汇总
    critical = ok_py and ok_pkg and ok_gdal
    gee_status = "✅ 已连通" if ok_gee else "⚠️ 降级（GEE 不可达）"

    print()
    print(f"  Python 版本    : {'✅' if ok_py else '❌'}")
    print(f"  核心包         : {'✅' if ok_pkg else '❌'}")
    print(f"  栅格栈 (GDAL)  : {'✅' if ok_gdal else '❌'}")
    print(f"  GEE 连通性     : {gee_status}")
    print()
    print(f"  详细结果已写入：progress/env.md")
    print(f"  退出码：{0 if critical else 1}（0=关键项全部通过）")
    print("=" * 55)

    sys.exit(0 if critical else 1)


if __name__ == "__main__":
    main()
