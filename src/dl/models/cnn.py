# src/dl/models/cnn.py
# ============================================================
# SimpleCNN —— 极简 CNN 骨架
# 用于跑通深度学习 pipeline，结构以实际训练为准
# 输入：(B, 14, 9, 9)  →  输出：(B, 4)
# ------------------------------------------------------------
# 形状记号（全文通用，读注释前先记住这四个字母）：
#   B     = batch，一次喂给模型的样本个数（冒烟块里是 2）
#   C     = 通道数，也就是每个像元带的特征维数 = 14
#           （6 反射率 + 4 指数 + 4 纹理，顺序见 constants.BAND_ORDER）
#   H, W  = 一张邻域块的高、宽（像元数），本骨架为 9×9
#   末尾的 4 = 类别数（1 城镇 / 2 植被 / 3 耕地 / 4 水域）
#
# 卷积层做的事一句话概括：把 "C 个特征通道" 换成 "out_channels 张特征图"，
# 空间尺寸 H、W 则由 kernel_size / padding / stride 三者共同决定：
#   H_out = floor((H + 2×padding - kernel_size) / stride) + 1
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

        # 特征提取 backbone：两次「卷积 → 激活 → 池化」
        # 通道 14 → 32 → 64 逐层变多（学会的特征越来越抽象），空间 9 → 4 → 2 逐层变小
        self.features = nn.Sequential(
            # Conv2d(in_channels=14, out_channels=32, kernel_size=3, padding=1)
            #   in_channels =14 ：输入 14 个特征通道
            #   out_channels=32 ：输出 32 个通道，即学出 32 张特征图
            #                     （每个输出通道有自己的一套 3×3×14 卷积核 + 1 个偏置）
            #   kernel_size =3  ：卷积核 3×3，每次只看中心像元周围 3×3 的邻域（抓局部纹理）
            #   padding     =1  ：四周补 1 圈 0，使 H/W 保持不变
            #                     不补的话 9 会变成 9-3+1=7，两次池化后就不是 2×2 了
            #   stride 默认 =1  ：卷积核每次移动 1 格，逐像元扫描
            # 形状：(B, 14, 9, 9) → (B, 32, 9, 9)
            nn.Conv2d(in_channels, 32, kernel_size=3, padding=1),
            # ReLU：逐元素 max(0, x)，负值变 0。
            # 作用：给网络引入非线性（否则多层卷积叠起来仍等价于一次线性变换）；形状不变
            nn.ReLU(inplace=True),
            # MaxPool2d(kernel_size=2, stride=2)：2×2 窗口取最大值，H、W 各减半
            #   kernel_size=2：窗口 2×2
            #   stride     =2：每次移动 2 格，窗口不重叠
            # 作用：下采样，减少计算量并扩大后续层的感受野
            # 形状：(B, 32, 9, 9) → (B, 32, 4, 4)   ← 9 是奇数，向下取整得到 4
            nn.MaxPool2d(kernel_size=2, stride=2),

            # 第二层卷积：32 → 64 个通道，3×3 核，padding=1（H/W 仍不变）
            # 形状：(B, 32, 4, 4) → (B, 64, 4, 4)
            nn.Conv2d(32, 64, kernel_size=3, padding=1),
            nn.ReLU(inplace=True),
            # 形状：(B, 64, 4, 4) → (B, 64, 2, 2)
            nn.MaxPool2d(kernel_size=2, stride=2),
        )

        # 分类头：把 64×2×2 的特征图压成 4 个类别得分
        # 9×9 → pool → 4×4 → pool → 2×2，所以 64 × 2 × 2 = 256
        # 注：块大小改动后此处必须同步（约定 r5 取 9×9）
        self.classifier = nn.Sequential(
            # Flatten：从第 1 维起全部压平（第 0 维 B 保留）
            # 形状：(B, 64, 2, 2) → (B, 256)   64×2×2 = 256
            nn.Flatten(),
            # Linear(in_features=256, out_features=64)：全连接层
            #   每个输出 = 全部 256 个输入 × 各自权重 求和 + 1 个偏置
            #   参数量 = 256×64 + 64 = 16,448
            # 形状：(B, 256) → (B, 64)
            nn.Linear(64 * 2 * 2, 64),
            nn.ReLU(inplace=True),
            # Linear(64, n_classes)：输出 4 个类别的 logits（原始得分，未过 softmax）
            # 参数量 = 64×4 + 4 = 260
            # 形状：(B, 64) → (B, 4)
            nn.Linear(64, n_classes),
        )

    def forward(self, x: torch.Tensor) -> torch.Tensor:
        """
        前向传播：输入邻域块 → 输出 4 个类别得分。

        Args:
            x: 输入张量, shape (B, C, H, W) = (B, 14, 9, 9)
               B=batch 样本数, C=14 维特征, H/W=邻域块高宽

        Returns:
            logits: 未归一化的类别预测, shape (B, n_classes) = (B, 4)
                    第 k 列数值越大，越可能属于第 k 类（0-based，+1 才对应 class_code）

        形状变化全程（可以照着这条链自己验算）：
            (B, 14, 9, 9)
              → features  → (B, 64, 2, 2)
              → Flatten   → (B, 256)
              → Linear    → (B, 64)
              → Linear    → (B, 4)
        """
        # features 内部：(B,14,9,9)→(B,32,9,9)→(B,32,4,4)→(B,64,4,4)→(B,64,2,2)
        x = self.features(x)
        # classifier 内部：(B,64,2,2)→(B,256)→(B,64)→(B,4)
        x = self.classifier(x)
        return x


def count_parameters(model: nn.Module) -> int:
    """统计模型可训练参数量。"""
    return sum(p.numel() for p in model.parameters() if p.requires_grad)


# ============================================================
# 冒烟自检（纯断言、无输出；完整用例见 tests/test_cnn.py）
# ============================================================
if __name__ == "__main__":
    model = SimpleCNN()
    assert count_parameters(model) > 0, "模型应含可训练参数"

    # 假输入 (batch=2, channels=14, H=9, W=9)
    x = torch.randn(2, N_CHANNELS, PATCH_SIZE, PATCH_SIZE)
    with torch.no_grad():
        out = model(x)
    assert out.shape == (2, N_CLASSES), \
        f"输出 shape 不对: {tuple(out.shape)}, 应为 (2, {N_CLASSES})"
