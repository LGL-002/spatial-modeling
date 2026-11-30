# tests/test_data_patch.py
# ============================================================
# 邻域块导出与假数据生成的单元测试
# 覆盖：正常 shape/dtype/取值、边界补 0、奇数/偶数与越界异常、可复现性
# ============================================================
import sys
from pathlib import Path

# 允许 `python tests/test_data_patch.py` 直接运行；pytest 下由 conftest.py 负责
sys.path.insert(0, str(Path(__file__).resolve().parents[1]))

import numpy as np
import pytest

from src.dl.constants import N_CHANNELS, PATCH_SIZE, RANDOM_STATE
from src.dl.data_patch import (
    extract_patch,
    extract_patches_batch,
    load_feature_stack,
    load_samples,
    make_fake_feature_stack,
    make_fake_samples,
)


# ------------------------------------------------------------
# make_fake_feature_stack
# ------------------------------------------------------------
@pytest.mark.parametrize("height,width,n_channels", [
    (200, 200, N_CHANNELS),
    (1, 1, N_CHANNELS),
    (37, 53, 3),
])
def test_fake_stack_shape_dtype_range(height, width, n_channels):
    stack = make_fake_feature_stack(height=height, width=width,
                                    n_channels=n_channels)
    assert stack.shape == (n_channels, height, width)
    assert stack.dtype == np.float32
    assert stack.min() >= 0.0
    assert stack.max() < 1.0


def test_fake_stack_reproducible_with_same_seed():
    a = make_fake_feature_stack(seed=RANDOM_STATE)
    b = make_fake_feature_stack(seed=RANDOM_STATE)
    np.testing.assert_array_equal(a, b)


def test_fake_stack_differs_with_different_seed():
    assert not np.array_equal(make_fake_feature_stack(seed=1),
                              make_fake_feature_stack(seed=2))


# ------------------------------------------------------------
# make_fake_samples
# ------------------------------------------------------------
@pytest.mark.parametrize("n_samples", [0, 1, 50])
def test_fake_samples_shape(n_samples):
    coords, labels = make_fake_samples(n_samples=n_samples, height=200, width=200)
    assert coords.shape == (n_samples, 2)
    assert labels.shape == (n_samples,)
    assert coords.dtype == np.int64
    assert labels.dtype == np.int64


@pytest.mark.parametrize("n_samples", [1, 50, 500])
def test_fake_samples_values_in_range(n_samples):
    coords, labels = make_fake_samples(n_samples=n_samples, height=120, width=80)
    assert coords[:, 0].min() >= 0 and coords[:, 0].max() < 120
    assert coords[:, 1].min() >= 0 and coords[:, 1].max() < 80
    assert set(np.unique(labels)).issubset({1, 2, 3, 4})


def test_fake_samples_reproducible():
    c1, l1 = make_fake_samples(n_samples=20, seed=7)
    c2, l2 = make_fake_samples(n_samples=20, seed=7)
    np.testing.assert_array_equal(c1, c2)
    np.testing.assert_array_equal(l1, l2)


# ------------------------------------------------------------
# extract_patch：正常场景
# ------------------------------------------------------------
def test_extract_patch_center_equals_stack_window():
    stack = make_fake_feature_stack(height=50, width=60)
    cy, cx = 25, 30
    half = PATCH_SIZE // 2

    patch = extract_patch(stack, cy, cx)

    assert patch.shape == (N_CHANNELS, PATCH_SIZE, PATCH_SIZE)
    assert patch.dtype == np.float32
    np.testing.assert_array_equal(
        patch, stack[:, cy - half: cy + half + 1, cx - half: cx + half + 1]
    )


@pytest.mark.parametrize("size", [7, 9, 11])
def test_extract_patch_odd_sizes(size):
    stack = make_fake_feature_stack(height=41, width=41)
    patch = extract_patch(stack, 20, 20, size=size)
    assert patch.shape == (N_CHANNELS, size, size)


