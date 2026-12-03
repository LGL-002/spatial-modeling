# tests/test_dataset.py
# 真实 PatchDataset 单元测试：形状、值域、标签、无效值填充
from pathlib import Path

import numpy as np
import pytest
import torch

from src.dl.constants import N_CHANNELS, PATCH_SIZE
from src.dl.dataset import PatchDataset, apply_minmax, load_norm_stats

HAS_1992 = Path("data/feature/1992_featureStack_v1_A.tif").exists()
HAS_SAMPLES = Path("data/sample/samples/1992/samples_1992_v1_B.csv").exists()
EXP = Path("result/experiment/texture_sampling")


def test_apply_minmax_known():
    arr = np.array([[[0.0, 5.0]]], dtype=np.float32)  # (1,1,2)
    vmin = np.array([0.0], dtype=np.float32)
    vmax = np.array([10.0], dtype=np.float32)
    out = apply_minmax(arr, vmin, vmax)
    assert np.allclose(out, [[[0.0, 0.5]]])


def test_apply_minmax_constant_channel():
    arr = np.array([[[3.0, 3.0]]], dtype=np.float32)
    out = apply_minmax(arr, np.array([3.0]), np.array([3.000001]))
    assert np.isfinite(out).all()


@pytest.mark.skipif(not (HAS_1992 and HAS_SAMPLES), reason="真实数据未交付")
def test_patch_dataset_shape_and_range():
    stats = load_norm_stats(EXP / "norm_stats_1992.json", "1992", EXP)
    ds = PatchDataset("1992", "train", "v1_B", norm_stats=stats)
    assert len(ds) == 336
    x, y = ds[0]
    assert x.shape == (N_CHANNELS, PATCH_SIZE, PATCH_SIZE)
    assert x.dtype == torch.float32
    assert 0.0 <= float(x.min()) and float(x.max()) <= 1.0
    assert 0 <= int(y) < 4
    assert torch.isfinite(x).all()


@pytest.mark.skipif(not (HAS_1992 and HAS_SAMPLES), reason="真实数据未交付")
def test_patch_dataset_invalid_split_raises():
    stats = load_norm_stats(EXP / "norm_stats_1992.json", "1992", EXP)
    with pytest.raises(ValueError):
        PatchDataset("1992", "test", "v1_B", norm_stats=stats)
    with pytest.raises(ValueError):
        PatchDataset("2000", "train", "v1_B", norm_stats=stats)


@pytest.mark.skipif(not (HAS_1992 and HAS_SAMPLES), reason="真实数据未交付")
def test_patch_dataset_missing_version_raises():
    stats = load_norm_stats(EXP / "norm_stats_1992.json", "1992", EXP)
    with pytest.raises(FileNotFoundError):
        PatchDataset("1992", "train", "v9_Z", norm_stats=stats)


if __name__ == "__main__":
    import sys
    sys.exit(pytest.main([__file__, "-v"]))
