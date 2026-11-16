# tests/test_infer.py
# ============================================================
# 滑动推理与拼接单元测试：形状、取值范围、全覆盖、非法输入
# ============================================================
import sys
from pathlib import Path

# 允许 `python tests/test_infer.py` 直接运行；pytest 下由 conftest.py 负责
sys.path.insert(0, str(Path(__file__).resolve().parents[1]))

import numpy as np
import pytest
import torch

from src.dl.constants import N_CHANNELS, N_CLASSES, PATCH_SIZE
from src.dl.data_patch import make_fake_feature_stack
from src.dl.infer import align_to_reference, sliding_infer, sliding_infer_center
from src.dl.models.cnn import SimpleCNN

CPU = torch.device("cpu")


@pytest.fixture(scope="module")
def model() -> SimpleCNN:
    return SimpleCNN().eval()


@pytest.fixture(autouse=True)
def force_cpu(monkeypatch):
    monkeypatch.setattr(torch.cuda, "is_available", lambda: False)


# ------------------------------------------------------------
# sliding_infer
# ------------------------------------------------------------
@pytest.mark.parametrize("height,width", [(18, 18), (20, 25), (9, 9)])
def test_sliding_infer_shape_dtype_values(model, height, width):
    stack = make_fake_feature_stack(height=height, width=width)

    pred = sliding_infer(model, stack, device=CPU)

    assert pred.shape == (height, width)
    assert pred.dtype == np.int64
    assert pred.min() >= 1 and pred.max() <= N_CLASSES


@pytest.mark.parametrize("height,width", [(20, 25), (13, 17)])
def test_sliding_infer_covers_full_image(model, height, width):
    """尺寸不被 patch 整除时，末尾块靠裁剪覆盖，不应留下 0（未分类）。"""
    stack = make_fake_feature_stack(height=height, width=width)
    pred = sliding_infer(model, stack, device=CPU)
    assert (pred > 0).all(), f"存在未覆盖像元: {(pred == 0).sum()} 个"


def test_sliding_infer_switches_model_to_eval():
    model = SimpleCNN().train()
    sliding_infer(model, make_fake_feature_stack(height=9, width=9), device=CPU)
    assert model.training is False


@pytest.mark.parametrize("bad_stack", [
    np.zeros((9, 9), dtype="float32"),
    np.zeros((2, N_CHANNELS, 9, 9), dtype="float32"),
])
def test_sliding_infer_rejects_non_3d_stack(model, bad_stack):
    with pytest.raises(ValueError, match="3D"):
        sliding_infer(model, bad_stack, device=CPU)


# ------------------------------------------------------------
# sliding_infer_center
# ------------------------------------------------------------
@pytest.mark.parametrize("stride", [4, 8])
def test_center_mode_full_coverage(model, stride):
    stack = make_fake_feature_stack(height=20, width=20)

    pred = sliding_infer_center(model, stack, stride=stride, device=CPU)

    assert pred.shape == (20, 20)
    assert pred.min() >= 1 and pred.max() <= N_CLASSES
    assert (pred > 0).all(), "未覆盖像元应被邻近填充"


def test_center_mode_no_overlap_equals_patch_stride(model):
    stack = make_fake_feature_stack(height=18, width=18)
    pred = sliding_infer_center(model, stack, stride=PATCH_SIZE, device=CPU)
    assert pred.shape == (18, 18)
    assert (pred > 0).all()


def test_center_mode_rejects_too_small_image(model):
    """图 ≤ half（4）时中心点网格为空，必须显式报错而不是静默返回全 0。"""
    stack = make_fake_feature_stack(height=4, width=4)
    with pytest.raises(ValueError, match="smaller than patch"):
        sliding_infer_center(model, stack, device=CPU)


def test_center_mode_rejects_non_3d_stack(model):
    with pytest.raises(ValueError, match="3D"):
        sliding_infer_center(model, np.zeros((9, 9), dtype="float32"), device=CPU)


# ------------------------------------------------------------
# align_to_reference（骨架占位）
# ------------------------------------------------------------
def test_align_to_reference_keeps_shape():
    pred = np.ones((6, 6), dtype="int64")
    stack = np.zeros((N_CHANNELS, 6, 6), dtype="float32")

    out = align_to_reference(pred, stack)

    assert out.shape == pred.shape
    np.testing.assert_array_equal(out, pred)


if __name__ == "__main__":
    raise SystemExit(pytest.main([__file__, "-v"]))
