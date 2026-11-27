# tests/test_jm.py
# ============================================================
# N2-S4 JM 可分离性核心的单元测试（不依赖网络、真实数据、本机绝对路径）
# ============================================================
import sys
from pathlib import Path

import numpy as np
import pytest

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))

from src.sample import jm  # noqa: E402


@pytest.fixture
def rng():
    return np.random.RandomState(42)


def test_jm_separable_near_sqrt2(rng):
    """均值相距 5σ 的两类 JM 应接近 √2。"""
    X1 = rng.normal(0, 1, size=(300, 8))
    X2 = rng.normal(5, 1, size=(300, 8))
    v = jm.jm_distance(X1, X2)
    assert v > 1.4
    assert v <= jm.JM_MAX + 1e-9


def test_jm_overlap_near_zero(rng):
    """同分布两类 JM 应接近 0。"""
    X1 = rng.normal(0, 1, size=(300, 8))
    X2 = rng.normal(0, 1, size=(300, 8))
    v = jm.jm_distance(X1, X2)
    assert v < 0.5


def test_jm_in_range(rng):
    """任意两类 JM 都必须落在 [0, √2]。"""
    for _ in range(8):
        d = rng.randint(2, 10)
        X1 = rng.normal(rng.uniform(-2, 2), 1, size=(50, d))
        X2 = rng.normal(rng.uniform(-2, 2), 1, size=(50, d))
        v = jm.jm_distance(X1, X2)
        assert 0.0 <= v <= jm.JM_MAX + 1e-9


def test_bhattacharyya_nonnegative(rng):
    X1 = rng.normal(0, 1, size=(100, 5))
    X2 = rng.normal(0, 1, size=(100, 5))
    assert jm.bhattacharyya_distance(X1, X2) >= 0.0


def test_jm_matrix_counts_and_pairs(rng):
    X = np.vstack([
        rng.normal(0, 1, (60, 6)),
        rng.normal(5, 1, (60, 6)),
        rng.normal(-5, 1, (60, 6)),
        rng.normal(0, 5, (60, 6)),
    ])
    y = np.array([1] * 60 + [2] * 60 + [3] * 60 + [4] * 60)
    pairs, counts = jm.jm_matrix(X, y)
    assert len(pairs) == 6  # C(4,2)
    assert counts == {1: 60, 2: 60, 3: 60, 4: 60}
    for (i, j), v in pairs.items():
        assert i < j
        assert 0.0 <= v <= jm.JM_MAX + 1e-9


def test_extract_features_band_count_mismatch(tmp_path, rng):
    """栅格波段数与约定 14 不符应显式报错。"""
    import rasterio
    from rasterio.transform import from_origin

    arr = rng.rand(3, 20, 20).astype("float32")  # 仅 3 波段
    tif = tmp_path / "bad.tif"
    with rasterio.open(tif, "w", driver="GTiff", height=20, width=20,
                       count=3, dtype="float32",
                       transform=from_origin(500000, 4100000, 30, 30)) as dst:
        dst.write(arr)
    with pytest.raises(ValueError, match="与约定 14 维不一致"):
        jm.extract_features_at_points(tif, [(500015, 4099985)])


def test_extract_features_basic(tmp_path, rng):
    """波段数=14 时返回 (N,14)。"""
    import rasterio
    from rasterio.transform import from_origin

    arr = rng.rand(14, 10, 10).astype("float32")
    tif = tmp_path / "ok.tif"
    with rasterio.open(tif, "w", driver="GTiff", height=10, width=10,
                       count=14, dtype="float32",
                       transform=from_origin(500000, 4100000, 30, 30)) as dst:
        dst.write(arr)
    out = jm.extract_features_at_points(tif, [(500015, 4099985), (500045, 4099955)])
    assert out.shape == (2, 14)


# ---- 边界 / 异常 ----
@pytest.mark.parametrize("n1,n2", [(1, 10), (10, 1), (0, 10)])
def test_jm_too_few_samples_raises(rng, n1, n2):
    X1 = rng.normal(0, 1, (max(n1, 0), 4))
    X2 = rng.normal(0, 1, (max(n2, 0), 4))
    with pytest.raises(ValueError):
        jm.jm_distance(X1, X2)


def test_jm_dim_mismatch_raises(rng):
    X1 = rng.normal(0, 1, (10, 5))
    X2 = rng.normal(0, 1, (10, 6))
    with pytest.raises(ValueError, match="维数不一致"):
        jm.jm_distance(X1, X2)


def test_jm_matrix_label_length_mismatch(rng):
    X = rng.normal(0, 1, (10, 3))
    y = np.array([1] * 9)
    with pytest.raises(ValueError, match="行数不一致"):
        jm.jm_matrix(X, y)


def test_jm_matrix_class_too_small_raises(rng):
    X = rng.normal(0, 1, (10, 3))
    y = np.array([1, 1, 2, 2, 3, 3, 4, 4, 4, 4])  # 每类 ≥2 但类 1 只有 2，OK
    # 构造某类仅 1 个
    y[0] = 4  # 类 1 只剩 1 个
    with pytest.raises(ValueError, match="无法估计协方差"):
        jm.jm_matrix(X, y)


def test_extract_empty_raises():
    with pytest.raises(ValueError, match="xy 为空"):
        jm.extract_features_at_points("any.tif", [])
