# src/dl/models/transformer.py
# ============================================================
# TinyViT —— 极简 Vision Transformer 骨架
# 用于跑通深度学习 pipeline，结构以实际训练为准
# 输入：(B, 14, 9, 9)  →  输出：(B, 4)
# ------------------------------------------------------------
# 形状记号（全文通用）：
#   B  = batch，一次喂给模型的样本个数（冒烟块里是 2）
#   C  = 通道数 = 14 维特征（6 反射率 + 4 指数 + 4 纹理）
#   H,W= 邻域块高宽，本骨架 9×9
#   L  = 序列长度，也就是 token 个数（本骨架 9 个图像 token + 1 个 CLS = 10）
#   D  = dim，每个 token 的向量长度（本骨架 64）
#
# 与 CNN 最大的区别：CNN 保留 (B,C,H,W) 四维；ViT 先把图切成小块，
# 把每块压成一个向量，再排成一条序列 (B, L, D)，后续全用 Attention 处理。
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

        # patch 嵌入：用 Conv2d 等价实现「切块 + 线性映射」
        #   in_channels =14       ：输入 14 个特征通道
        #   out_channels=64(=dim) ：每个 3×3 小块被压成一个 64 维向量，必须与后面 token 维度一致
        #   kernel_size =3        ：一个 patch 就是 3×3 窗口
        #   stride      =3        ：窗口每次移动 3 格，块之间不重叠、不遗漏
        #   padding     默认 0    ：不补边，所以空间尺寸 9 → (9-3)/3+1 = 3
        # 形状：(B, 14, 9, 9) → (B, 64, 3, 3)
        #       这里的 3×3 = 9 个「格子」，每个格子就是一个 token 的 64 维向量
        # 为什么要用 Conv2d 而不是真的切块：卷积的 stride=kernel 时，每个输出位置
        # 恰好只由一个不重叠的 patch 决定，效果等价，但能用 GPU 高效并行
        self.proj = nn.Conv2d(
            in_channels, dim, kernel_size=patch_size, stride=patch_size
        )

        # 位置编码（可学习参数，不是网络层，没有 forward）
        # 形状：(1, n_tokens + 1, dim) = (1, 10, 64)
        #   第 0 维写 1：为了 broadcast，加到 (B, 10, 64) 上时自动复制 B 份，不额外占参数
        #   长度 10    ：9 个图像 token + 1 个 CLS token
        #   64         ：与每个 token 的向量长度一致
        # 作用：Attention 本身不知道 token 谁在前谁在后（顺序无关），加一份可学的位置向量
        #       才能区分"左上角那块"和"右下角那块"
        self.pos_embed = nn.Parameter(
            torch.zeros(1, n_tokens + 1, dim)
        )
        # trunc_normal_(张量, std=0.02)：截断正态初始化
        #   均值 0、标准差 0.02；超出 [-2σ, 2σ] 的采样值会被重抽，
        #   避免少数初始值过大导致训练初期不稳定
        nn.init.trunc_normal_(self.pos_embed, std=0.02)

        # CLS token（可学习参数）：一个"汇总位"，最后用它代表整块邻域去做分类
        # 形状：(1, 1, 64)
        #   B 维=1   ：所有样本共用同一个 CLS，靠 expand 复制成 B 份（不会变成 B 个参数）
        #   中间 1   ：它在序列里只占 1 个位置，会被拼在索引 0
        #   64       ：必须和图像 token 同维度，才能拼接、才能一起进 Attention
        self.cls_token = nn.Parameter(torch.zeros(1, 1, dim))
        nn.init.trunc_normal_(self.cls_token, std=0.02)

        # Transformer Encoder：让 L 个 token 互相做自注意力，交换全局信息
        # 下面全是 TransformerEncoderLayer 的入参：
        #   d_model=64          ：每个 token 的向量长度（必须等于 proj 的 out_channels）
        #   nhead=4             ：4 个注意力头，把 64 维均分，每头 64/4=16 维，
        #                         每个头学一种"关注方式"，最后拼回去
        #                         （64 必须能被 4 整除，否则 __init__ 开头已提前报错）
        #   dim_feedforward=128 ：前馈子层的隐藏宽度。论文默认 4×d_model=256，这里轻量化取 2×
        #   batch_first=True    ：输入输出按 (B, L, D) 排列；若 False 则是 (L, B, D)
        #   dropout=0.1         ：训练时随机丢弃 10% 的激活值，抑制过拟合（eval 时自动关闭）
        # 形状：(B, 10, 64) → (B, 10, 64)   ← 注意力只改数值，不改形状
        encoder_layer = nn.TransformerEncoderLayer(
            d_model=dim,
            nhead=nhead,
            dim_feedforward=dim * 2,
            batch_first=True,
            dropout=0.1,
        )
        # num_layers=depth=4：把上面这层堆叠 4 次（约定 r5 §4.3 要求编码器 4—6 层）
        # 形状不变：(B, 10, 64) → (B, 10, 64)
        self.blocks = nn.TransformerEncoder(encoder_layer, num_layers=depth)
        # LayerNorm(dim)：对每个 token 的 64 维向量做归一化（减均值、除标准差），
        #   再乘一个可学缩放、加一个可学平移；作用是稳定数值、加快收敛
        # 形状不变：(B, 10, 64) → (B, 10, 64)
        self.norm = nn.LayerNorm(dim)

        # 分类头：Linear(in_features=64, out_features=4)
        # 输入是 CLS 那一个 token 的 64 维，输出 4 个类别得分
        # 形状：(B, 64) → (B, 4)
        self.head = nn.Linear(dim, n_classes)

    def forward(self, x: torch.Tensor) -> torch.Tensor:
        """
        前向传播：输入邻域块 → 输出 4 个类别得分。

        Args:
            x: 输入张量, shape (B, C, H, W) = (B, 14, 9, 9)
               B=batch 样本数, C=14 维特征, H/W=邻域块高宽

        Returns:
            logits: shape (B, n_classes) = (B, 4)

        形状变化全程：
            (B, 14, 9, 9)
              → proj+flatten+transpose → (B, 9, 64)     9 个图像 token
              → 拼 CLS                 → (B, 10, 64)
              → 加位置编码             → (B, 10, 64)
              → Encoder+LayerNorm      → (B, 10, 64)
              → 取 [:, 0]              → (B, 64)       只留 CLS
              → Linear                 → (B, 4)
        """
        B = x.size(0)   # 取第 0 维 = batch 大小（B 在最后 expand 时要用到）

        # ① Patch 嵌入：(B, 14, 9, 9) → (B, 64, 3, 3) → (B, 9, 64)
        tokens = self.proj(x)                 # (B, dim, H', W') = (B, 64, 3, 3)
        # flatten(2)：从第 2 维起把 H'、W' 压成一维 → (B, 64, 9)，9 = 3×3 个 patch
        # transpose(1, 2)：交换第 1、2 维 → (B, 9, 64)，即"9 个 token，每个 64 维"
        #   必须换：Attention 要求形状是 (B, 序列长度, 每项维度)，通道不能夹在中间
        tokens = tokens.flatten(2).transpose(1, 2)  # (B, n_tokens, dim)

        # ② 拼接 CLS token：(B, 1, 64) 与 (B, 9, 64) 在第 1 维拼接 → (B, 10, 64)
        #    expand(B, -1, -1)：-1 表示该维保持原样，把 (1,1,64) 广播成 (B,1,64)
        cls = self.cls_token.expand(B, -1, -1)
        #    cat(..., dim=1)：沿 token 维拼接，CLS 固定排在索引 0
        tokens = torch.cat([cls, tokens], dim=1)

        # ③ 加位置编码：(B, 10, 64) + (1, 10, 64) → (B, 10, 64)
        #    第 0 维的 1 自动广播成 B，逐元素相加，形状不变
        tokens = tokens + self.pos_embed

        # ④ Transformer Encoder：(B, 10, 64) → (B, 10, 64)，形状不变，token 之间交换信息
        tokens = self.blocks(tokens)
        tokens = self.norm(tokens)   # LayerNorm，形状不变

        # ⑤ 取 CLS token 做分类：tokens[:, 0] → (B, 64) → Linear → (B, 4)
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
