# src/dl/models/cnn.py
# ============================================================
# SimpleCNN —— 极简 CNN 骨架
# 用于跑通深度学习 pipeline，结构以实际训练为准
# 输入：(B, 14, 9, 9)  →  输出：(B, 4)
# ============================================================
from __future__ import annotations

import torch
import torch.nn as nn

from src.dl.constants import N_CHANNELS, N_CLASSES, PATCH_SIZE


class SimpleCNN(nn.Module):
    """
    极简 CNN 分类器。

    结构：
    - Conv2d(14→32, 3×3) + ReLU + MaxPool2d(2)   →  输出 (32, 4, 4)
    - Conv2d(32, 64, 3×3) + ReLU + MaxPool2d(2)   →  输出 (64, 2, 2)
    - Flatten(64*2*2=256) → Linear(256→64) + ReLU → Linear(64→4)

    注：网络深度/层数/通道数以实际训练效果为准，本骨架仅验证可运行。
    """

    def __init__(self, in_channels: int = N_CHANNELS,
                 n_classes: int = N_CLASSES):
        super().__init__()
        self.in_channels = in_channels
        self.n_classes = n_classes

        # 特征提取 backbone
        self.features = nn.Sequential(
            nn.Conv2d(in_channels, 32, kernel_size=3, padding=1),
            nn.ReLU(inplace=True),
            nn.MaxPool2d(kernel_size=2, stride=2),

            nn.Conv2d(32, 64, kernel_size=3, padding=1),
            nn.ReLU(inplace=True),
            nn.MaxPool2d(kernel_size=2, stride=2),
        )

        # 分类头
        # 9×9 → pool → 4×4 → pool → 2×2
        # 64 × 2 × 2 = 256
        # 注：块大小改动后此处必须同步（约定 r5 取 9×9）
        self.classifier = nn.Sequential(
            nn.Flatten(),
            nn.Linear(64 * 2 * 2, 64),
            nn.ReLU(inplace=True),
            nn.Linear(64, n_classes),
        )

    def forward(self, x: torch.Tensor) -> torch.Tensor:
        """
        Forward pass.

        Args:
            x: 输入张量, shape (B, C, H, W) = (B, 14, 9, 9)

        Returns:
            logits: 未归一化的类别预测, shape (B, n_classes) = (B, 4)
        """
        x = self.features(x)
        x = self.classifier(x)
        return x


def count_parameters(model: nn.Module) -> int:
    """统计模型可训练参数量。"""
    return sum(p.numel() for p in model.parameters() if p.requires_grad)


# ============================================================
# 快速自测
# ============================================================
if __name__ == "__main__":
    print("=" * 50)
    print("SimpleCNN 自测")
    print("=" * 50)

    model = SimpleCNN()
    n_params = count_parameters(model)
    print(f"模型参数量: {n_params:,}")

    # 假输入 (batch=2, channels=14, H=9, W=9)
    x = torch.randn(2, N_CHANNELS, PATCH_SIZE, PATCH_SIZE)
    with torch.no_grad():
        out = model(x)

    print(f"输入 shape:  {x.shape}")
    print(f"输出 shape: {out.shape}")
    assert out.shape == (2, N_CLASSES), \
        f"输出 shape 不对: {out.shape}, 应为 (2, {N_CLASSES})"

    print("\n✅ SimpleCNN forward OK")
