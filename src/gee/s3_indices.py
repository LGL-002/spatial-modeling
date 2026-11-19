"""A-S3 第二步（S3-2）：计算四个指数并逐指数做量级自检。

指数口径按《数据与接口约定 v1》4.1：
NDVI=(NIR-RED)/(NIR+RED)、NDWI=(GREEN-NIR)/(GREEN+NIR)、
NDBI=(SWIR1-NIR)/(SWIR1+NIR)、MNDWI=(GREEN-SWIR1)/(GREEN+SWIR1)。

1992 期使用 30 m 合成影像；2021 期使用 15 m Brovey 融合影像。
统计在 90 m 抽样网格上进行，只用于量级自检，不作为验收值。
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
from s3_features import (INDEX_DEFS, build_indices,  # noqa: E402
                         build_period_images)

LOG_FILE = PROJECT_ROOT / "log" / "A-S3_indices_v1_A.txt"
STAT_SCALE = 90
TZ_CN = timezone(timedelta(hours=8))

LOG_FILE.parent.mkdir(parents=True, exist_ok=True)


def log(text=""):
    stamp = datetime.now(TZ_CN).strftime("%H:%M:%S")
    line = f"[{stamp}] {text}"
    print(line, flush=True)
    with LOG_FILE.open("a", encoding="utf-8") as fh:
        fh.write(line + "\n")


def region_stats(image, region):
    return image.reduceRegion(
        reducer=ee.Reducer.mean().combine(ee.Reducer.minMax(), sharedInputs=True),
        geometry=region, scale=STAT_SCALE, maxPixels=1e9, tileScale=4).getInfo()


def mask_ratio(image, region):
    return image.mask().reduceRegion(
        reducer=ee.Reducer.mean(), geometry=region, scale=STAT_SCALE,
        maxPixels=1e9, tileScale=4).getInfo()


def main():
    LOG_FILE.write_text("", encoding="utf-8")
    ee.Initialize(project=get_project_id())
    log("A-S3 第二步（S3-2）：四个指数的量级自检")
    log(f"GEE 项目：{get_project_id()}")
    log(f"统计网格：{STAT_SCALE} m；分母下限：1e-6")
    log("")

    region = load_region()
    ms1992, ms2021, fused2021, gain = build_period_images(region)
    log(f"2021 期 Brovey 增益复算：{gain:.4f}")
    log("")

    results = {}
    for period, source in ((1992, ms1992), (2021, fused2021)):
        idx = build_indices(source)
        names = idx.bandNames().getInfo()
        stats = region_stats(idx, region)
        ratios = mask_ratio(idx, region)

        log(f"===== {period} 期指数自检 =====")
        log(f"波段：{names}")
        log(f"{'指数':<8}{'均值':>10}{'最小':>10}{'最大':>10}{'有效%':>10}  判定")
        log("-" * 62)
        period_means = {}
        for name, _, _ in INDEX_DEFS:
            mean = stats.get(f"{name}_mean")
            vmin = stats.get(f"{name}_min")
            vmax = stats.get(f"{name}_max")
            ratio = ratios.get(name)
            if mean is None or vmin is None or vmax is None:
                log(f"{name:<8}{'--':>10}{'--':>10}{'--':>10}"
                    f"{(ratio or 0) * 100:>9.2f}%  无效")
                continue
            in_range = vmin >= -1.0001 and vmax <= 1.0001
            log(f"{name:<8}{mean:>10.4f}{vmin:>10.4f}{vmax:>10.4f}"
                f"{(ratio or 0) * 100:>9.2f}%  {'通过' if in_range else '超界'}")
            period_means[name] = mean
        results[period] = period_means
        log("")

    log("===== 两期均值对照 =====")
    log(f"{'指数':<8}{'1992':>10}{'2021':>10}{'差值':>10}")
    log("-" * 38)
    for name, _, _ in INDEX_DEFS:
        m92 = results.get(1992, {}).get(name)
        m21 = results.get(2021, {}).get(name)
        if m92 is None or m21 is None:
            log(f"{name:<8}{'--':>10}{'--':>10}{'--':>10}")
            continue
        log(f"{name:<8}{m92:>10.4f}{m21:>10.4f}{m21 - m92:>10.4f}")
    log("")
    log("说明：统计在 90 m 抽样网格上进行，仅用于检查量级与符号，不作为验收依据。")
    log("说明：2021 期融合值已截断到 [0, 1]，分母小于 1e-6 的像元按无效处理。")


if __name__ == "__main__":
    code = 0
    try:
        main()
    except Exception as exc:
        log(f"[错误] {type(exc).__name__}: {exc}")
        code = 1
    sys.exit(code)
