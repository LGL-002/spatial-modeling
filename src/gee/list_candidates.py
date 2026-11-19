"""A-S2 第一步：输出两期候选影像清单。

清单字段：期次、影像 ID、成像日期、云量、WRS Path/Row、成像多边形覆盖率、区界内无云有效像元比例。
时窗与云量阈值取自《数据与接口约定 v1》3.2 节；日期区间为左闭右开。
运行前需设置 GEE_PROJECT 与 HTTPS_PROXY，脚本不写死端口与项目号。
"""

import os
import sys
from datetime import datetime, timedelta, timezone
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
LOG_FILE = PROJECT_ROOT / "log" / "A-S2_candidates_v1_A.txt"

# 数据集标识需人工核对：USGS Landsat Collection 2 Level 2 地表反射率
PERIODS = [
    {"period": 1992, "asset": "LANDSAT/LT05/C02/T1_L2",
     "start": "1992-05-01", "end": "1992-11-01", "cloud": 8},
    {"period": 2021, "asset": "LANDSAT/LC08/C02/T1_L2",
     "start": "2021-01-01", "end": "2021-05-01", "cloud": 8},
]
SCALE_VALID = 90          # 有效像元比例按 90 m 抽样，控制计算量
COVER_WARN = 95.0         # 覆盖率告警线，单位 %
TZ_CN = timezone(timedelta(hours=8))

lines = []


def log(text):
    print(text)
    lines.append(text)


def load_region():
    gdf = gpd.read_file(BOUNDARY)
    minx, miny, maxx, maxy = gdf.total_bounds
    region = ee.Geometry.Rectangle([minx, miny, maxx, maxy],
                                   proj="EPSG:32648", geodesic=False)
    return region, gdf.geometry.area.sum() / 1e6


def valid_fraction(image, region):
    """区界内未被填充、云、云影、雪污染的像元比例。"""
    qa = image.select("QA_PIXEL")
    bad = (qa.bitwiseAnd(1 << 0).neq(0)      # 填充
           .Or(qa.bitwiseAnd(1 << 1).neq(0))  # 膨胀云
           .Or(qa.bitwiseAnd(1 << 3).neq(0))  # 云
           .Or(qa.bitwiseAnd(1 << 4).neq(0))  # 云影
           .Or(qa.bitwiseAnd(1 << 5).neq(0))) # 雪
    valid = bad.Not().rename("valid")
    value = valid.reduceRegion(
        reducer=ee.Reducer.mean(), geometry=region, scale=SCALE_VALID,
        maxPixels=1e9, tileScale=4).get("valid")
    return (value.getInfo() or 0.0) * 100


def footprint_fraction(image, region):
    """成像多边形与区界的相交面积占区界面积的比例。"""
    inter = image.geometry().intersection(region, 10)
    return inter.area(10).divide(region.area(10)).multiply(100).getInfo()


def main():
    ee.Initialize(project=get_project_id())
    log(f"GEE 项目：{get_project_id()}")
    region, area_km2 = load_region()
    log(f"研究区：龙泉驿区边界 v1，{area_km2:.2f} km²")
    log("")

    for cfg in PERIODS:
        coll = (ee.ImageCollection(cfg["asset"])
                .filterBounds(region)
                .filterDate(cfg["start"], cfg["end"])
                .sort("system:time_start"))
        scenes = coll.toList(coll.size())
        total = coll.size().getInfo()
        picked = coll.filter(ee.Filter.lt("CLOUD_COVER", cfg["cloud"])).size().getInfo()

        log(f"===== {cfg['period']} 期　{cfg['asset']} =====")
        log(f"时窗 {cfg['start']} 至 {cfg['end']}（不含端点），云量阈值 < {cfg['cloud']}%")
        log(f"时窗内共 {total} 景，符合阈值 {picked} 景")
        log("")
        header = (f"{'影像ID':<24}{'成像日期':<12}{'云量%':>6}"
                  f"{'Path':>6}{'Row':>5}{'覆盖%':>8}{'有效%':>8}  入选")
        log(header)
        log("-" * len(header))

        for i in range(total):
            img = ee.Image(scenes.get(i))
            info = img.getInfo()
            props = info["properties"]
            ms = props.get("system:time_start")
            date = datetime.fromtimestamp(ms / 1000, TZ_CN).strftime("%Y-%m-%d")
            cloud = props.get("CLOUD_COVER")
            path, row = props.get("WRS_PATH"), props.get("WRS_ROW")
            scene_id = props.get("system:index") or info["id"]
            cover = footprint_fraction(img, region)
            valid = valid_fraction(img, region)
            flag = "是" if cloud is not None and cloud < cfg["cloud"] else "否"
            log(f"{scene_id:<24}{date:<12}{cloud:>6.2f}{path:>6}{row:>5}"
                f"{cover:>8.2f}{valid:>8.2f}  {flag}")
            if cover < COVER_WARN:
                log(f"    ! 覆盖率低于 {COVER_WARN}%，该景不能单独覆盖全区")
        log("")

    log("说明：覆盖率与有效比例在 90 m 抽样网格上估算，用于筛选判断，不作为验收依据。")
    log("说明：1992 期 TM 无卷云波段，QA 掩膜统一使用 bit0/1/3/4/5，两期口径一致。")
    log("结论：清单仅完成筛选，是否放宽阈值或扩时窗由成员A 裁决。")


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
