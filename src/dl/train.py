# src/dl/train.py
# ============================================================
# 训练 / 验证 / 早停 骨架
# 功能：用假数据跑通完整训练循环（loss 可计算、梯度可回传、早停可触发）
# ============================================================
from __future__ import annotations

import logging
import time
from typing import Tuple, List, Optional

import numpy as np
import torch
import torch.nn as nn
from torch.utils.data import Dataset, DataLoader, random_split

from src.dl.constants import (
    N_CHANNELS, N_CLASSES, PATCH_SIZE,
    RANDOM_STATE, CLASS_MAP,
)
from src.dl.data_patch import make_fake_feature_stack, make_fake_samples, extract_patches_batch

# 训练过程的进度/指标一律走 logging，不在业务代码里 print
logger = logging.getLogger(__name__)


# ============================================================
# 假 Dataset（用于跑通训练循环）
# ============================================================
class FakePatchDataset(Dataset):
    """
    假邻域块数据集。
    直接返回随机 patch + 随机标签，不依赖真实数据。
    仅用于验证训练循环可运行。
    """

    def __init__(self, n_samples: int = 100, seed: int = RANDOM_STATE):
        self.rng = np.random.RandomState(seed)
        # 预生成所有数据
        self.patches = self.rng.rand(
            n_samples, N_CHANNELS, PATCH_SIZE, PATCH_SIZE
        ).astype("float32")
        self.labels = self.rng.randint(
            0, N_CLASSES, size=n_samples
        ).astype("int64")  # nn.CrossEntropyLoss 要求 0-based

    def __len__(self) -> int:
        return len(self.labels)

    def __getitem__(self, idx: int) -> Tuple[torch.Tensor, torch.Tensor]:
        x = torch.from_numpy(self.patches[idx])
        y = torch.tensor(self.labels[idx], dtype=torch.long)
        return x, y


# ============================================================
# 早停机制
# ============================================================
class EarlyStopping:
    """
    早停：验证损失连续 patience 轮不降则停止训练。

    Args:
        patience: 容忍轮数
        min_delta: 最小改善量（只有 loss 下降超过此值才算改善）
    """

    def __init__(self, patience: int = 5, min_delta: float = 1e-4):
        self.patience = patience
        self.min_delta = min_delta
        self.counter = 0
        self.best_loss: Optional[float] = None
        self.should_stop = False

    def step(self, val_loss: float) -> bool:
        """
        更新早停状态。

        Returns:
            True 表示应该停止训练
        """
        if self.best_loss is None:
            self.best_loss = val_loss
            return False

        if val_loss < self.best_loss - self.min_delta:
            self.best_loss = val_loss
            self.counter = 0
        else:
            self.counter += 1
            if self.counter >= self.patience:
                self.should_stop = True
                return True
        return False


# ============================================================
# 训练一个 epoch
# ============================================================
def train_one_epoch(model: nn.Module, loader: DataLoader,
                    optimizer: torch.optim.Optimizer,
                    loss_fn: nn.Module,
                    device: torch.device,
                    log_interval: int = 10) -> float:
    """
    训练一个 epoch。

    Args:
        model: 模型
        loader: 训练 DataLoader
        optimizer: 优化器
        loss_fn: 损失函数
        device: 计算设备
        log_interval: 日志打印间隔（batch 数）

    Returns:
        平均训练损失
    """
    model.train()
    total_loss = 0.0
    n_batches = len(loader)

    for batch_idx, (x, y) in enumerate(loader):
        x = x.to(device)
        y = y.to(device)

        optimizer.zero_grad()
        logits = model(x)
        loss = loss_fn(logits, y)
        loss.backward()
        optimizer.step()

        total_loss += loss.item()

        if log_interval > 0 and (batch_idx + 1) % log_interval == 0:
            logger.debug("  [train] batch %d/%d  loss=%.4f",
                         batch_idx + 1, n_batches, loss.item())

    return total_loss / max(n_batches, 1)


