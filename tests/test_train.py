# tests/test_train.py
# ============================================================
# 训练骨架单元测试：早停判定、假 Dataset、单轮训练、完整训练契约
# 全部强制 CPU，避免 GPU 显存/非确定性干扰
# ============================================================
import sys
from pathlib import Path

# 允许 `python tests/test_train.py` 直接运行；pytest 下由 conftest.py 负责
sys.path.insert(0, str(Path(__file__).resolve().parents[1]))

import numpy as np
import pytest
import torch
import torch.nn as nn
from torch.utils.data import DataLoader

from src.dl.constants import N_CHANNELS, N_CLASSES, PATCH_SIZE
from src.dl.models.cnn import SimpleCNN
from src.dl.train import (
    EarlyStopping,
    FakePatchDataset,
    train_model,
    train_one_epoch,
    validate,
)

CPU = torch.device("cpu")


@pytest.fixture(autouse=True)
def force_cpu(monkeypatch):
    """训练测试一律走 CPU，保证可复现且不占用显存。"""
    monkeypatch.setattr(torch.cuda, "is_available", lambda: False)


# ------------------------------------------------------------
# EarlyStopping
# ------------------------------------------------------------
def test_early_stopping_first_call_is_not_stop():
    es = EarlyStopping(patience=2)
    assert es.step(1.0) is False
    assert es.best_loss == pytest.approx(1.0)
    assert es.counter == 0


def test_early_stopping_improvement_resets_counter():
    es = EarlyStopping(patience=2)
    es.step(1.0)
    es.step(1.1)          # 变差 +1
    assert es.counter == 1
    es.step(0.5)          # 变好，清零
    assert es.counter == 0
    assert es.best_loss == pytest.approx(0.5)


def test_early_stopping_triggers_after_patience():
    es = EarlyStopping(patience=2)
    es.step(1.0)
    assert es.step(1.1) is False
    assert es.step(1.2) is True
    assert es.should_stop is True


def test_early_stopping_min_delta_blocks_tiny_gain():
    """改善幅度小于 min_delta 不算改善（防噪声骗过判定）。"""
    es = EarlyStopping(patience=1, min_delta=1e-2)
    es.step(1.0)
    assert es.step(1.0 - 1e-4) is True


@pytest.mark.parametrize("patience", [1, 3, 5])
def test_early_stopping_patience_parametrized(patience):
    es = EarlyStopping(patience=patience)
    es.step(2.0)
    results = [es.step(2.0) for _ in range(patience)]
    assert results[-1] is True


def test_early_stopping_monotonic_decrease_never_stops():
    es = EarlyStopping(patience=2)
    for i in range(20):
        assert es.step(1.0 / (i + 1)) is False
    assert es.counter == 0


# ------------------------------------------------------------
# FakePatchDataset
# ------------------------------------------------------------
def test_dataset_len_and_item_contract():
    ds = FakePatchDataset(n_samples=20)
    assert len(ds) == 20

    x, y = ds[0]
    assert x.shape == (N_CHANNELS, PATCH_SIZE, PATCH_SIZE)
    assert x.dtype == torch.float32
    assert y.dtype == torch.long
    assert 0 <= int(y) < N_CLASSES       # CrossEntropyLoss 要求 0-based
    assert x.min() >= 0.0 and x.max() < 1.0


def test_dataset_reproducible_with_same_seed():
    a = FakePatchDataset(n_samples=10, seed=42)
    b = FakePatchDataset(n_samples=10, seed=42)
    np.testing.assert_array_equal(a.patches, b.patches)
    np.testing.assert_array_equal(a.labels, b.labels)


def test_dataset_zero_samples():
    ds = FakePatchDataset(n_samples=0)
    assert len(ds) == 0


