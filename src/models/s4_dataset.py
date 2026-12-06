"""A-S4 样本与特征堆栈装载模块。

职责：
- 读取两期样本 CSV，校验字段、类别编码、划分与期次；
- 打开 14 维特征堆栈，校验波段顺序、CRS 与 NoData；
- 按 pixel_row/pixel_col 抽样 14 维向量，校验越界、NoData 与像元中心偏差；
- 按 train/valid 切分，供 S4-3 至 S4-6 使用。

运行冒烟：python src/models/s4_dataset.py
"""

from __future__ import annotations

import tempfile
from dataclasses import dataclass
from pathlib import Path

import numpy as np
import pandas as pd
import rasterio
from pyproj import CRS

ROOT = Path(__file__).resolve().parents[2]
FEATURE_DIR = ROOT / "data" / "feature"
SAMPLE_DIR = ROOT / "data" / "sample"

PERIOD_PATHS = {
    1992: FEATURE_DIR / "1992_featureStack_v1_A.tif",
    2021: FEATURE_DIR / "2021_featureStack_v1_A.tif",
}
SAMPLE_PATHS = {
    1992: SAMPLE_DIR / "samples_1992_v1_B.csv",
    2021: SAMPLE_DIR / "samples_2021_v1_B.csv",
}

BAND_NAMES = (
    "BLUE", "GREEN", "RED", "NIR", "SWIR1", "SWIR2",
    "NDVI", "NDWI", "NDBI", "MNDWI",
    "GLCM_CON", "GLCM_ENT", "GLCM_HOM", "GLCM_VAR",
)
CLASS_CODES = (1, 2, 3, 4)
CLASS_NAMES = {1: "urban", 2: "vegetation", 3: "cropland", 4: "water"}
SPLITS = ("train", "valid")
REQUIRED_COLUMNS = (
    "point_id", "class_code", "class_name", "period", "split",
    "pixel_row", "pixel_col", "x_32648", "y_32648",
)
NODATA = -9999.0
CENTER_TOLERANCE_M = 1e-3


@dataclass(frozen=True)
class FeatureDataset:
    """一期样本及其 14 维特征。"""

    period: int
    X: np.ndarray
    y: np.ndarray
    samples: pd.DataFrame
    band_names: tuple[str, ...]
    transform: rasterio.Affine
    width: int
    height: int
    max_center_error_m: float


def load_samples(csv_path: str | Path, period: int | None = None) -> pd.DataFrame:
    """读取并校验样本 CSV。"""
    csv_path = Path(csv_path)
    if not csv_path.exists():
        raise FileNotFoundError(f"样本文件不存在: {csv_path}")
    df = pd.read_csv(csv_path)
    missing = [name for name in REQUIRED_COLUMNS if name not in df.columns]
    if missing:
        raise ValueError(f"样本缺少字段: {missing}")

    if df.empty:
        raise ValueError("样本为空")
    if df["point_id"].duplicated().any():
        dup = df.loc[df["point_id"].duplicated(), "point_id"].tolist()
        raise ValueError(f"point_id 重复: {dup[:5]}")

    periods = sorted(df["period"].unique().tolist())
    if len(periods) != 1 or periods[0] not in PERIOD_PATHS:
        raise ValueError(f"样本期次非法: {periods}")
    if period is not None and periods[0] != int(period):
        raise ValueError(f"样本期次与期望不符: 文件 {periods[0]}，期望 {period}")

    class_codes = df["class_code"].to_numpy()
    if not np.isin(class_codes, CLASS_CODES).all():
        bad = sorted(set(class_codes.tolist()) - set(CLASS_CODES))
        raise ValueError(f"class_code 非法: {bad}")

    for code, name in zip(class_codes, df["class_name"].astype(str)):
        if CLASS_NAMES.get(int(code)) != name:
            raise ValueError(
                f"class_name 与 class_code 不一致: class_code={code}, class_name={name}"
            )

    splits = df["split"].astype(str)
    if not splits.isin(SPLITS).all():
        bad = sorted(set(splits.tolist()) - set(SPLITS))
        raise ValueError(f"split 非法: {bad}")

    for col in ("pixel_row", "pixel_col"):
        values = pd.to_numeric(df[col], errors="coerce")
        if values.isna().any() or not np.equal(np.mod(values, 1), 0).all():
            raise ValueError(f"{col} 必须为非负整数")
        if (values < 0).any():
            raise ValueError(f"{col} 不得为负")
        df[col] = values.astype(np.int64)

    for col in ("x_32648", "y_32648"):
        values = pd.to_numeric(df[col], errors="coerce")
        if values.isna().any() or not np.isfinite(values).all():
            raise ValueError(f"{col} 必须是有限数值")
        df[col] = values.astype(float)

    df["class_code"] = df["class_code"].astype(int)
    df["period"] = df["period"].astype(int)
    return df.reset_index(drop=True)