# ============================================================
# 验证
# ============================================================
@torch.no_grad()
def validate(model: nn.Module, loader: DataLoader,
             loss_fn: nn.Module,
             device: torch.device) -> float:
    """
    验证集评估。

    Returns:
        平均验证损失
    """
    model.eval()
    total_loss = 0.0
    n_batches = len(loader)

    for x, y in loader:
        x = x.to(device)
        y = y.to(device)
        logits = model(x)
        loss = loss_fn(logits, y)
        total_loss += loss.item()

    return total_loss / max(n_batches, 1)


# ============================================================
# 完整训练流程
# ============================================================
def train_model(
    model: nn.Module,
    n_samples: int = 100,
    batch_size: int = 16,
    epochs: int = 10,
    lr: float = 1e-3,
    patience: int = 3,
    val_ratio: float = 0.3,
    random_state: int = RANDOM_STATE,
) -> dict:
    """
    完整训练流程（用假数据）。

    Args:
        model: 要训练的模型
        n_samples: 假样本数量
        batch_size: 批大小
        epochs: 最大训练轮数
        lr: 学习率
        patience: 早停耐心值
        val_ratio: 验证集比例
        random_state: 随机种子

    Returns:
        训练记录 dict: {"train_loss": [...], "val_loss": [...], "stopped_at": int}
    """
    # 固定随机种子（可复现）
    torch.manual_seed(random_state)
    np.random.seed(random_state)

    # 设备检测
    device = torch.device("cuda" if torch.cuda.is_available() else "cpu")
    logger.info("训练设备: %s", device)
    model = model.to(device)

    # 数据集 + 划分
    full_ds = FakePatchDataset(n_samples=n_samples, seed=random_state)
    n_val = int(n_samples * val_ratio)
    n_train = n_samples - n_val
    generator = torch.Generator().manual_seed(random_state)
    train_ds, val_ds = random_split(full_ds, [n_train, n_val], generator=generator)

    train_loader = DataLoader(train_ds, batch_size=batch_size, shuffle=True)
    val_loader = DataLoader(val_ds, batch_size=batch_size, shuffle=False)

    # 优化器 & 损失
    optimizer = torch.optim.Adam(model.parameters(), lr=lr)
    loss_fn = nn.CrossEntropyLoss()

    # 早停
    early_stop = EarlyStopping(patience=patience)

    # 训练历史
    history = {"train_loss": [], "val_loss": [], "stopped_at": epochs}

    logger.info("开始训练: %d train / %d val / %d max epochs",
                n_train, n_val, epochs)

    t0 = time.time()
    for epoch in range(1, epochs + 1):
        train_loss = train_one_epoch(
            model, train_loader, optimizer, loss_fn, device,
            log_interval=max(1, len(train_loader) // 2),
        )
        val_loss = validate(model, val_loader, loss_fn, device)

        history["train_loss"].append(train_loss)
        history["val_loss"].append(val_loss)

        logger.info("Epoch %3d/%d  train_loss=%.4f  val_loss=%.4f",
                    epoch, epochs, train_loss, val_loss)

        if early_stop.step(val_loss):
            logger.info("  早停触发：验证损失连续 %d 轮未改善", patience)
            history["stopped_at"] = epoch
            break

    elapsed = time.time() - t0
    logger.info("训练完成，总耗时 %.1fs，实际训练 %d 轮",
                elapsed, history["stopped_at"])

    return history


# ============================================================
# 冒烟自检（纯断言、无输出；完整用例见 tests/test_train.py）
# ============================================================
if __name__ == "__main__":
    from src.dl.models.cnn import SimpleCNN

    logging.basicConfig(level=logging.INFO, format="%(message)s")

    model = SimpleCNN()
    history = train_model(
        model,
        n_samples=80,
        batch_size=16,
        epochs=5,
        lr=1e-3,
        patience=3,
    )

    assert len(history["train_loss"]) == len(history["val_loss"]) > 0
    assert 1 <= history["stopped_at"] <= 5
    assert all(np.isfinite(v) for v in history["train_loss"] + history["val_loss"]), \
        "损失应为有限值"
