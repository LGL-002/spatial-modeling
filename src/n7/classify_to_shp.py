"""N7 两期分类栅格转矢量（shapefile）：按 1—4 类掩膜、逐类 dissolve。

口径：
    只保留 class_code ∈ {1,2,3,4}；0（研究区外/未分类）与 255（CVA 图斑口径的 NoData）
    均不进入矢量，因此不产生“未分类”要素。
    逐类 dissolve 后每期输出 4 个要素（多部件要素合法），字段为 class_code、
    class_name、area_km2；坐标系沿用源栅格的 EPSG:32648。

运行：
    python src/n7/classify_to_shp.py                    # 两期全跑，输出到 result/vector/
    python src/n7/classify_to_shp.py --period 2021      # 只跑一期
"""

from __future__ import annotations

import argparse
import logging
from pathlib import Path

import geopandas as gpd
import numpy as np
import rasterio
from rasterio import features
from shapely.geometry import shape as to_shape
from shapely.ops import unary_union

LOGGER = logging.getLogger(__name__)

ROOT = Path(__file__).resolve().parents[2]
CLASSES = (1, 2, 3, 4)
CLASS_NAMES = {1: "urban", 2: "vegetation", 3: "cropland", 4: "water"}
PERIOD_RASTERS = {
    "1992": ROOT / "result/classify/classify_1992_rf_v1_A.tif",
    "2021": ROOT / "result/classify/classify_2021_rf_v1_A.tif",
}
OUT_DIR = ROOT / "result/vector"
AREA_TOL = 1e-6  # dissolve 后面积与像元面积之比的允许相对偏差


def valid_mask(arr: np.ndarray, classes: tuple[int, ...] = CLASSES) -> np.ndarray:
    """返回 1—4 类的布尔掩膜；0 与 255 一律视为非分类区。"""
    mask = np.isin(arr, classes)
    if not mask.any():
        raise ValueError("栅格中没有 1—4 类像元，无法矢量化")
    return mask


def polygonize_by_class(arr: np.ndarray, transform, classes: tuple[int, ...] = CLASSES,
                        mask: np.ndarray | None = None) -> dict[int, list]:
    """按类别收集面几何；返回 {类别编码: [几何, ...]}。"""
    if mask is None:
        mask = valid_mask(arr, classes)
    groups: dict[int, list] = {c: [] for c in classes}
    for geom, value in features.shapes(arr, mask=mask, transform=transform):
        code = int(value)
        if code in groups:
            # rasterio 1.4 的 shapes() 返回 GeoJSON 字典，需转 shapely 几何
            groups[code].append(geom if hasattr(geom, "area") else to_shape(geom))
    return groups


def dissolve_by_class(groups: dict[int, list], crs, expect_km2: float | None = None,
                      classes: tuple[int, ...] = CLASSES) -> gpd.GeoDataFrame:
    """逐类合并相邻面，输出 4 行要素；面积与像元面积核对。"""
    rows = []
    for code in classes:
        geoms = groups.get(code) or []
        if not geoms:
            continue
        geom = unary_union(geoms)
        rows.append({
            "class_code": code,
            "class_name": CLASS_NAMES[code],
            "area_km2": round(geom.area / 1e6, 6),
            "n_patch": len(geoms),
            "geometry": geom,
        })
    if not rows:
        raise ValueError("没有任何类别可并入矢量")
    gdf = gpd.GeoDataFrame(rows, geometry="geometry", crs=crs)
    if expect_km2:
        total = float(gdf.geometry.area.sum()) / 1e6
        assert abs(total - expect_km2) / expect_km2 < AREA_TOL, "dissolve 后面积与像元面积不符"
    return gdf


def raster_to_vector(raster_path: Path, out_shp: Path,
                     classes: tuple[int, ...] = CLASSES) -> gpd.GeoDataFrame:
    """单期分类栅格 -> shapefile（逐类 dissolve）。"""
    with rasterio.open(raster_path) as ds:
        arr = ds.read(1)
        transform, crs = ds.transform, ds.crs
    pixel_area_km2 = abs(transform.a * transform.e) / 1e6
    mask = valid_mask(arr, classes)
    counts = {c: int((arr == c).sum()) for c in classes}
    LOGGER.info("%s：有效像元 %d，各类 %s，像元面积 %.6f km²",
                raster_path.name, int(mask.sum()), counts, pixel_area_km2)
    groups = polygonize_by_class(arr, transform, classes, mask)
    gdf = dissolve_by_class(groups, crs, int(mask.sum()) * pixel_area_km2, classes)
    out_shp.parent.mkdir(parents=True, exist_ok=True)
    gdf.to_file(out_shp, driver="ESRI Shapefile", encoding="utf-8")
    LOGGER.info("%s：%d 个要素，面积合计 %.4f km²", out_shp.name, len(gdf),
                float(gdf["area_km2"].sum()))
    return gdf


def build(periods: tuple[str, ...] = ("1992", "2021"), out_dir: Path = OUT_DIR) -> list[Path]:
    """按期次批量输出，返回生成的 shp 路径列表。"""
    made = []
    for period in periods:
        raster = PERIOD_RASTERS[period]
        if not raster.exists():
            raise FileNotFoundError(f"缺少分类栅格 {raster}")
        out_shp = out_dir / f"classify_{period}_rf_v1_A.shp"
        raster_to_vector(raster, out_shp)
        made.append(out_shp)
    return made


def _cli() -> None:
    parser = argparse.ArgumentParser(description="N7 两期分类栅格转矢量（逐类 dissolve）")
    parser.add_argument("--period", default="all", choices=("all", "1992", "2021"))
    parser.add_argument("--out-dir", default=str(OUT_DIR))
    args = parser.parse_args()
    logging.basicConfig(level=logging.INFO, format="%(levelname)s %(message)s")
    periods = ("1992", "2021") if args.period == "all" else (args.period,)
    for path in build(periods, Path(args.out_dir)):
        LOGGER.info("已输出 %s", path)


if __name__ == "__main__":
    import sys
    if len(sys.argv) > 1:
        _cli()
    else:  # 纯断言冒烟块：合成 4×4 栅格，两类各 4 像元，0 与 255 不计
        from rasterio.transform import from_origin

        demo = np.array([[1, 1, 0, 255],
                         [1, 1, 0, 255],
                         [2, 2, 2, 255],
                         [0, 2, 2, 255]], dtype="uint8")
        tr = from_origin(417600.0, 3399060.0, 30, 30)
        m = valid_mask(demo)
        assert int(m.sum()) == 9
        groups = polygonize_by_class(demo, tr, mask=m)
        frame = dissolve_by_class(groups, "EPSG:32648", 9 * 900 / 1e6)
        assert list(frame["class_code"]) == [1, 2] and len(frame) == 2
        assert abs(frame["area_km2"].sum() - 9 * 900 / 1e6) < 1e-9
        try:
            valid_mask(np.zeros((3, 3), dtype="uint8"))
            raise AssertionError("全 0 栅格应抛 ValueError")
        except ValueError:
            pass
