# src/analysis/common.py
# ============================================================
# N6 共享工具：类别常量、两期分类栅格对齐（15m→30m 众数降采样）、
# 有效掩膜交集、街道矢量栅格化。
# 口径：统一到 1992 期 30 m 网格（同 origin，2021 为其 2 倍尺寸，整除）。
# ============================================================
from __future__ import annotations

from pathlib import Path

import geopandas as gpd
import numpy as np
import rasterio
from rasterio.features import rasterize

ROOT = Path(__file__).resolve().parents[2]

CLASS_CODES = (1, 2, 3, 4)          # 1 城镇 2 植被 3 耕地 4 水域
CLASS_NAMES = {1: "urban", 2: "vegetation", 3: "cropland", 4: "water"}
NODATA = 0
PIXEL_AREA_M2 = 900.0               # 30 m 像元面积
YEARS_SPAN = 2021 - 1992            # 29 年

RF_1992 = ROOT / "result" / "classify" / "classify_1992_rf_v1_A.tif"
RF_2021 = ROOT / "result" / "classify" / "classify_2021_rf_v1_A.tif"
TOWN_SHP = ROOT / "data" / "raw" / "longquanyi_town_v2.shp"
FEATURE_1992 = ROOT / "data" / "feature" / "1992_featureStack_v1_A.tif"
FEATURE_2021 = ROOT / "data" / "feature" / "2021_featureStack_v1_A.tif"

BLOCK = 2  # 15 m -> 30 m 为 2x2 像元块


def load_class_pair(
    path_1992: Path = RF_1992, path_2021: Path = RF_2021
) -> tuple[np.ndarray, np.ndarray, np.ndarray, rasterio.Affine]:
    """读取两期分类栅格并对齐到 1992 网格。

    对齐口径：2021 15m 用最近邻重采样到 1992 30m 网格（类别不用插值）。
    两期覆盖非严格 2 倍（2021 为 1909 奇数行），用 reproject 而非块抽样；
    2021 覆盖不到的边缘行置 0（NoData），在有效交集中自然排除。

    Returns:
        (cls_1992, cls_2021_aligned, valid_mask, transform)
        valid_mask 为两期均有效（>0）的像元。
    """
    from rasterio.warp import Resampling, reproject

    for p in (path_1992, path_2021):
        assert p.exists(), f"分类栅格未交付: {p}"
    with rasterio.open(path_1992) as ds92, rasterio.open(path_2021) as ds21:
        assert ds21.res[0] < ds92.res[0], "2021 应为更细分辨率"
        a92 = ds92.read(1)
        a21 = ds21.read(1)
        transform = ds92.transform
        a21_al = np.zeros_like(a92)
        reproject(
            source=a21, destination=a21_al,
            src_transform=ds21.transform, src_crs=ds21.crs,
            dst_transform=ds92.transform, dst_crs=ds92.crs,
            resampling=Resampling.nearest, src_nodata=0, dst_nodata=0,
        )
    valid = (a92 > NODATA) & (a21_al > NODATA)
    assert set(np.unique(a92[valid])).issubset(set(CLASS_CODES)), "1992 出现非法类别码"
    assert set(np.unique(a21_al[valid])).issubset(set(CLASS_CODES)), "2021 出现非法类别码"
    return a92, a21_al, valid, transform


def rasterize_towns(
    shp: Path = TOWN_SHP, shape: tuple[int, int] | None = None,
    transform: rasterio.Affine | None = None,
) -> tuple[np.ndarray, gpd.GeoDataFrame]:
    """街道边界栅格化（像元中心口径，all_touched=False），值为街道序号 1..N。

    Returns:
        (town_grid, towns_gdf)；town_grid 0 表示不在任何街道内。
    """
    assert shp.exists(), f"街道边界未交付: {shp}"
    towns = gpd.read_file(shp)
    assert towns.crs is not None and "UTM zone 48N" in towns.crs.to_wkt(), "街道边界 CRS 应为 32648"
    assert len(towns) > 0, "街道边界为空"
    if shape is None or transform is None:
        with rasterio.open(RF_1992) as ds:
            shape, transform = (ds.height, ds.width), ds.transform
    grid = rasterize(
        ((geom, idx + 1) for idx, geom in enumerate(towns.geometry.values)),
        out_shape=shape, transform=transform, fill=0, dtype=np.int16, all_touched=False,
    )
    return grid, towns


def mode_filter_3x3(arr: np.ndarray) -> np.ndarray:
    """3×3 邻域众数滤波（仅 >0 参与；全 0 邻域保持 0；平票取较小码）。"""
    assert arr.ndim == 2, "需要二维数组"
    h, w = arr.shape
    out = arr.copy()
    padded = np.pad(arr, 1, constant_values=0)
    for i in range(h):
        for j in range(w):
            win = padded[i:i + 3, j:j + 3].ravel()
            if arr[i, j] == NODATA:
                continue
            valid = win[win > NODATA]
            if valid.size < 5:      # 有效邻居不足半数，保持原值
                continue
            codes, counts = np.unique(valid, return_counts=True)
            out[i, j] = codes[np.argmax(counts)]
    return out


def main() -> None:
    """冒烟：合成数据验证邻域滤波与类别常量（无真实数据依赖）。"""
    f = mode_filter_3x3(np.array([[0, 0, 0], [0, 1, 0], [0, 0, 2]], dtype=np.uint8))
    assert f[1, 1] == 1, "中心应被邻域维持"
    assert set(CLASS_CODES) == {1, 2, 3, 4}
    assert PIXEL_AREA_M2 == 900.0 and YEARS_SPAN == 29


if __name__ == "__main__":
    main()
