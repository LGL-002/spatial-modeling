"""A-S3 第五步（S3-5）：按 1—14 顺序组装两期堆栈并逐列校验。

波段顺序以《数据与接口约定 v1》4.2 为准：
1—6 光谱、7—10 指数、11—14 GLCM 纹理。
本步只输出波段清单，不导出；导出在 S3-6。
运行前需设置 GEE_PROJECT 与 HTTPS_PROXY。
"""

import os
import sys
from datetime import datetime, timedelta, timezone
from pathlib import Path

_PROJ_DIR = Path(sys.prefix) / "Library" / "share" / "proj"
if _PROJ_DIR.exists():
    os.environ["PROJ_DATA"] = str(_PROJ_DIR)
    os.environ["PROJ_LIB"] = str(_PROJ_DIR)

import ee

PROJECT_ROOT = Path(__file__).resolve().parents[2]
sys.path.insert(0, str(PROJECT_ROOT / "src" / "gee"))
from gee_init import get_project_id  # noqa: E402
from s2_compose import load_region  # noqa: E402
from s3_features import (BAND_NAMES, build_period_images,  # noqa: E402
                         build_stack)

LOG_FILE = PROJECT_ROOT / "log" / "A-S3_stack_v1_A.txt"
TZ_CN = timezone(timedelta(hours=8))

SOURCES = {
    "BLUE": "光谱 / 1992 TM B1、2021 OLI B2（融合）",
    "GREEN": "光谱 / TM B2、OLI B3（融合）",
    "RED": "光谱 / TM B3、OLI B4（融合）",
    "NIR": "光谱 / TM B4、OLI B5（融合）",
    "SWIR1": "光谱 / TM B5、OLI B6（融合）",
    "SWIR2": "光谱 / TM B7、OLI B7（融合）",
    "NDVI": "指数 / (NIR-RED)/(NIR+RED)",
    "NDWI": "指数 / (GREEN-NIR)/(GREEN+NIR)",
    "NDBI": "指数 / (SWIR1-NIR)/(SWIR1+NIR)",
    "MNDWI": "指数 / (GREEN-SWIR1)/(GREEN+SWIR1)",
    "GLCM_CON": "纹理 / NIR 0—31，3×3，四方向平均",
    "GLCM_ENT": "纹理 / NIR 0—31，3×3，四方向平均",
    "GLCM_HOM": "纹理 / NIR 0—31，3×3，四方向平均",
    "GLCM_VAR": "纹理 / NIR 0—31，3×3，四方向平均",
}

LOG_FILE.parent.mkdir(parents=True, exist_ok=True)


def log(text=""):
    stamp = datetime.now(TZ_CN).strftime("%H:%M:%S")
    line = f"[{stamp}] {text}"
    print(line, flush=True)
    with LOG_FILE.open("a", encoding="utf-8") as fh:
        fh.write(line + "\n")


def main():
    LOG_FILE.write_text("", encoding="utf-8")
    ee.Initialize(project=get_project_id())
    log("A-S3 第五步（S3-5）：十四维堆栈波段清单")
    log(f"GEE 项目：{get_project_id()}")
    log("")

    region = load_region()
    ms1992, ms2021, fused2021, gain = build_period_images(region)
    log(f"2021 期 Brovey 增益复算：{gain:.4f}")
    log("")

    all_ok = True
    for period, ms, fused, scale in (
        (1992, ms1992, None, 30),
        (2021, ms2021, fused2021, 15),
    ):
        stack = build_stack(period, ms, fused)
        names = stack.bandNames().getInfo()
        nominal = stack.projection().nominalScale().getInfo()
        log(f"===== {period} 期堆栈 =====")
        log(f"波段数：{len(names)}　名义分辨率：{nominal} m　导出网格：{scale} m")
        log(f"{'序号':<4}{'名称':<10}{'来源与口径'}")
        log("-" * 78)
        for i, name in enumerate(names, start=1):
            want = BAND_NAMES[i - 1] if i <= len(BAND_NAMES) else "(多余)"
            mark = "" if name == want else f"  ! 应为 {want}"
            log(f"{i:<4}{name:<10}{SOURCES.get(name, '未知')}{mark}")
        if names != BAND_NAMES:
            log("  ! 波段顺序与约定 4.2 不一致")
            all_ok = False
        else:
            log("  波段顺序与约定 4.2 一致")
        try:
            types = stack.bandTypes().getInfo()
            log(f"波段类型：{types}")
        except Exception as exc:
            log(f"波段类型读取失败（不影响顺序校验）：{type(exc).__name__}: {exc}")
        log("")

    log(f"结论：{'两期波段清单均通过' if all_ok else '存在不一致，需修正'}")
    log("说明：本步只校验名称与顺序；数值范围、CRS 与 NoData 在 S3-8 校验。")


if __name__ == "__main__":
    code = 0
    try:
        main()
    except Exception as exc:
        log(f"[错误] {type(exc).__name__}: {exc}")
        code = 1
    sys.exit(code)