def validate_raster(raster_path: str | Path) -> None:
    """校验特征堆栈的波段、CRS、数据类型与 NoData。"""
    raster_path = Path(raster_path)
    if not raster_path.exists():
        raise FileNotFoundError(f"特征堆栈不存在: {raster_path}")
    with rasterio.open(raster_path) as ds:
        if ds.count != len(BAND_NAMES):
            raise ValueError(f"波段数应为 {len(BAND_NAMES)}，实际 {ds.count}")
        descriptions = tuple(ds.descriptions)
        if descriptions != BAND_NAMES:
            raise ValueError(f"波段顺序不符: {descriptions}")
        if ds.dtypes[0] != "float32":
            raise ValueError(f"数据类型应为 float32，实际 {ds.dtypes[0]}")
        if ds.nodata is None or float(ds.nodata) != NODATA:
            raise ValueError(f"NoData 应为 {NODATA}，实际 {ds.nodata}")
        if not ds.crs:
            raise ValueError("特征堆栈缺少 CRS")
        epsg = ds.crs.to_epsg()
        if epsg is None:
            epsg = CRS.from_wkt(ds.crs.to_wkt()).to_epsg()
        if epsg != 32648:
            raise ValueError(f"CRS 应为 EPSG:32648，实际 {epsg}")


def pixel_center_errors(
    ds: rasterio.DatasetReader, samples: pd.DataFrame
) -> tuple[np.ndarray, np.ndarray]:
    """按行列反算像元中心，与样本 x/y 比较，返回 dx、dy（米）。"""
    t = ds.transform
    x_center = t.c + (samples["pixel_col"].to_numpy() + 0.5) * t.a
    y_center = t.f + (samples["pixel_row"].to_numpy() + 0.5) * t.e
    dx = np.abs(x_center - samples["x_32648"].to_numpy())
    dy = np.abs(y_center - samples["y_32648"].to_numpy())
    return dx, dy


