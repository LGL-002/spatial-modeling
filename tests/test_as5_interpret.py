"""A-S5 判读辅助模块的 pytest 用例。

覆盖：
- 正常场景：指数公式、固定拉伸、逐点证据字段；
- 边界条件：零分母、常量波段、最后一行/列；
- 异常输入：缺字段、非法分层、越界、NoData。

运行：pytest tests/test_as5_interpret.py -v
或：  python tests/test_as5_interpret.py
"""

import math
import sys
from pathlib import Path

import numpy as np
import pandas as pd
import pytest

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "src" / "as5"))

import as5_interpret as interp  # noqa: E402


def test_safe_index_normal_and_zero_denominator():
    a = np.array([1.0, 2.0, 0.0])
    b = np.array([1.0, 2.0, 0.0])
    result = interp.safe_index(a, b)
    assert result[0] == pytest.approx(0.0)
    assert result[1] == pytest.approx(0.0)
    assert math.isnan(result[2])


def test_scale_band_constant_and_nan():
    band = np.array([0.0, 0.5, 1.0, np.nan])
    result = interp.scale_band(band, np.array([0.0, 1.0]))
    assert result[0] == pytest.approx(0.0)
    assert result[1] == pytest.approx(0.5)
    assert result[2] == pytest.approx(1.0)
    assert result[3] == pytest.approx(0.0)
    constant = interp.scale_band(np.array([2.0, 2.0]), np.array([2.0, 2.0]))
    assert np.array_equal(constant, np.zeros(2))


def test_point_evidence_fields_and_formula():
    rng = np.random.default_rng(42)
    sr = rng.random((6, 9, 9)) + 0.05
    evidence = interp.point_evidence(sr, 4, 4)
    required = {
        "BLUE", "GREEN", "RED", "NIR", "SWIR1", "SWIR2",
        "NDVI", "NDBI", "MNDWI", "NDWI", "bright",
        "n3_ndvi_mean", "n3_ndvi_std", "n5_ndvi_mean", "n5_ndvi_std",
    }
    assert required.issubset(evidence)
    nir, red = sr[3, 4, 4], sr[2, 4, 4]
    assert evidence["NDVI"] == pytest.approx((nir - red) / (nir + red))
    assert np.isfinite(list(evidence.values())).all()


def test_point_evidence_boundary_and_nodata():
    rng = np.random.default_rng(0)
    sr = rng.random((6, 9, 9)) + 0.1
    assert interp.point_evidence(sr, 0, 0)["NDVI"] == pytest.approx(
        (sr[3, 0, 0] - sr[2, 0, 0]) / (sr[3, 0, 0] + sr[2, 0, 0])
    )
    assert interp.point_evidence(sr, 8, 8)["NDVI"] == pytest.approx(
        (sr[3, 8, 8] - sr[2, 8, 8]) / (sr[3, 8, 8] + sr[2, 8, 8])
    )
    with pytest.raises(IndexError):
        interp.point_evidence(sr, 9, 4)
    with pytest.raises(IndexError):
        interp.point_evidence(sr, 4, -1)
    bad = sr.copy()
    bad[:, 4, 4] = -9999
    with pytest.raises(ValueError):
        interp.point_evidence(bad, 4, 4)


def test_global_stretch_shape_and_nodata_ignored():
    sr = np.zeros((3, 4, 4), dtype=np.float64)
    sr[0] = 1.0
    sr[0, 0, 0] = -9999
    sr[1] = np.arange(16).reshape(4, 4)
    stretch = interp.global_stretch(sr)
    assert stretch.shape == (3, 2)
    assert stretch[0, 0] == pytest.approx(1.0)
    assert stretch[1, 0] < stretch[1, 1]


def _frame_rows():
    return pd.DataFrame(
        {
            "sample_id": ["as5_1992_000", "as5_1992_001"],
            "stratum": ["urban", "cropland"],
            "pixel_row": [10, 20],
            "pixel_col": [30, 40],
            "x_32648": [1.0, 2.0],
            "y_32648": [3.0, 4.0],
        }
    )


def test_load_frame_normal(tmp_path):
    path = tmp_path / "frame.csv"
    _frame_rows().to_csv(path, index=False, encoding="utf-8-sig")
    frame = interp.load_frame(path)
    assert len(frame) == 2
    assert frame["pixel_row"].dtype == np.int64
    assert frame["stratum"].tolist() == ["urban", "cropland"]


@pytest.mark.parametrize(
    "mutator,message",
    [
        (lambda df: df.drop(columns=["stratum"]), "缺少字段"),
        (lambda df: df.assign(stratum="forest"), "分层非法"),
        (lambda df: pd.concat([df, df.iloc[[0]]], ignore_index=True), "重复"),
        (lambda df: df.assign(pixel_row=[1.5, 2]), "必须为整数"),
    ],
)
def test_load_frame_invalid(tmp_path, mutator, message):
    path = tmp_path / "frame.csv"
    mutator(_frame_rows()).to_csv(path, index=False, encoding="utf-8-sig")
    with pytest.raises(ValueError, match=message):
        interp.load_frame(path)


def test_load_frame_missing_file(tmp_path):
    with pytest.raises(FileNotFoundError):
        interp.load_frame(tmp_path / "missing.csv")


if __name__ == "__main__":
    sys.exit(pytest.main([__file__, "-v"]))
