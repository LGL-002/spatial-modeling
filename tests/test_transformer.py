# tests/test_transformer.py
# ============================================================
# TinyViT 单元测试：token 数、输出形状、参数量、切块/多头整除校验
# ============================================================
import sys
from pathlib import Path

# 允许 `python tests/test_transformer.py` 直接运行；pytest 下由 conftest.py 负责
sys.path.insert(0, str(Path(__file__).resolve().parents[1]))

import pytest
import torch

from src.dl.constants import N_CHANNELS, N_CLASSES, PATCH_SIZE
from src.dl.models.transformer import TinyViT, count_parameters

EXPECTED_PARAMS = 143_108  # 实测值，与 model_card.md 一致


@pytest.fixture()
def model() -> TinyViT:
    return TinyViT().eval()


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


@pytest.mark.parametrize("image_size,patch_size,expected_tokens", [
    (9, 3, 9),
    (16, 4, 16),
    (12, 6, 4),
])
def test_token_count(image_size, patch_size, expected_tokens):
    """pos_embed 长度 = token 数 + 1（CLS）。"""
    model = TinyViT(image_size=image_size, patch_size=patch_size)
    assert model.pos_embed.shape == (1, expected_tokens + 1, 64)

    with torch.no_grad():
        out = model(torch.zeros(2, N_CHANNELS, image_size, image_size))
    assert out.shape == (2, N_CLASSES)


@pytest.mark.parametrize("image_size,patch_size", [(9, 2), (9, 4), (7, 3)])
def test_rejects_non_divisible_image_size(image_size, patch_size):
    with pytest.raises(ValueError, match="divisible"):
        TinyViT(image_size=image_size, patch_size=patch_size)


@pytest.mark.parametrize("dim,nhead", [(64, 5), (30, 4)])
def test_rejects_dim_not_divisible_by_nhead(dim, nhead):
    with pytest.raises(ValueError, match="nhead"):
        TinyViT(dim=dim, nhead=nhead)


def test_eval_mode_is_deterministic(model):
    x = torch.randn(1, N_CHANNELS, PATCH_SIZE, PATCH_SIZE)
    with torch.no_grad():
        a = model(x)
        b = model(x)
    torch.testing.assert_close(a, b)


def test_dropout_active_in_train_mode():
    """train 模式下 dropout 使两次前向结果不同（本项目 dropout=0.1）。"""
    torch.manual_seed(42)
    model = TinyViT().train()
    x = torch.ones(1, N_CHANNELS, PATCH_SIZE, PATCH_SIZE)
    a = model(x)
    b = model(x)
    assert not torch.equal(a, b)


def test_gradient_flows_to_all_parameters():
    torch.manual_seed(0)
    model = TinyViT()
    x = torch.randn(2, N_CHANNELS, PATCH_SIZE, PATCH_SIZE)

    model(x).sum().backward()

    for name, param in model.named_parameters():
        assert param.grad is not None, f"{name} 未收到梯度"


@pytest.mark.parametrize("bad_channels", [1, 13, 15])
def test_wrong_input_channels_raises(model, bad_channels):
    with pytest.raises(RuntimeError):
        model(torch.zeros(1, bad_channels, PATCH_SIZE, PATCH_SIZE))


if __name__ == "__main__":
    raise SystemExit(pytest.main([__file__, "-v"]))
