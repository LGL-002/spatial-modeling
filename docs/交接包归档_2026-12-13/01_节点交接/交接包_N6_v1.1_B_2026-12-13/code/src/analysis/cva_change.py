# src/analysis/cva_change.py
# ============================================================
# N6 CVA 变化检测：两期 14 维特征堆栈逐波段 Min-Max 归一化后求变化向量，
# 取 L2 模长为变化强度，按固定分位阈值（默认 90%，可复现、无需新依赖）输出变化图斑。
# 口径：2021 15m → 1992 30m 网格（2×2 均值，连续量）；两期有效（全波段非 -9999）交集。
# 要素词 cvaChange 为约定 §7.1 未列新词（ReadMe 待约定确认）。
# ============================================================
from __future__ import annotations

from pathlib import Path

import numpy as np
import rasterio

from src.analysis.common import FEATURE_1992, FEATURE_2021, ROOT

OUT_DIR = ROOT / "result" / "analysis"
NODATA_FEATURE = -9999.0
QUANTILE = 0.90
EPSG_CODE = 32648          # 输出 CRS 显式注册码（A 复核必改 1）
NODATA_OUT = 255           # 输出 NoData（0=未变化、1=变化、255=交集外；A 建议 1）


def normalize_band(x: np.ndarray, valid: np.ndarray) -> np.ndarray:
    """逐波段 Min-Max 归一化到 [0,1]（仅用该波段有效像元统计）；无效像元置 0。

    Args:
        x: (H, W, C) 特征。
        valid: (H, W) 有效像元掩膜。
    """
    assert x.ndim == 3 and valid.shape == x.shape[:2], "x 需 (H,W,C)、valid 需 (H,W)"
    out = np.zeros_like(x, dtype=np.float32)
    for b in range(x.shape[2]):
        v = x[..., b][valid]
        assert v.size > 0, "有效像元为空"
        lo, hi = float(v.min()), float(v.max())
        if hi > lo:
            out[..., b][valid] = (x[..., b][valid] - lo) / (hi - lo)
    return out


def cva_change(
    f92: np.ndarray, f21: np.ndarray, quantile: float = QUANTILE
) -> tuple[np.ndarray, np.ndarray, float]:
    """CVA：归一化后变化向量 L2 模长 + 分位阈值二值图斑。

    Args:
        f92 / f21: (H, W, 14) 特征，-9999 为 NoData。
        quantile: 变化阈值分位（默认 0.90）。

    Returns:
        (intensity, change, threshold)；intensity 无效处置 0，change 为 uint8 {0,1}。
    """
    assert f92.shape == f21.shape, "两期特征 shape 必须一致"
    assert f92.ndim == 3 and f92.shape[2] == 14, "需要 (H, W, 14)"
    assert 0.0 < quantile < 1.0, "分位须在 (0,1)"
    valid = np.all(f92 != NODATA_FEATURE, axis=2) & np.all(f21 != NODATA_FEATURE, axis=2)
    assert np.any(valid), "两期有效交集为空"
    n92 = normalize_band(f92, valid)
    n21 = normalize_band(f21, valid)
    diff = np.where(valid[..., None], n21 - n92, 0.0)
    intensity = np.linalg.norm(diff, axis=2).astype(np.float32)
    thr = float(np.quantile(intensity[valid], quantile))
    change = np.zeros(intensity.shape, dtype=np.uint8)
    change[valid & (intensity > thr)] = 1
    intensity[~valid] = 0.0
    return intensity, change, thr


def run(
    path_1992=FEATURE_1992, path_2021=FEATURE_2021,
    out_tif: Path | None = None, quantile: float = QUANTILE,
) -> tuple[np.ndarray, float]:
    """读取两期特征堆栈 → 重采样到 1992 30m 网格 → CVA → 写变化图斑 GeoTIFF。

    对齐口径：连续量双线性（2021 15m→30m；两期覆盖为奇数行差，用 reproject 而非块均值）；
    2021 覆盖不到的边缘像元置 NoData，在有效交集中自然排除。

    Returns:
        (change, threshold)；change 为 uint8 {0=未变化, 1=变化, 255=交集外 NoData}，
        已叠加两期分类有效交集掩膜（与转移矩阵口径闭合，A 复核必改 3）。
    """
    from rasterio.crs import CRS
    from rasterio.warp import Resampling, reproject

    from src.analysis.common import load_class_pair

    for p in (path_1992, path_2021):
        assert Path(p).exists(), f"特征堆栈未交付: {p}"
    with rasterio.open(path_1992) as ds92:
        a92 = ds92.read().transpose(1, 2, 0)
        transform = ds92.transform
        profile = ds92.profile.copy()
        dst_shape = (ds92.height, ds92.width)
        dst_transform, dst_crs = ds92.transform, ds92.crs
    with rasterio.open(path_2021) as ds21:
        a21 = ds21.read().transpose(1, 2, 0)
        src_transform, src_crs = ds21.transform, ds21.crs
    a21_al = np.full(dst_shape + (a21.shape[2],), NODATA_FEATURE, dtype=np.float32)
    for b in range(a21.shape[2]):
        reproject(
            source=a21[..., b], destination=a21_al[..., b],
            src_transform=src_transform, src_crs=src_crs,
            dst_transform=dst_transform, dst_crs=dst_crs,
            resampling=Resampling.bilinear, src_nodata=NODATA_FEATURE,
            dst_nodata=NODATA_FEATURE,
        )
    intensity, change, thr = cva_change(a92, a21_al, quantile)
    # 叠加两期分类有效交集：交集外一律 NoData=255（与转移矩阵口径闭合）
    _, _, cls_valid, _ = load_class_pair()
    assert change.shape == cls_valid.shape, "CVA 与分类网格 shape 必须一致"
    out = np.full(change.shape, NODATA_OUT, dtype=np.uint8)
    out[cls_valid] = change[cls_valid]
    change = out
    if out_tif is None:
        out_tif = OUT_DIR / "cvaChange_1992_2021_v1_B.tif"
    out_tif.parent.mkdir(parents=True, exist_ok=True)
    # 显式 EPSG 注册码（本机 PROJ db 冲突会使源 CRS 退化为 GeoKey 32767，A 必改 1）
    profile.update(count=1, dtype="uint8", nodata=NODATA_OUT, compress="deflate",
                   width=change.shape[1], height=change.shape[0],
                   transform=transform, crs=CRS.from_epsg(EPSG_CODE))
    with rasterio.open(out_tif, "w", **profile) as dst:
        dst.write(change, 1)
        dst.set_band_description(1, "cva_change_binary")
    return change, thr


def main() -> None:
    """冒烟：合成双期特征验证归一化、阈值与 NoData 传播。"""
    rng = np.random.default_rng(42)
    f92 = rng.normal(500, 50, size=(8, 8, 14)).astype(np.float32)
    f21 = f92 + rng.normal(0, 5, size=(8, 8, 14)).astype(np.float32)
    f92[0, 0, :] = NODATA_FEATURE
    intensity, change, thr = cva_change(f92, f21, quantile=0.75)
    assert intensity.shape == (8, 8) and change.dtype == np.uint8
    assert intensity[0, 0] == 0.0 and change[0, 0] == 0, "NoData 必须传播"
    assert set(np.unique(change)).issubset({0, 1}), "变化码只能 0/1"
    assert 0.0 < thr <= np.sqrt(14), "阈值应在模长值域内"


if __name__ == "__main__":
    main()
