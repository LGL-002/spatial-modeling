"""A-S3 第一步：S3-1 参数拍板的证据采集。

本脚本做两件事：
1. 在 GEE 内核对 glcmTexture 的输出波段名、波段数量与输入类型限制；
2. 统计两期 30 m NIR 的分位数与候选上界饱和比例。

输出 log/A-S3_params_v1_A.txt，供 progress/A-S3_params_v1_A.md 引用。
运行前需设置 GEE_PROJECT 与 HTTPS_PROXY；代理端口不写死。
"""

import os
import sys
from importlib.metadata import version
from pathlib import Path

_PROJ_DIR = Path(sys.prefix) / "Library" / "share" / "proj"
if _PROJ_DIR.exists():
    os.environ["PROJ_DATA"] = str(_PROJ_DIR)
    os.environ["PROJ_LIB"] = str(_PROJ_DIR)

import ee
import numpy as np
import rasterio

PROJECT_ROOT = Path(__file__).resolve().parents[2]
sys.path.insert(0, str(PROJECT_ROOT / "src" / "gee"))
from gee_init import get_project_id  # noqa: E402

LOG_FILE = PROJECT_ROOT / "log" / "A-S3_params_v1_A.txt"
NIR_FILES = {
    1992: PROJECT_ROOT / "data" / "processed" / "1992_L5_sr_v1_A.tif",
    2021: PROJECT_ROOT / "data" / "processed" / "2021_L8_sr_v1_A.tif",
}
THRESHOLDS = (0.4, 0.5, 0.6, 0.8)

lines = []


def log(text=""):
    print(text)
    lines.append(text)


def probe_glcm():
    ee.Initialize(project=get_project_id())
    log(f"GEE 项目：{get_project_id()}")
    log(f"earthengine-api：{version('earthengine-api')}")
    log("")

    proj30 = ee.Projection("EPSG:32648").atScale(30)
    img = (ee.Image.random(42).multiply(32).toInt()
           .rename("NIR").setDefaultProjection(proj30))

    for size in (1, 3):
        names = img.glcmTexture(size=size, average=True).bandNames().getInfo()
        log(f"glcmTexture(size={size}, average=true)：{len(names)} 个波段")
        log("  " + ", ".join(names))
    names = img.glcmTexture(size=1, average=False).bandNames().getInfo()
    log(f"glcmTexture(size=1, average=false)：{len(names)} 个波段")

    try:
        ee.Image.random(1).rename("NIR").setDefaultProjection(proj30) \
            .glcmTexture(size=1).bandNames().getInfo()
        log("浮点输入：未报错")
    except Exception as exc:
        log(f"浮点输入报错：{type(exc).__name__}: {str(exc)[:200]}")


def nir_stats():
    log("")
    log("30 m NIR 实测（band 4，按有限值统计）")
    log(f"{'期次':<6}{'有效像元':>10}{'最小':>9}{'p1':>8}{'p2':>8}"
        f"{'中位数':>9}{'p98':>8}{'p99':>8}{'最大':>9}")
    for period, path in NIR_FILES.items():
        with rasterio.open(path) as ds:
            arr = ds.read(4).astype("float64")
        valid = arr[np.isfinite(arr)]
        q = np.percentile(valid, [0, 1, 2, 50, 98, 99, 100])
        log(f"{period:<6}{valid.size:>10}{q[0]:>9.4f}{q[1]:>8.4f}{q[2]:>8.4f}"
            f"{q[3]:>9.4f}{q[4]:>8.4f}{q[5]:>8.4f}{q[6]:>9.4f}")
        for t in THRESHOLDS:
            log(f"  NIR > {t:.1f}：{(valid > t).mean() * 100:.4f}%")
    log("")
    log("说明：以上统计只用于 S3-1 选择拉伸上界，不作为特征堆栈验收值。")


def main():
    probe_glcm()
    nir_stats()


if __name__ == "__main__":
    LOG_FILE.parent.mkdir(parents=True, exist_ok=True)
    code = 0
    try:
        main()
    except Exception as exc:
        log(f"[错误] {type(exc).__name__}: {exc}")
        code = 1
    finally:
        LOG_FILE.write_text("\n".join(lines) + "\n", encoding="utf-8")
        print(f"日志已写入 {LOG_FILE}")
    sys.exit(code)