def extract_features(
    raster_path: str | Path,
    samples: pd.DataFrame,
    period: int | None = None,
) -> FeatureDataset:
    """按行列抽取 14 维特征，返回一期数据集。"""
    validate_raster(raster_path)
    raster_path = Path(raster_path)
    period = int(period) if period is not None else int(samples["period"].iloc[0])
    if period not in PERIOD_PATHS:
        raise ValueError(f"未知期次: {period}")

    rows = samples["pixel_row"].to_numpy()
    cols = samples["pixel_col"].to_numpy()
    with rasterio.open(raster_path) as ds:
        bad = (rows < 0) | (rows >= ds.height) | (cols < 0) | (cols >= ds.width)
        if bad.any():
            idx = int(np.flatnonzero(bad)[0])
            raise ValueError(
                "样本行列越界: "
                f"point_id={samples['point_id'].iloc[idx]}, "
                f"row={rows[idx]}, col={cols[idx]}, "
                f"尺寸={ds.height}×{ds.width}"
            )
        dx, dy = pixel_center_errors(ds, samples)
        max_err = float(max(dx.max(), dy.max()))
        if max_err > CENTER_TOLERANCE_M:
            idx = int(np.argmax(np.maximum(dx, dy)))
            raise ValueError(
                "像元中心与样本坐标偏差超限: "
                f"point_id={samples['point_id'].iloc[idx]}, "
                f"偏差={max_err:.6f} m > {CENTER_TOLERANCE_M} m"
            )

        arr = ds.read()
        values = arr[:, rows, cols].T.astype(np.float64)
        if np.any(values == NODATA):
            idx = int(np.flatnonzero(values == NODATA)[0])
            point_id = samples["point_id"].iloc[idx // values.shape[1]]
            raise ValueError(f"样本落在 NoData({NODATA:g}): point_id={point_id}")
        if np.isnan(values).any() or np.isinf(values).any():
            raise ValueError("样本特征存在 NaN 或 Inf")
        band_names = tuple(ds.descriptions)
        return FeatureDataset(
            period=period,
            X=values,
            y=samples["class_code"].to_numpy(dtype=int),
            samples=samples.reset_index(drop=True),
            band_names=band_names,
            transform=ds.transform,
            width=ds.width,
            height=ds.height,
            max_center_error_m=max_err,
        )


def split_dataset(dataset: FeatureDataset, split: str) -> tuple[np.ndarray, np.ndarray]:
    """按 split 字段取 X、y。"""
    if split not in SPLITS:
        raise ValueError(f"未知划分: {split}")
    mask = dataset.samples["split"].astype(str).to_numpy() == split
    if not mask.any():
        raise ValueError(f"样本中没有 {split} 划分")
    return dataset.X[mask], dataset.y[mask]


def dataset_summary(dataset: FeatureDataset) -> dict:
    """返回点数、类别与划分分布。"""
    df = dataset.samples
    counts = (
        df.groupby(["class_code", "split"]).size().unstack(fill_value=0)
        .reindex(index=CLASS_CODES, columns=SPLITS, fill_value=0)
    )
    return {
        "period": dataset.period,
        "n": int(len(df)),
        "class_split_counts": counts.astype(int).to_dict(orient="index"),
        "height": dataset.height,
        "width": dataset.width,
        "max_center_error_m": dataset.max_center_error_m,
        "band_names": dataset.band_names,
    }


def _smoke() -> None:
    """纯断言冒烟：合成 14 波段小栅格与 4 点样本，验证抽取链路。"""
    from rasterio.transform import from_origin

    with tempfile.TemporaryDirectory(dir=ROOT / "log") as tmp:
        tmp_path = Path(tmp)
        tif = tmp_path / "stack.tif"
        transform = from_origin(500000.0, 3400000.0, 30.0, 30.0)
        data = np.arange(14 * 4 * 5, dtype=np.float32).reshape(14, 4, 5)
        with rasterio.open(
            tif, "w", driver="GTiff", height=4, width=5, count=14,
            dtype="float32", crs="EPSG:32648", transform=transform, nodata=NODATA,
        ) as ds:
            ds.write(data)
            for i, name in enumerate(BAND_NAMES, start=1):
                ds.set_band_description(i, name)

        rows = [0, 1, 2, 3]
        cols = [0, 1, 2, 4]
        xs = [transform.c + (c + 0.5) * transform.a for c in cols]
        ys = [transform.f + (r + 0.5) * transform.e for r in rows]
        samples = pd.DataFrame({
            "point_id": [f"p{i}" for i in range(4)],
            "class_code": [1, 2, 3, 4],
            "class_name": ["urban", "vegetation", "cropland", "water"],
            "period": [1992] * 4,
            "split": ["train", "train", "valid", "valid"],
            "pixel_row": rows,
            "pixel_col": cols,
            "x_32648": xs,
            "y_32648": ys,
        })
        dataset = extract_features(tif, samples)
        assert dataset.X.shape == (4, 14)
        assert dataset.y.tolist() == [1, 2, 3, 4]
        assert dataset.band_names == BAND_NAMES
        assert dataset.max_center_error_m <= CENTER_TOLERANCE_M
        X_train, y_train = split_dataset(dataset, "train")
        X_valid, y_valid = split_dataset(dataset, "valid")
        assert X_train.shape == (2, 14) and X_valid.shape == (2, 14)
        assert y_train.tolist() == [1, 2] and y_valid.tolist() == [3, 4]

        csv = tmp_path / "samples.csv"
        samples.to_csv(csv, index=False)
        loaded = load_samples(csv, period=1992)
        assert len(loaded) == 4
        assert loaded["pixel_row"].dtype == np.int64


if __name__ == "__main__":
    _smoke()
