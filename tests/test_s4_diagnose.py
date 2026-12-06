"""A-S4 特征诊断模块的 pytest 用例。

覆盖：
- 正常场景：分类统计、JM 矩阵对称性/值域、高相关对、城镇签名；
- 边界条件：两类 JM、相同分布 JM 为 0；
- 异常输入：维度、长度、波段数、类别编码与 NaN。

运行：pytest tests/test_s4_diagnose.py -v
或：  python tests/test_s4_diagnose.py
"""

import sys
from pathlib import Path

import numpy as np
import pytest

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "src" / "models"))

from s4_dataset import BAND_NAMES, CLASS_CODES  # noqa: E402
from s4_diagnose import (class_feature_stats, correlation_pairs,  # noqa: E402
                         diagnose_period, jm_matrix, urban_signature)


def make_data(n_per_class=30, seed=42):
    rng = np.random.default_rng(seed)
    X = rng.normal(size=(n_per_class * 4, 14))
    y = np.repeat(np.array(CLASS_CODES), n_per_class)
    X[y == 1, 6] += 0.5
    return X, y


def test_diagnose_normal():
    """正常场景：统计表、JM、相关对与城镇签名齐全。"""
    X, y = make_data()
    out = diagnose_period(X, y, BAND_NAMES)
    assert out["stats"].shape == (4 * 14, 8)
    assert set(out["stats"].columns) == {
        "class_code", "class_name", "feature", "mean", "std",
        "min", "median", "max",
    }
    assert out["jm"].shape == (4, 4)
    assert np.allclose(np.diag(out["jm"]), 0.0)
    assert np.allclose(out["jm"].to_numpy(), out["jm"].to_numpy().T)
    assert (out["jm"].to_numpy() >= 0).all()
    assert (out["jm"].to_numpy() <= np.sqrt(2) + 1e-12).all()
    assert out["urban"]["n_urban"] == 30


def test_jm_two_classes():
    """边界条件：只有两类时返回 2×2 矩阵。"""
    X, y = make_data()
    mask = np.isin(y, [1, 2])
    mat = jm_matrix(X[mask], y[mask])
    assert mat.shape == (2, 2)
    assert mat.index.tolist() == [1, 2]
    assert mat.iloc[0, 1] == pytest.approx(mat.iloc[1, 0])


def test_jm_identical_distribution_zero():
    """边界条件：两类分布完全相同时 JM 距离为 0。"""
    rng = np.random.default_rng(42)
    half = rng.normal(size=(30, 14))
    X = np.vstack([half, half])
    y = np.repeat([1, 2], 30)
    mat = jm_matrix(X, y)
    assert mat.iloc[0, 1] == pytest.approx(0.0, abs=1e-10)


def test_correlation_pairs_identifies_duplicate():
    """正常场景：完全相同的两列应被识别为高相关对。"""
    rng = np.random.default_rng(42)
    X = rng.normal(size=(120, 14))
    X[:, 1] = X[:, 0]
    y = np.repeat(np.array(CLASS_CODES), 30)
    pairs = correlation_pairs(X, BAND_NAMES, y, threshold=0.99)
    hit = pairs[(pairs.feature_a == "BLUE") & (pairs.feature_b == "GREEN")]
    assert len(hit) == 1
    assert hit.iloc[0]["r"] == pytest.approx(1.0)


def test_urban_signature_keys():
    """正常场景：城镇签名返回 NDVI/NDBI/MNDWI 与 NDBI 正值比例。"""
    X, y = make_data()
    sig = urban_signature(X, y, BAND_NAMES)
    for name in ("NDVI", "NDBI", "MNDWI"):
        assert name in sig
        assert "urban_mean" in sig[name] and "other_mean" in sig[name]
    assert "NDBI_positive_ratio_urban" in sig
    assert 0.0 <= sig["NDBI_positive_ratio_urban"] <= 1.0


def test_class_feature_stats_counts():
    """正常场景：每类每个特征一行。"""
    X, y = make_data(n_per_class=10)
    stats = class_feature_stats(X, y, BAND_NAMES)
    assert len(stats) == 4 * 14
    assert stats["class_code"].nunique() == 4


@pytest.mark.parametrize("X,y,bands,match", [
    (np.zeros(14), np.array([1]), BAND_NAMES, "二维"),
    (np.zeros((2, 14)), np.array([1]), BAND_NAMES, "长度不一致"),
    (np.zeros((2, 13)), np.array([1, 2]), BAND_NAMES, "维数"),
    (np.zeros((2, 14)), np.array([1, 9]), BAND_NAMES, "非法类别"),
    (np.full((2, 14), np.nan), np.array([1, 2]), BAND_NAMES, "NaN"),
])
def test_diagnose_invalid_inputs(X, y, bands, match):
    """异常输入：维度、长度、波段数、类别与 NaN 应报错。"""
    with pytest.raises(ValueError, match=match):
        diagnose_period(X, y, bands)


if __name__ == "__main__":
    sys.exit(pytest.main([__file__, "-v"]))
