"""A-N6-0 分类栅格推理的 pytest 用例。"""

from __future__ import annotations

import sys
from pathlib import Path

import geopandas as gpd
import joblib
import numpy as np
import pandas as pd
import pytest
import rasterio
from rasterio.transform import from_origin
from shapely.geometry import Polygon

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "src" / "n6"))

import infer_rf  # noqa: E402


class DummyEstimator:
    """返回固定编码的轻量模型，用于合成数据测试。"""

    def __init__(self, value: int = 0, n_features: int = 14):
        self.value = value
        self.n_features_in_ = n_features

    def predict(self, x: np.ndarray) -> np.ndarray:
        return np.full(x.shape[0], self.value, dtype=np.int16)


def make_stack(path: Path) -> None:
    profile = {
        "driver": "GTiff",
        "dtype": "float32",
        "nodata": infer_rf.NODATA,
        "width": 2,
        "height": 2,
        "count": infer_rf.N_BANDS,
        "crs": "EPSG:32648",
        "transform": from_origin(0, 2, 1, 1),
    }
    data = np.ones((infer_rf.N_BANDS, 2, 2), dtype=np.float32)
    data[0, 0, 1] = infer_rf.NODATA
    with rasterio.open(path, "w", **profile) as dst:
        dst.write(data)


def make_samples_and_predictions(tmp_path: Path) -> tuple[Path, Path]:
    samples = pd.DataFrame({
        "point_id": ["p1", "p2", "p3", "p4"],
        "class_code": [1, 2, 3, 4],
        "split": ["valid", "valid", "valid", "train"],
        "pixel_row": [0, 1, 1, 0],
        "pixel_col": [0, 0, 1, 1],
    })
    predictions = pd.DataFrame({
        "point_id": ["p1", "p2", "p3"],
        "pred_code": [1, 1, 1],
    })
    sample_path = tmp_path / "samples.csv"
    prediction_path = tmp_path / "predictions.csv"
    samples.to_csv(sample_path, index=False)
    predictions.to_csv(prediction_path, index=False)
    return sample_path, prediction_path


@pytest.mark.parametrize(
    "block, expected",
    [
        (np.ones((3, 14), dtype=np.float32), [1, 1, 1]),
        (
            np.array(
                [[1.0] * 14, [infer_rf.NODATA] + [1.0] * 13, [np.nan] + [1.0] * 13],
                dtype=np.float32,
            ),
            [1, 0, 0],
        ),
    ],
)
def test_infer_block_masks_invalid(block: np.ndarray, expected: list[int]) -> None:
    result = infer_rf.infer_block(DummyEstimator(0), block)
    assert result.dtype == np.uint8
    assert result.tolist() == expected


def test_infer_block_empty() -> None:
    result = infer_rf.infer_block(DummyEstimator(0), np.empty((0, 14), dtype=np.float32))
    assert result.shape == (0,)
    assert result.dtype == np.uint8


def test_infer_block_rejects_wrong_bands() -> None:
    with pytest.raises(ValueError, match="块形状"):
        infer_rf.infer_block(DummyEstimator(0), np.ones((2, 13), dtype=np.float32))


def test_infer_block_rejects_out_of_range() -> None:
    with pytest.raises(ValueError, match="0—3"):
        infer_rf.infer_block(DummyEstimator(4), np.ones((1, 14), dtype=np.float32))


def test_build_output_profile() -> None:
    source = {
        "driver": "GTiff",
        "dtype": "float32",
        "nodata": infer_rf.NODATA,
        "width": 2,
        "height": 2,
        "count": 14,
        "crs": "EPSG:32648",
        "transform": from_origin(0, 2, 1, 1),
        "tiled": False,
    }
    profile = infer_rf.build_output_profile(source)
    assert profile["count"] == 1
    assert profile["dtype"] == "uint8"
    assert profile["nodata"] == 0
    assert profile["width"] == 2
    assert profile["height"] == 2
    assert profile["crs"] == "EPSG:32648"
    assert profile["transform"] == source["transform"]