# ------------------------------------------------------------
# extract_patch：边界补 0（9×9 → half=4）
# ------------------------------------------------------------
@pytest.mark.parametrize("cy,cx,padded_cells", [
    (2, 2, 32),      # 行 -2..6 → 7 行有效，7×7=49 格有效，81-49=32
    (0, 0, 56),      # 5×5=25 格有效，81-25=56
    (49, 59, 56),    # 右下角对称情形
    (25, 30, 0),     # 图中央不补
])
def test_extract_patch_padding_count(cy, cx, padded_cells):
    stack = make_fake_feature_stack(height=50, width=60)
    patch = extract_patch(stack, cy, cx)

    n_zero = int((patch == 0).sum())
    assert n_zero == padded_cells * N_CHANNELS
    # 补 0 只出现在越界一侧，中心像元必须取到真实值
    np.testing.assert_array_equal(patch[:, 4, 4], stack[:, cy, cx])


# ------------------------------------------------------------
# extract_patch：异常输入
# ------------------------------------------------------------
@pytest.mark.parametrize("size", [0, -3, 8, 10])
def test_extract_patch_rejects_even_or_nonpositive_size(size):
    """偶数边长没有唯一中心像元，必须显式拒绝而不是静默截错。"""
    stack = make_fake_feature_stack()
    with pytest.raises(ValueError, match="positive odd"):
        extract_patch(stack, 10, 10, size=size)


@pytest.mark.parametrize("cy,cx", [(-1, 5), (5, -1), (200, 5), (5, 200)])
def test_extract_patch_rejects_center_out_of_bounds(cy, cx):
    stack = make_fake_feature_stack(height=200, width=200)
    with pytest.raises(ValueError, match="out of bounds"):
        extract_patch(stack, cy, cx)


@pytest.mark.parametrize("bad_stack", [
    np.zeros((10, 10), dtype="float32"),
    np.zeros((N_CHANNELS, 10, 10, 1), dtype="float32"),
])
def test_extract_patch_rejects_non_3d_stack(bad_stack):
    with pytest.raises(ValueError, match="3D"):
        extract_patch(bad_stack, 5, 5)


# ------------------------------------------------------------
# extract_patches_batch
# ------------------------------------------------------------
def test_batch_equals_single_patch():
    stack = make_fake_feature_stack(height=50, width=60)
    coords = np.array([[10, 10], [0, 0], [49, 59]], dtype="int64")

    patches = extract_patches_batch(stack, coords)

    assert patches.shape == (3, N_CHANNELS, PATCH_SIZE, PATCH_SIZE)
    assert patches.dtype == np.float32
    for i, (cy, cx) in enumerate(coords):
        np.testing.assert_array_equal(patches[i], extract_patch(stack, cy, cx))


def test_batch_empty_coords():
    stack = make_fake_feature_stack(height=50, width=60)
    patches = extract_patches_batch(stack, np.zeros((0, 2), dtype="int64"))
    assert patches.shape == (0, N_CHANNELS, PATCH_SIZE, PATCH_SIZE)


@pytest.mark.parametrize("bad_coords", [
    np.zeros((5,), dtype="int64"),
    np.zeros((5, 3), dtype="int64"),
])
def test_batch_rejects_bad_coords_shape(bad_coords):
    stack = make_fake_feature_stack()
    with pytest.raises(ValueError, match=r"\(N,2\)"):
        extract_patches_batch(stack, bad_coords)


# ------------------------------------------------------------
# 真实数据接口（A 未交付时应显式报错，不得静默返回假数据）
# ------------------------------------------------------------
def test_load_feature_stack_rejects_unknown_period():
    with pytest.raises(ValueError, match="period"):
        load_feature_stack("2000")


@pytest.mark.parametrize("period", ["1992", "2021"])
def test_load_feature_stack_not_delivered(period):
    if Path(f"data/feature/{period}_featureStack_v1_A.tif").exists():
        pytest.skip("A 已交付真实特征堆栈")
    with pytest.raises(NotImplementedError):
        load_feature_stack(period)


def test_load_samples_rejects_unknown_period():
    with pytest.raises(ValueError, match="period"):
        load_samples("2000")


@pytest.mark.parametrize("period", ["1992", "2021"])
def test_load_samples_not_delivered(period):
    if Path(f"data/sample/samples/{period}/samples_{period}_v1_B.csv").exists():
        pytest.skip("N2 定稿样本集已交付")
    with pytest.raises(NotImplementedError):
        load_samples(period)


if __name__ == "__main__":
    # 直接运行本文件时转调 pytest，等价于 `pytest tests/test_data_patch.py -v`
    raise SystemExit(pytest.main([__file__, "-v"]))
