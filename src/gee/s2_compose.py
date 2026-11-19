"""A-S2 第三步：QA_PIXEL 掩膜、中值合成、按边界裁切。

本文件同时作为后续步骤的共享模块，对外提供：
- load_region()        返回研究区几何
- build_composite(p)   返回指定期次的 30 m 六波段合成影像
直接运行本文件时执行自检并把统计写入 log/A-S2_composite_v1_A.txt。

波段语义固定为 BLUE、GREEN、RED、NIR、SWIR1、SWIR2，与约定 4.2 节一致。
数据集标识、波段名与 QA 位定义需人工核对：USGS Landsat Collection 2 Level 2。
运行前需设置 GEE_PROJECT 与 HTTPS_PROXY。
"""

import os
import sys
from pathlib import Path

# 隔离本机其它 PROJ 安装对 GDAL 的干扰
_PROJ_DIR = Path(sys.prefix) / "Library" / "share" / "proj"
if _PROJ_DIR.exists():
    os.environ["PROJ_DATA"] = str(_PROJ_DIR)
    os.environ["PROJ_LIB"] = str(_PROJ_DIR)

import ee
import geopandas as gpd

PROJECT_ROOT = Path(__file__).resolve().parents[2]
sys.path.insert(0, str(PROJECT_ROOT / "src" / "gee"))
from gee_init import get_project_id  # noqa: E402

BOUNDARY = PROJECT_ROOT / "data" / "raw" / "longquanyi_boundary_v1.shp"
LOG_FILE = PROJECT_ROOT / "log" / "A-S2_composite_v1_A.txt"

SEMANTIC = ["BLUE", "GREEN", "RED", "NIR", "SWIR1", "SWIR2"]

# 选景白名单：依据 log/A-S2_candidates_v1_A.txt 与第2次纪要
SCENES = {
    1992: {
        "asset": "LANDSAT/LT05/C02/T1_L2",
        "ids": ["LT05_129039_19920816", "LT05_129039_19920901"],
        "bands": ["SR_B1", "SR_B2", "SR_B3", "SR_B4", "SR_B5", "SR_B7"],
    },
    2021: {
        "asset": "LANDSAT/LC08/C02/T1_L2",
        "ids": ["LC08_129039_20210205", "LC08_129039_20210426"],
        "bands": ["SR_B2", "SR_B3", "SR_B4", "SR_B5", "SR_B6", "SR_B7"],
    },
}

# Collection 2 Level 2 地表反射率定标：DN * 0.0000275 - 0.2
SR_SCALE = 0.0000275
SR_OFFSET = -0.2

lines = []


def log(text=""):
    print(text)
    lines.append(text)


def load_region():
    """研究区面：以边界 v1 的几何作为裁切与统计范围。

    早先用外接框，导致边界外仍保留数据，不符合“按行政边界裁剪”的要求，
    2026-11-19 修正为边界面本身。
    """
    gdf = gpd.read_file(BOUNDARY)
    geom = gdf.geometry.union_all()
    return ee.Geometry(geom.__geo_interface__, proj="EPSG:32648", geodesic=False)


def mask_clouds(image):
    """掩膜填充、膨胀云、云、云影与雪；两期共用 bit0/1/3/4/5。"""
    qa = image.select("QA_PIXEL")
    bad = (qa.bitwiseAnd(1 << 0).neq(0)
           .Or(qa.bitwiseAnd(1 << 1).neq(0))
           .Or(qa.bitwiseAnd(1 << 3).neq(0))
           .Or(qa.bitwiseAnd(1 << 4).neq(0))
           .Or(qa.bitwiseAnd(1 << 5).neq(0)))
    return image.updateMask(bad.Not())


def build_composite(period, region):
    """返回指定期次的中值合成影像：30 m、六波段、反射率、已裁切。

    median() 生成的影像不带默认投影，必须显式设定，否则下游 reproject
    会按 1 度默认网格计算，导致融合退化。
    """
    cfg = SCENES[period]
    coll = (ee.ImageCollection(cfg["asset"])
            .filter(ee.Filter.inList("system:index", cfg["ids"]))
            .map(mask_clouds)
            .select(cfg["bands"], SEMANTIC)
            .map(lambda img: img.multiply(SR_SCALE).add(SR_OFFSET)))
    proj30 = ee.Projection("EPSG:32648").atScale(30)
    return coll.median().setDefaultProjection(proj30).clip(region)


def self_check(period, image, region):
    names = image.bandNames().getInfo()
    log(f"===== {period} 期合成自检 =====")
    log(f"波段：{names}")
    log(f"选景：{', '.join(SCENES[period]['ids'])}")

    stats = image.reduceRegion(
        reducer=ee.Reducer.mean().combine(ee.Reducer.minMax(), sharedInputs=True),
        geometry=region, scale=90, maxPixels=1e9, tileScale=4).getInfo()

    log(f"{'波段':<8}{'均值':>10}{'最小值':>10}{'最大值':>10}")
    log("-" * 40)
    for band in SEMANTIC:
        mean = stats.get(f"{band}_mean")
        vmin = stats.get(f"{band}_min")
        vmax = stats.get(f"{band}_max")
        log(f"{band:<8}{mean:>10.4f}{vmin:>10.4f}{vmax:>10.4f}")

    covered = image.select("BLUE").mask().reduceRegion(
        reducer=ee.Reducer.mean(), geometry=region, scale=90,
        maxPixels=1e9, tileScale=4).getInfo()
    ratio = list(covered.values())[0] if covered else None
    log(f"区界内有效像元比例：{ratio * 100:.2f}%" if ratio else "区界内有效像元比例：无法计算")
    log("")


def main():
    ee.Initialize(project=get_project_id())
    log(f"GEE 项目：{get_project_id()}")
    region = load_region()
    log("掩膜位：bit0 填充、bit1 膨胀云、bit3 云、bit4 云影、bit5 雪")
    log(f"反射率定标：DN × {SR_SCALE} + ({SR_OFFSET})")
    log("")

    for period in (1992, 2021):
        image = build_composite(period, region)
        self_check(period, image, region)

    log("说明：均值与极值在 90 m 抽样网格上统计，用于检查量级与异常，不作为验收依据。")
    log("说明：合成影像未落盘，导出与 NoData 设置在 S2-4、S2-5 执行。")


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
