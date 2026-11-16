# tests/test_cnn.py
# ============================================================
# SimpleCNN 单元测试：输出形状、dtype、参数量、梯度回传、通道数异常
# ============================================================
import sys
from pathlib import Path

# 允许 `python tests/test_cnn.py` 直接运行；pytest 下由 conftest.py 负责
sys.path.insert(0, str(Path(__file__).resolve().parents[1]))

import pytest
import torch

from src.dl.constants import N_CHANNELS, N_CLASSES, PATCH_SIZE
from src.dl.models.cnn import SimpleCNN, count_parameters

EXPECTED_PARAMS = 39_268  # 实测值，与 model_card.md 一致


@pytest.fixture()
def model() -> SimpleCNN:
    return SimpleCNN().eval()


@pytest.mark.parametrize("batch", [1, 2, 5])
def test_forward_output_shape(model, batch):
    x = torch.zeros(batch, N_CHANNELS, PATCH_SIZE, PATCH_SIZE)
    with torch.no_grad():
        out = model(x)

    assert out.shape == (batch, N_CLASSES)
    assert out.dtype == torch.float32
    assert torch.isfinite(out).all()


def test_parameter_count_matches_model_card(model):
    assert count_parameters(model) == EXPECTED_PARAMS


def test_parameter_formula():
    """手工核算：Conv1 14*32*9+32 / Conv2 32*64*9+64 / FC1 256*64+64 / FC2 64*4+4。"""
    manual = (14 * 32 * 3 * 3 + 32) + (32 * 64 * 3 * 3 + 64) \
        + (64 * 2 * 2 * 64 + 64) + (64 * 4 + 4)
    assert manual == EXPECTED_PARAMS


def test_eval_mode_is_deterministic(model):
    x = torch.randn(1, N_CHANNELS, PATCH_SIZE, PATCH_SIZE)
    with torch.no_grad():
        a = model(x)
        b = model(x)
    torch.testing.assert_close(a, b)


def test_gradient_flows_to_all_parameters():
    torch.manual_seed(0)
    model = SimpleCNN()
    x = torch.randn(2, N_CHANNELS, PATCH_SIZE, PATCH_SIZE)

    loss = model(x).sum()
    loss.backward()

    for name, param in model.named_parameters():
        assert param.grad is not None, f"{name} 未收到梯度"


@pytest.mark.parametrize("bad_channels", [1, 13, 15])
def test_wrong_input_channels_raises(model, bad_channels):
    x = torch.zeros(1, bad_channels, PATCH_SIZE, PATCH_SIZE)
    with pytest.raises(RuntimeError):
        model(x)


def test_custom_class_count():
    model = SimpleCNN(n_classes=2).eval()
    with torch.no_grad():
        out = model(torch.zeros(3, N_CHANNELS, PATCH_SIZE, PATCH_SIZE))
    assert out.shape == (3, 2)


if __name__ == "__main__":
    # 直接运行本文件时转调 pytest，等价于 `pytest tests/test_cnn.py -v`
    raise SystemExit(pytest.main([__file__, "-v"]))
