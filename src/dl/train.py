# src/dl/train.py
# ============================================================
# 训练 / 验证 / 早停 骨架
# 功能：用假数据跑通完整训练循环（loss 可计算、梯度可回传、早停可触发）
# ------------------------------------------------------------
# 形状记号（全文通用）：
#   B     = batch，一个批次里的样本数（= batch_size）
#   C     = 14 维特征通道
#   H, W  = 邻域块高宽（9×9）
#   N     = 类别数 4
#   单个样本 (C,H,W) → 一批 x (B,C,H,W) → 模型输出 logits (B,N) → 标签 y (B,)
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
        # 预生成所有数据（一次性生成，训练时只做索引，不再随机）
        # patches: (n_samples, C, H, W) = (n, 14, 9, 9)，浮点取值 [0,1) 模拟归一化后的特征
        self.patches = self.rng.rand(
            n_samples, N_CHANNELS, PATCH_SIZE, PATCH_SIZE
        ).astype("float32")
        # labels: (n_samples,) 整数 0..3
        self.labels = self.rng.randint(
            0, N_CLASSES, size=n_samples
        ).astype("int64")  # nn.CrossEntropyLoss 要求 0-based

    def __len__(self) -> int:
        # DataLoader 靠这个知道数据集有多少个样本
        return len(self.labels)

    def __getitem__(self, idx: int) -> Tuple[torch.Tensor, torch.Tensor]:
        # DataLoader 每批会反复调用这里取「第 idx 个样本」
        # x: numpy (C,H,W)=(14,9,9) → torch (14,9,9)，dtype float32
        x = torch.from_numpy(self.patches[idx])
        # y: 0 维标量转成 int64；CrossEntropyLoss 只接受 long 类型的类别序号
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
    model.train()   # 切训练模式：启用 dropout 等"只在训练时生效"的行为
    total_loss = 0.0
    n_batches = len(loader)   # 一个 epoch 有多少个批

    for batch_idx, (x, y) in enumerate(loader):
        # DataLoader 已把 B 个单样本堆成一批：
        #   x: (B, C, H, W) = (batch_size, 14, 9, 9)  float32
        #   y: (B,)                                    int64，每个样本的类别序号
        x = x.to(device)
        y = y.to(device)

        # ① 清空上一步残留的梯度：PyTorch 的 p.grad 是累加的，不清会让梯度越叠越大
        optimizer.zero_grad()
        # ② 前向：(B,14,9,9) → 模型 → logits (B,N)=(B,4)
        logits = model(x)
        # ③ 算损失：logits (B,4) 与 y (B,) 逐样本比对，输出 1 个标量
        loss = loss_fn(logits, y)
        # ④ 反向传播：从 loss 出发，对每个可训练参数求偏导，结果写进 p.grad
        loss.backward()
        # ⑤ 更新参数：按优化器规则（Adam）用 p.grad 修正权重
        optimizer.step()

        # .item() 把这个 0 维 Tensor 取出成 Python float（不保留计算图，不计入显存）
        total_loss += loss.item()

        if log_interval > 0 and (batch_idx + 1) % log_interval == 0:
            logger.debug("  [train] batch %d/%d  loss=%.4f",
                         batch_idx + 1, n_batches, loss.item())

    return total_loss / max(n_batches, 1)


# ============================================================
# 验证
# ============================================================
@torch.no_grad()   # 装饰器：本函数内不构建计算图，省内存，也不会意外累积梯度
def validate(model: nn.Module, loader: DataLoader,
             loss_fn: nn.Module,
             device: torch.device) -> float:
    """
    验证集评估：只前向、不反向。

    与 train_one_epoch 的区别：
    - model.eval()：关闭 dropout，推理结果确定，同一样本每次输出一致
    - @torch.no_grad()：不记录计算图，显存占用大幅下降
    - 不调 optimizer.step()：验证不更新参数

    Returns:
        平均验证损失（标量）
    """
    model.eval()
    total_loss = 0.0
    n_batches = len(loader)

    for x, y in loader:      # x: (B,14,9,9)，y: (B,)
        x = x.to(device)
        y = y.to(device)
        logits = model(x)               # (B,4)
        loss = loss_fn(logits, y)       # 标量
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
    # 固定随机种子，保证同 seed 可复现
    #   torch.manual_seed：PyTorch 随机源（权重初始化、dropout 掩码、DataLoader shuffle）
    torch.manual_seed(random_state)
    #   np.random.seed：numpy 随机源（FakePatchDataset 内部用 np.random.RandomState(seed) 造假数据）
    np.random.seed(random_state)

    # 设备检测："cuda" 表示搬上显卡，"cpu" 表示留在内存
    device = torch.device("cuda" if torch.cuda.is_available() else "cpu")
    logger.info("训练设备: %s", device)
    # .to(device)：把模型所有参数搬到该设备上（推理时输入张量也要搬，否则设备不一致报错）
    model = model.to(device)

    # 数据集 + 划分
    full_ds = FakePatchDataset(n_samples=n_samples, seed=random_state)
    # 7:3 划分：val 数 = floor(n×0.3)，train 数 = n - val（保证两者相加正好等于 n）
    n_val = int(n_samples * val_ratio)
    n_train = n_samples - n_val
    # generator：划分用的随机源，固定种子后每次切到完全相同的那批样本
    generator = torch.Generator().manual_seed(random_state)
    # random_split：按长度列表 [n_train, n_val] 把数据集切成互不重叠的两份
    train_ds, val_ds = random_split(full_ds, [n_train, n_val], generator=generator)

    # DataLoader 负责「取样本 → 堆成批 → 可选打乱」
    #   batch_size  ：每批样本数，即 B；最后不足一批也保留（drop_last 默认 False）
    #   shuffle=True：每个 epoch 重新打乱顺序，避免模型记住样本出现次序
    #   shuffle=False：验证集不打乱，保证不同轮次之间可比
    #   产出：x (B, 14, 9, 9) float32，y (B,) int64
    train_loader = DataLoader(train_ds, batch_size=batch_size, shuffle=True)
    val_loader = DataLoader(val_ds, batch_size=batch_size, shuffle=False)

    # 优化器 & 损失
    #   optim.Adam(model.parameters(), lr=lr)：收集模型全部可训练参数，按 Adam 规则更新
    #   CrossEntropyLoss：输入 logits (B,4) + 标签 y (B,)，内部先 softmax 再取负对数似然
    #                     注意它自带 softmax，所以模型输出不能再套 softmax
    optimizer = torch.optim.Adam(model.parameters(), lr=lr)
    loss_fn = nn.CrossEntropyLoss()

    # 早停
    early_stop = EarlyStopping(patience=patience)

    # 训练历史：每轮追加一条 loss，stopped_at 记录实际训练到第几轮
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
