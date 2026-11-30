# 06 · PyTorch 机制与卷积网络（CNN）

> 本篇讲两件事：**PyTorch 是怎么组织一个模型的**，**卷积到底在算什么**。
> 对应代码：[modelsX/cnn.py](file:///e:/develop/engineering_pratice/program/spatial-modeling/src/dl/models/cnn.py)

---

## 1. 从 NumPy 到 PyTorch：为什么不用 NumPy 算

| 能力             | NumPy | PyTorch                       |
| ---------------- | ----- | ----------------------------- |
| 多维数组运算     | ✅    | ✅（叫 Tensor）               |
| 自动求导（梯度） | ❌    | ✅ `loss.backward()` 一句话 |
| GPU 加速         | ❌    | ✅ `.to("cuda")`            |
| 神经网络层       | ❌    | ✅ `nn.Conv2d` 等现成零件   |

结论：**数据准备用 NumPy，模型计算用 PyTorch**。两者转换只有一行：

```python
x = torch.from_numpy(patch[None])   # ndarray (14,9,9) → Tensor (1,14,9,9)
```

`patch[None]` 是在最前面加一个维度（等于 `patch[np.newaxis]`），把单块变成"批大小=1 的一批"。模型永远接受四维输入 `(B, C, H, W)`。

---

## 2. `nn.Module`：所有模型的父类

**对应代码**：[cnn.py#L15-L66](file:///e:/develop/engineering_pratice/program/spatial-modeling/src/dl/models/cnn.py#L15-L66)（`SimpleCNN` 类，含 `__init__` 与 `forward`）

```python
class SimpleCNN(nn.Module):
    def __init__(self, in_channels=N_CHANNELS, n_classes=N_CLASSES):
        super().__init__()               # ① 必须第一行
        self.features = nn.Sequential(...)   # ② 定义"有哪些层"
        self.classifier = nn.Sequential(...)

    def forward(self, x):                # ③ 定义"数据怎么流过这些层"
        x = self.features(x)
        x = self.classifier(x)
        return x
```

三条必须记住的规则：

1. **`super().__init__()`**：不写它，PyTorch 无法登记你定义的层，运行时报错。
2. **层写在 `__init__` 里，计算写在 `forward` 里**。这是分工：`__init__` = 装配零件，`forward` = 开机运转。
3. **永远不要手动调用 `forward`**，而是 `model(x)`。因为 `model(x)` 内部除了调 `forward`，还处理了钩子等额外逻辑。

**`nn.Sequential` 是什么**：一个"管道"，按顺序把层串起来，数据依次流过。等价于手写：

```python
x = self.conv1(x); x = self.relu1(x); x = self.pool1(x) ...
```

用 Sequential 只是更简洁。

---

## 3. 卷积：3×3 的滑动放大镜

**对应代码**：[cnn.py#L34-L41](file:///e:/develop/engineering_pratice/program/spatial-modeling/src/dl/models/cnn.py#L34-L41)（`features` 卷积块，第一个 `Conv2d` 在 L35）

```python
nn.Conv2d(in_channels, 32, kernel_size=3, padding=1)
```

参数逐个解释：

| 参数              | 本项目取值 | 含义                                                               |
| ----------------- | ---------- | ------------------------------------------------------------------ |
| `in_channels`   | 14         | 输入有 14 个图层，卷积核必须"一视同仁地看 14 层"                   |
| `out_channels`  | 32         | 用 **32 个不同的核**，产出 32 张特征图（每张关注不同的模式） |
| `kernel_size=3` | 3×3       | 窗口大小，每次看 3×3 邻域                                         |
| `padding=1`     | 1          | 四周补 1 圈 0，使输出尺寸不变（3×3 核不加 padding 会缩小 2）      |

**它在算什么**：拿着一个 3×3×14 的小立方体在图上滑动，每个位置做一次加权求和（权重是可学习的）。滑完一遍就得到一张特征图。32 个核 → 32 张图。

**输出尺寸公式**：

```
H_out = (H_in + 2*padding - kernel_size) / stride + 1
```

代入：`(9 + 2*1 - 3)/1 + 1 = 9`。所以 `padding=1` 正好让 9×9 保持不变。

**为什么需要卷积而不是全连接**：全连接要把 14×9×9=1134 个数一次性拍平，参数爆炸且丢失空间结构；卷积只学"局部小窗口的权重"，参数少、还天然利用邻域关系。

---

## 4. ReLU、MaxPool、Flatten、Linear

**对应代码**：[cnn.py#L47-L52](file:///e:/develop/engineering_pratice/program/spatial-modeling/src/dl/models/cnn.py#L47-L52)（`classifier` 分类头，`Linear(64*2*2, 64)` 在 L49）

| 层           | 代码                   | 作用                         | 一句话记忆                               |
| ------------ | ---------------------- | ---------------------------- | ---------------------------------------- |
| ReLU         | `nn.ReLU()`          | 把负数变 0，正数不变         | 给模型"非线性"，否则多层等价于一层       |
| MaxPool2d(2) | `nn.MaxPool2d(2)`    | 每 2×2 取最大值             | 缩小一半尺寸、保留最显著特征、扩大感受野 |
| Flatten      | `nn.Flatten()`       | 把 `(64,2,2)` 拉成 `256` | 卷积部分 → 全连接部分的转接             |
| Linear       | `nn.Linear(256, 64)` | 全连接层，矩阵乘法           | 把"空间特征"汇总成"类别判断依据"         |

**尺寸一路推演**（这是理解 CNN 最关键的一步）：

```
输入            (14, 9, 9)
Conv2d(32,3,p1) → (32, 9, 9)      尺寸不变
MaxPool2d(2)    → (32, 4, 4)      9 → 4（向下取整）
Conv2d(64,3,p1) → (64, 4, 4)
MaxPool2d(2)    → (64, 2, 2)      4 → 2
Flatten         → (256,)          64*2*2 = 256  ← 这解释了写死的 256
Linear(256→64)  → (64,)
Linear(64→4)    → (4,)            4 个类别分数 = logits
```

> **重点**：`nn.Linear(64*2*2, 64)` 里的 `2*2` 不是随便写的，是"9 经过两次池化"的必然结果。若把 `PATCH_SIZE` 改成 15，这里会变成 `64*3*3=576`（旧版骨架即如此）。**改块大小必须同步改这里**。

---

## 5. 输出 4 个数字怎么变成类别

**对应代码**：[cnn.py#L54-L66](file:///e:/develop/engineering_pratice/program/spatial-modeling/src/dl/models/cnn.py#L54-L66)（`forward` 返回 4 维 logits）

`forward` 返回的是 **logits**（原始分数，可能是负数、可大可小），不是概率。

- 要概率：`softmax(logits)`（本项目训练时不需要，`CrossEntropyLoss` 内部已含 softmax）；
- 要类别：`logits.argmax(dim=1) + 1` —— 取分数最大的下标（0~3），再 `+1` 变成业务编码 1~4。

---

## 6. 参数量：39,268 是怎么来的

**对应代码**：[cnn.py#L69-L71](file:///e:/develop/engineering_pratice/program/spatial-modeling/src/dl/models/cnn.py#L69-L71)

```python
def count_parameters(model):
    return sum(p.numel() for p in model.parameters() if p.requires_grad)
```

手工核算：

| 层             | 计算                                 | 参数                |
| -------------- | ------------------------------------ | ------------------- |
| Conv1          | `14×32×3×3 + 32`（权重 + 偏置） | 4,064               |
| Conv2          | `32×64×3×3 + 64`                | 18,496              |
| FC1            | `256×64 + 64`                     | 16,448              |
| FC2            | `64×4 + 4`                        | 260                 |
| **合计** |                                      | **39,268** ✅ |

对得上就说明你真的看懂了每一层。

---

## 7. 自测怎么跑

**对应代码**：[cnn.py#L78-L88](file:///e:/develop/engineering_pratice/program/spatial-modeling/src/dl/models/cnn.py#L78-L88)（`__main__` 冒烟块）

```powershell
python -m src.dl.models.cnn      # 纯断言，通过即退出码 0、无输出
pytest tests/test_cnn.py -v      # 完整用例：shape / dtype / 参数量 / 梯度回传 / 通道数异常
```

冒烟块只保留断言，不再打印中间结果（规范要求验证一律用 assert）。量化结论由 pytest 用例断言：
输入 `[2, 14, 9, 9]` → 输出 `[2, 4]`；参数量 39,268；每个参数都能收到梯度。

---

## 8. 常见坑

| 坑                             | 症状                                          | 原因/解法                               |
| ------------------------------ | --------------------------------------------- | --------------------------------------- |
| 忘记 `super().__init__()`    | `AttributeError` / 层没注册                 | 补上并放第一行                          |
| 改 PATCH_SIZE 没改 Linear 输入 | `mat1 and mat2 shapes cannot be multiplied` | 重算 `64*(size/4)^2`（9→2×2=256）   |
| 用手调 `model.forward(x)`    | 一般也能跑，但绕过了钩子                      | 统一用 `model(x)`                     |
| 拿 logits 当概率               | 数值不在 0~1                                  | 需要概率就 softmax                      |
| 训练时忘了 `model.train()`   | Dropout/BN 行为不对                           | 训练前 `.train()`，验证前 `.eval()` |

---

## 动手练习

1. 跑一次自测，记录参数量，然后自己加一层 `nn.Conv2d(64, 128, 3, padding=1)`（注意尺寸变化），再算一次参数量，看差多少。
2. 把 `PATCH_SIZE` 改成 15 跑自测，观察报错信息，理解"为什么 2*2 必须跟着改成 3*3"（改完恢复 9）。
3. 用纯 PyTorch 验证卷积尺寸公式：

```python
import torch, torch.nn as nn
x = torch.zeros(1, 14, 9, 9)
print(nn.Conv2d(14, 32, 3, padding=1)(x).shape)   # torch.Size([1, 32, 9, 9])
```

4. 回答：为什么 `MaxPool2d(2)` 能把 9 变成 4 而不是 4.5？（提示：向下取整，最后一行/列被丢弃）