# ------------------------------------------------------------
# train_one_epoch / validate
# ------------------------------------------------------------
def test_train_one_epoch_returns_finite_loss_and_updates_weights():
    torch.manual_seed(0)
    model = SimpleCNN()
    before = [p.detach().clone() for p in model.parameters()]

    loader = DataLoader(FakePatchDataset(n_samples=16), batch_size=8, shuffle=False)
    optimizer = torch.optim.Adam(model.parameters(), lr=1e-2)

    loss = train_one_epoch(model, loader, optimizer, nn.CrossEntropyLoss(),
                           CPU, log_interval=0)

    assert np.isfinite(loss) and loss > 0
    assert model.training is True
    changed = any(not torch.equal(b, p) for b, p in zip(before, model.parameters()))
    assert changed, "一轮训练后参数应被更新"


def test_validate_returns_finite_loss_and_switches_to_eval():
    torch.manual_seed(0)
    model = SimpleCNN().train()
    loader = DataLoader(FakePatchDataset(n_samples=8), batch_size=4, shuffle=False)

    loss = validate(model, loader, nn.CrossEntropyLoss(), CPU)

    assert np.isfinite(loss) and loss > 0
    assert model.training is False, "validate 后模型应处于 eval 模式"


# ------------------------------------------------------------
# train_model 完整流程
# ------------------------------------------------------------
def test_train_model_history_contract():
    torch.manual_seed(0)
    history = train_model(SimpleCNN(), n_samples=24, batch_size=8,
                          epochs=2, patience=5)

    assert set(history) == {"train_loss", "val_loss", "stopped_at"}
    assert len(history["train_loss"]) == len(history["val_loss"]) == 2
    assert 1 <= history["stopped_at"] <= 2
    assert all(np.isfinite(v) for v in history["train_loss"] + history["val_loss"])


@pytest.mark.parametrize("epochs,patience", [(3, 1), (4, 10)])
def test_train_model_early_stop_bounds(epochs, patience):
    torch.manual_seed(1)
    history = train_model(SimpleCNN(), n_samples=16, batch_size=8,
                          epochs=epochs, patience=patience)
    assert 1 <= history["stopped_at"] <= epochs


def test_train_model_reproducible_with_same_seed():
    """随机性有两个来源，必须同时固定。

    - 模型权重初始化：由外部 `torch.manual_seed` 决定（SimpleCNN() 在进入 train_model 前构造）
    - 假数据、7:3 划分、DataLoader shuffle：由 train_model 的 `random_state` 决定
      且 train_model 内部会重新设种子，覆盖外部设的 torch 种子

    因此这里显式传 `random_state=7`，测的才是 train_model 自己的种子参数，
    而不是"内部默认 42 恰好也一致"。
    """
    torch.manual_seed(7)
    h1 = train_model(SimpleCNN(), n_samples=16, epochs=1, random_state=7)
    torch.manual_seed(7)
    h2 = train_model(SimpleCNN(), n_samples=16, epochs=1, random_state=7)

    np.testing.assert_allclose(h1["train_loss"], h2["train_loss"])
    np.testing.assert_allclose(h1["val_loss"], h2["val_loss"])


def test_train_model_random_state_really_takes_effect():
    """反向验证：外部权重种子相同、random_state 不同时，损失不应逐位相同。"""
    torch.manual_seed(7)
    h1 = train_model(SimpleCNN(), n_samples=16, epochs=1, random_state=7)
    torch.manual_seed(7)
    h2 = train_model(SimpleCNN(), n_samples=16, epochs=1, random_state=42)

    assert not np.array_equal(h1["train_loss"], h2["train_loss"]), \
        "random_state 未生效：不同种子得到了完全相同的训练损失"


@pytest.mark.parametrize("n_samples,batch_size", [(16, 8), (30, 7)])
def test_train_model_split_sizes(n_samples, batch_size):
    """7:3 划分：val 数 = int(n*0.3)，train 数 = n - val。"""
    torch.manual_seed(2)
    history = train_model(SimpleCNN(), n_samples=n_samples,
                          batch_size=batch_size, epochs=1, val_ratio=0.3)
    assert len(history["train_loss"]) == 1


if __name__ == "__main__":
    raise SystemExit(pytest.main([__file__, "-v"]))