def test_infer_raster_and_validate(tmp_path: Path) -> None:
    stack = tmp_path / "stack.tif"
    model = tmp_path / "model.joblib"
    output = tmp_path / "classify.tif"
    make_stack(stack)
    joblib.dump(DummyEstimator(0), model)

    stats = infer_rf.infer_raster(model, stack, output)
    assert stats["counts"] == [1, 3, 0, 0, 0]

    check = infer_rf.validate_raster(output, stack)
    assert check["valid_pixels"] == 3
    assert check["counts"] == [1, 3, 0, 0, 0]
    assert check["dtype"] == "uint8"
    assert check["nodata"] == 0

    with rasterio.open(output) as dst:
        array = dst.read(1)
    assert array.tolist() == [[1, 0], [1, 1]]


def test_infer_raster_with_boundary_mask(tmp_path: Path) -> None:
    stack = tmp_path / "stack.tif"
    model = tmp_path / "model.joblib"
    output = tmp_path / "classify.tif"
    boundary = tmp_path / "boundary.gpkg"
    make_stack(stack)
    joblib.dump(DummyEstimator(0), model)
    gpd.GeoDataFrame(
        geometry=[Polygon([(0, 0), (1, 0), (1, 2), (0, 2)])],
        crs="EPSG:32648",
    ).to_file(boundary, driver="GPKG")

    stats = infer_rf.infer_raster(model, stack, output, boundary_path=boundary)
    assert stats["counts"] == [2, 2, 0, 0, 0]
    check = infer_rf.validate_raster(output, stack, boundary_path=boundary)
    assert check["valid_pixels"] == 2
    assert check["counts"] == [2, 2, 0, 0, 0]

    with rasterio.open(output) as dst:
        array = dst.read(1)
    assert array.tolist() == [[1, 0], [1, 0]]


def test_validate_points_matches(tmp_path: Path) -> None:
    stack = tmp_path / "stack.tif"
    model = tmp_path / "model.joblib"
    output = tmp_path / "classify.tif"
    make_stack(stack)
    joblib.dump(DummyEstimator(0), model)
    infer_rf.infer_raster(model, stack, output)
    sample_path, prediction_path = make_samples_and_predictions(tmp_path)

    result = infer_rf.validate_points(
        output, sample_path, prediction_path, expected_n=3, per_class=None
    )
    assert result["n"] == 3
    assert result["matches"] == 3
    assert result["mismatch_count"] == 0


def test_validate_points_reports_mismatch(tmp_path: Path) -> None:
    stack = tmp_path / "stack.tif"
    model = tmp_path / "model.joblib"
    output = tmp_path / "classify.tif"
    make_stack(stack)
    joblib.dump(DummyEstimator(0), model)
    infer_rf.infer_raster(model, stack, output)
    sample_path, prediction_path = make_samples_and_predictions(tmp_path)
    predictions = pd.read_csv(prediction_path)
    predictions.loc[predictions["point_id"] == "p3", "pred_code"] = 2
    predictions.to_csv(prediction_path, index=False)

    result = infer_rf.validate_points(
        output, sample_path, prediction_path, expected_n=3, per_class=None
    )
    assert result["matches"] == 2
    assert result["mismatch_count"] == 1


def test_infer_raster_rejects_wrong_feature_count(tmp_path: Path) -> None:
    stack = tmp_path / "stack.tif"
    model = tmp_path / "model.joblib"
    output = tmp_path / "classify.tif"
    make_stack(stack)
    joblib.dump(DummyEstimator(0, n_features=13), model)
    with pytest.raises(ValueError, match="特征"):
        infer_rf.infer_raster(model, stack, output)


if __name__ == "__main__":
    raise SystemExit(pytest.main([__file__, "-v"]))
