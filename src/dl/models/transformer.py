# src/dl/models/transformer.py
# ============================================================
# TinyViT —— 极简 Vision Transformer 骨架
# 用于跑通深度学习 pipeline，结构以实际训练为准
# 输入：(B, 14, 9, 9)  →  输出：(B, 4)
# ============================================================
from __future__ import annotations

import torch
import torch.nn as nn
import math

from src.dl.constants import N_CHANNELS, N_CLASSES, PATCH_SIZE


class TinyViT(nn.Module):
    """
    极简 Vision Transformer（轻量版）。

    核心思路：
    1. 将 9×9 邻域块切成若干小 patch（3×3 → 共 9 个 patch）
    2. 每个 patch 线性映射为一个 token 向量
    3. 加入可学习的 CLS token，拼接后送入 Transformer Encoder
    4. 取 CLS token 的输出做分类

    结构参数（按约定 r5 §4.3：轻量 ViT 切片 8—16 像元、编码器 4—6 层）：
    - 输入切片 9×9（落在 8—16 像元区间）
    - patch_size = 3  →  token 数 = (9/3)² = 9
    - dim = 64        →  token 嵌入维度
    - depth = 4       →  Transformer Encoder 层数（约定下限）
    - nhead = 4       →  多头注意力头数

    注：网络深度/层数/窗口以实际训练为准，本骨架仅验证可运行。
    """

    def __init__(self, in_channels: int = N_CHANNELS,
                 n_classes: int = N_CLASSES,
                 patch_size: int = 3,
                 dim: int = 64,
                 depth: int = 4,
                 nhead: int = 4,
                 image_size: int = PATCH_SIZE):
        super().__init__()

        # 切块必须整除，否则 Conv2d 实际 token 数与 pos_embed 长度不一致，
        # 要到 forward 才报错，这里提前拦截
        if patch_size <= 0 or image_size % patch_size != 0:
            raise ValueError(
                f"image_size ({image_size}) must be divisible by patch_size ({patch_size})"
            )
        if dim % nhead != 0:
            raise ValueError(f"dim ({dim}) must be divisible by nhead ({nhead})")

        self.patch_size = patch_size
        self.dim = dim

        # token 数 = (image_size / patch_size)²
        # 9 / 3 = 3  →  3 × 3 = 9 tokens
        n_tokens = (image_size // patch_size) ** 2

        # patch 嵌入：用 Conv2d 等价于切块 + 线性映射
        # (B, 14, 9, 9) → (B, 64, 3, 3) → flatten → (B, 9, 64)
        self.proj = nn.Conv2d(
            in_channels, dim, kernel_size=patch_size, stride=patch_size
        )

        # 位置编码（可学习）
        # n_tokens + 1 因为额外加了 CLS token
        self.pos_embed = nn.Parameter(
            torch.zeros(1, n_tokens + 1, dim)
        )
        nn.init.trunc_normal_(self.pos_embed, std=0.02)

        # CLS token（可学习）
        self.cls_token = nn.Parameter(torch.zeros(1, 1, dim))
        nn.init.trunc_normal_(self.cls_token, std=0.02)

        # Transformer Encoder
        encoder_layer = nn.TransformerEncoderLayer(
            d_model=dim,
            nhead=nhead,
            dim_feedforward=dim * 2,
            batch_first=True,
            dropout=0.1,
        )
        self.blocks = nn.TransformerEncoder(encoder_layer, num_layers=depth)
        self.norm = nn.LayerNorm(dim)

        # 分类头
        self.head = nn.Linear(dim, n_classes)

    def forward(self, x: torch.Tensor) -> torch.Tensor:
        """
        Forward pass.

        Args:
            x: 输入张量, shape (B, C, H, W) = (B, 14, 9, 9)

        Returns:
            logits: shape (B, n_classes) = (B, 4)
        """
        B = x.size(0)

        # Patch 嵌入：(B, 14, 9, 9) → (B, 64, 3, 3) → (B, 9, 64)
        tokens = self.proj(x)                 # (B, dim, H', W')
        tokens = tokens.flatten(2).transpose(1, 2)  # (B, n_tokens, dim)

        # 拼接 CLS token：(B, 1, dim) + (B, 9, dim) → (B, 10, dim)
        cls = self.cls_token.expand(B, -1, -1)
        tokens = torch.cat([cls, tokens], dim=1)

        # 加位置编码
        tokens = tokens + self.pos_embed

        # Transformer Encoder
        tokens = self.blocks(tokens)
        tokens = self.norm(tokens)

        # 取 CLS token 输出做分类
        logits = self.head(tokens[:, 0])
        return logits


def count_parameters(model: nn.Module) -> int:
    """统计模型可训练参数量。"""
    return sum(p.numel() for p in model.parameters() if p.requires_grad)


# ============================================================
# 冒烟自检（纯断言、无输出；完整用例见 tests/test_transformer.py）
# ============================================================
if __name__ == "__main__":
    model = TinyViT()
    assert count_parameters(model) > 0, "模型应含可训练参数"
    assert model.pos_embed.shape == (1, 9 + 1, 64), "token 数应为 9 + 1 CLS"

    # 假输入 (batch=2, channels=14, H=9, W=9)
    x = torch.randn(2, N_CHANNELS, PATCH_SIZE, PATCH_SIZE)
    with torch.no_grad():
        out = model(x)
    assert out.shape == (2, N_CLASSES), \
        f"输出 shape 不对: {tuple(out.shape)}, 应为 (2, {N_CLASSES})"
