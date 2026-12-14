# tests/test_cva_change.py
# N6 CVA 用例：归一化范围、NoData 传播、阈值分位、均值降采样、异常输入。
import sys
from pathlib import Path

import numpy as np
import pytest

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))

from src.analysis.cva_change import (  # noqa: E402
    NODATA_FEATURE,
    cva_change,
    normalize_band,
)


def _pair(seed=42, h=10, w=10, c=14, shift=0.0):
    rng = np.random.default_rng(seed)
    f92 = rng.normal(500, 50, size=(h, w, c)).astype(np.float32)
    f21 = (f92 + rng.normal(shift, 5, size=(h, w, c))).astype(np.float32)
    return f92, f21


def test_normalize_range():
    f92, _ = _pair()
    valid = np.ones(f92.shape[:2], dtype=bool)
    n = normalize_band(f92, valid)
    assert n.dtype == np.float32
    assert 0.0 <= n[valid].min() and n[valid].max() <= 1.0
    assert n[valid].min() == pytest.approx(0.0, abs=1e-6)
    assert n[valid].max() == pytest.approx(1.0, abs=1e-6)


def test_cva_output_shapes_and_codes():
    f92, f21 = _pair()
    intensity, change, thr = cva_change(f92, f21, quantile=0.9)
    assert intensity.shape == (10, 10) and change.shape == (10, 10)
    assert change.dtype == np.uint8
    assert set(np.unique(change)).issubset({0, 1})
    assert 0.0 < thr <= np.sqrt(14)


def test_cva_nodata_propagates():
    f92, f21 = _pair()
    f92[0, 0, :] = NODATA_FEATURE
    f21[5, 5, :] = NODATA_FEATURE
    intensity, change, _ = cva_change(f92, f21, quantile=0.8)
    assert intensity[0, 0] == 0.0 and change[0, 0] == 0
    assert intensity[5, 5] == 0.0 and change[5, 5] == 0
    assert np.count_nonzero(change) <= 100 - 2


def test_cva_identical_inputs_few_changes():
    f92, _ = _pair()
    intensity, change, thr = cva_change(f92, f92.copy(), quantile=0.9)
    assert thr == pytest.approx(0.0, abs=1e-6), "无差异阈值应为 0"
    assert np.count_nonzero(change) == 0, "完全相同不应有变化图斑"


def test_cva_change_fraction_matches_quantile():
    f92, f21 = _pair(shift=50.0)  # 大幅整体偏移
    _, change, _ = cva_change(f92, f21, quantile=0.9)
    ratio = np.count_nonzero(change) / change.size
    assert 0.05 <= ratio <= 0.12, f"变化比例应接近 10 分位，实为 {ratio:.3f}"


def test_cva_invalid_quantile_raises():
    f92, f21 = _pair()
    with pytest.raises(AssertionError, match="分位"):
        cva_change(f92, f21, quantile=1.5)
    with pytest.raises(AssertionError, match="分位"):
        cva_change(f92, f21, quantile=0.0)


def test_cva_shape_mismatch_raises():
    f92, f21 = _pair()
    with pytest.raises(AssertionError, match="shape"):
        cva_change(f92, f21[:8], quantile=0.9)


def test_cva_wrong_channels_raises():
    f92, f21 = _pair(c=13)
    with pytest.raises(AssertionError, match="14"):
        cva_change(f92, f21, quantile=0.9)


def test_cva_all_nodata_raises():
    f92 = np.full((4, 4, 14), NODATA_FEATURE, dtype=np.float32)
    with pytest.raises(AssertionError, match="交集为空"):
        cva_change(f92, f92.copy(), quantile=0.9)
