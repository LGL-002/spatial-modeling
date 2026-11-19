"""A-S3 第三、四步（S3-3、S3-4）：NIR 拉伸、GLCM 四项纹理与 2021 重采样自检。

S3-3：NIR 按 0—0.5 拉伸并量化到 0—31，在 30 m 网格用
      glcmTexture({size: 1, average: true}) 计算四项纹理。
S3-4：2021 期纹理保持 30 m 计算，设最近邻重采样，导出网格为 15 m，
      使 3×3 窗口在两期均对应 90 m 地面距离。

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
from s3_features import (build_glcm, build_period_images,  # noqa: E402
                         proj30, stretch_nir)

LOG_FILE = PROJECT_ROOT / "log" / "A-S3_glcm_v1_A.txt"
STAT_SCALE = 90
GLCM_BANDS = ["GLCM_CON", "GLCM_ENT", "GLCM_HOM", "GLCM_VAR"]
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


def main():
    LOG_FILE.write_text("", encoding="utf-8")
    ee.Initialize(project=get_project_id())
    log("A-S3 第三、四步（S3-3、S3-4）：NIR 拉伸与 GLCM 自检")
    log(f"GEE 项目：{get_project_id()}")
    log(f"统计网格：{STAT_SCALE} m")
    log(f"NIR 拉伸：0.0—0.5，量化层级 0—31")
    log("GLCM 参数：size=1（3×3），average=true，四项取 contrast/ent/idm/var")
    log("计算网格：reproject 固定 30 m，避免 90 m 统计或 15 m 导出改写窗口")
    log("")

    region = load_region()
    ms1992, ms2021, _, gain = build_period_images(region)
    log(f"2021 期 Brovey 增益复算：{gain:.4f}")
    log("")

    for period, ms in ((1992, ms1992), (2021, ms2021)):
        q = stretch_nir(ms).setDefaultProjection(proj30())
        q_stats = region_stats(q, region)
        high = q.eq(31).reduceRegion(
            ee.Reducer.mean(), region, STAT_SCALE,
            maxPixels=1e9, tileScale=4).getInfo()
        low = q.eq(0).reduceRegion(
            ee.Reducer.mean(), region, STAT_SCALE,
            maxPixels=1e9, tileScale=4).getInfo()

        log(f"===== {period} 期 NIR 量化 =====")
        log(f"q 均值 {q_stats['NIR_mean']:.4f}  "
            f"最小 {q_stats['NIR_min']:.0f}  最大 {q_stats['NIR_max']:.0f}")
        log(f"q=0 比例 {list(low.values())[0] * 100:.4f}%  "
            f"q=31 比例 {list(high.values())[0] * 100:.4f}%")
        log("")

        tex = build_glcm(ms)
        names = tex.bandNames().getInfo()
        stats = region_stats(tex, region)
        log(f"===== {period} 期 GLCM 自检 =====")
        log(f"波段：{names}")
        log(f"{'纹理':<10}{'均值':>12}{'最小':>12}{'最大':>12}  判定")
        log("-" * 56)
        for band in GLCM_BANDS:
            mean = stats.get(f"{band}_mean")
            vmin = stats.get(f"{band}_min")
            vmax = stats.get(f"{band}_max")
            if mean is None:
                log(f"{band:<10}{'--':>12}{'--':>12}{'--':>12}  无效")
                continue
            if band == "GLCM_HOM":
                ok = vmin >= -1e-6 and vmax <= 1.0 + 1e-6
            else:
                ok = vmin >= -1e-6
            log(f"{band:<10}{mean:>12.4f}{vmin:>12.4f}{vmax:>12.4f}  "
                f"{'通过' if ok else '超界'}")
        log(f"计算网格：{tex.projection().nominalScale().getInfo()} m")
        log("")

    # S3-4：2021 期重采样设定
    tex2021 = build_glcm(ms2021)
    log("===== S3-4 2021 期 GLCM 重采样 =====")
    log(f"计算网格：{tex2021.projection().nominalScale().getInfo()} m")
    log("重采样方式：nearest（GEE 默认；resample() 仅支持 bilinear/bicubic，故不调用）")
    log("导出网格：15 m；3×3 窗口对应 90 m 地面距离")
    log("说明：1992 期保持 30 m，不做重采样。")
    log("")
    log("说明：统计在 90 m 抽样网格上进行，仅用于检查量级与值域，不作为验收依据。")
    log("说明：纹理边缘受云掩膜与边界裁切影响，最终有效像元以 S3-8 本地校验为准。")


if __name__ == "__main__":
    code = 0
    try:
        main()
    except Exception as exc:
        log(f"[错误] {type(exc).__name__}: {exc}")
        code = 1
    sys.exit(code)
