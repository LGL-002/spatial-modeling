# 07 · Transformer 与自注意力（TinyViT）

> CNN 只看**局部**（3×3 窗口），堆很多层才能"看到"远处。
> Transformer 让块内**任意两个位置直接对话**，一次就拿到全局关系。
> 对应代码：[models/transformer.py](file:///e:/develop/engineering_pratice/program/spatial-modeling/src/dl/models/transformer.py)

---

## 1. 为什么要它：CNN 的盲区

建成区常常是**条带状**（沿道路延伸）或**大片连续**（整个街区）。3×3 卷积一次只能看 3 米级范围，要靠堆深才能覆盖，容易"只见树木不见森林"。

自注意力的做法：9×9 块里，让每个位置去"打量"块内所有其他位置，学出"我和谁关系密切"。于是"整条街都是建成区"这种长程模式能一次被捕捉。这正是方案 2.2.2 说的"深度学习进阶模型检验传统模型上限"。

---

## 2. 第一步：把图像切成 token（patch embedding）

**对应代码**：[transformer.py#L52-L54#L52-L54#L52-L54#L52-L54](file:///e:/develop/engineering_pratice/program/spatial-modeling/src/dl/models/transformer.py#L52-L54)（`self.proj = nn.Conv2d(in_channels, dim, kernel_size=patch_size, stride=patch_size)`）

```python
self.proj = nn.Conv2d(in_channels, dim, kernel_size=patch_size, stride=patch_size)
```

这是全篇最巧的一行：**用"卷积核大小 = 步长 = 3"的卷积，等价于"把 9×9 切成不重叠的 3×3 小方块，每块线性映射成一个向量"**。

```
输入 (14, 9, 9)
  ↓ Conv2d(14→64, k=3, s=3)     每 3×3 区域压成一个 64 维向量
(64, 3, 3)                      9/3 = 3，所以 3×3 = 9 个 token
  ↓ flatten(2).transpose(1,2)
(9, 64)                         9 个 token，每个 64 维
```

为什么这么切：Transformer 的输入必须是**序列**（一串向量），图像是二维网格，得先"序列化"。每个 token 代表原图 3×3 的一小片，共 9 个。

---

## 3. 第二步：CLS token + 位置编码

**对应代码**：[transformer.py#L58-L67#L58-L67#L58-L67#L58-L67](file:///e:/develop/engineering_pratice/program/spatial-modeling/src/dl/models/transformer.py#L58-L67)（`pos_embed` 在 L58、`cls_token` 在 L64、`trunc_normal_` 初始化在 L66-L67）

```python
self.pos_embed = nn.Parameter(torch.zeros(1, n_tokens + 1, dim))   # 10 个位置
self.cls_token = nn.Parameter(torch.zeros(1, 1, dim))              # 1 个汇总位
```

两个可学习参数：

| 组件                | 作用                                                                                      | 类比                             |
| ------------------- | ----------------------------------------------------------------------------------------- | -------------------------------- |
| **CLS token** | 一个"空座位"，不携带任何图像信息，专门用来汇总全局信息；最后拿它的输出做分类              | 会议主持人，听所有人发言后做总结 |
| **位置编码**  | 告诉模型"这个 token 原本在左上还是右下"。因为注意力本身不关心顺序，不加它就等于把图像打乱 | 座位号                           |

`n_tokens + 1` 里的 `+1` 就是给 CLS 留的位置。

`nn.init.trunc_normal_` 是初始化方式（截断正态分布，标准差 0.02），属于 ViT 的标准做法，防止初始值太大导致训练不稳。

---

## 4. 第三步：自注意力到底在算什么

`nn.TransformerEncoderLayer`（[transformer.py#L68-L74#L68-L74#L68-L74#L68-L74](file:///e:/develop/engineering_pratice/program/spatial-modeling/src/dl/models/transformer.py#L68-L74)）内部的核心是：

```
每个 token 生成三个向量：Query(我在找什么) / Key(我是什么) / Value(我能提供什么)
相似度 = Q · Kᵀ  →  归一化成权重(softmax)  →  加权求和 Σ(权重 × V)
```

直觉版：**9 个人开会，每人先亮出"我想找什么样的信息"（Q），再亮出"我这边有什么"（K）。两两比对匹配度，匹配度高的多听几句（权重），最后按权重把大家的内容（V）混成自己的新认知。**

关键区别：

| 模型     | 每个位置能看到谁                      | 代价                      |
| -------- | ------------------------------------- | ------------------------- |
| CNN      | 只有 3×3 邻域，远处靠堆层间接传      | 层数多才够                |
| 自注意力 | **一次看到块内全部 9 个 token** | 计算量随 token 数平方增长 |

这就是"长程依赖"能力的来源，也是它的代价：token 越多越吃显存（方案难点四"轻量 ViT/Swin 控制规模"）。

---

## 5. 第四步：Encoder 堆叠 + 分类头

**对应代码**：[transformer.py#L68-L79#L68-L79#L68-L79#L68-L79](file:///e:/develop/engineering_pratice/program/spatial-modeling/src/dl/models/transformer.py#L68-L79)（`encoder_layer` 在 L68、`blocks` 在 L75、`head` 在 L79）

```python
encoder_layer = nn.TransformerEncoderLayer(
    d_model=dim,            # 每个 token 的向量长度 = 64
    nhead=nhead,            # 4 个注意力头：把 64 维切成 4 份，各自独立关注不同类型的关联
    dim_feedforward=dim*2,  # 前馈网络（每个 token 自己再加工一遍）
    batch_first=True,       # 输入格式是 (B, 序列长, 维度) 而不是 (序列, B, 维度)
)
self.blocks = nn.TransformerEncoder(encoder_layer, num_layers=depth)  # 叠 4 层
self.norm = nn.LayerNorm(dim)
self.head = nn.Linear(dim, n_classes)
```

**多头（nhead=4）**：相当于 4 个人分别从不同角度开会——有人关注"纹理相似"，有人关注"亮度相似"——最后合并。比单头更丰富，参数几乎不增加。

**最后只取 `tokens[:, 0]`**（[transformer.py#L109#L109#L109#L109](file:///e:/develop/engineering_pratice/program/spatial-modeling/src/dl/models/transformer.py#L109)）：0 号就是 CLS token，它已经汇总了全局信息，经过 `Linear(64→4)` 得到 4 个类别分数。位置编码的加法在 [L102](file:///e:/develop/engineering_pratice/program/spatial-modeling/src/dl/models/transformer.py#L102)（`t = t + self.pos_embed`）。

完整数据流：

```
(14,9,9) → Conv2d(k=3,s=3) → (64,3,3) → 拉平 → (9,64)
           → 拼 CLS → (10,64) → 加位置编码 → 4 层 Encoder
           → 取 0 号 → (64,) → Linear → (4,)
```

---

## 6. 参数量 143,108 的构成（大致）

| 部分                                      | 估算                                                                   |
| ----------------------------------------- | ---------------------------------------------------------------------- |
| patch 投影 Conv2d(14→64,k3)              | `14×64×3×3 + 64` = 8,128                                          |
| CLS + 位置编码                            | `64 + 10×64` = 704                                                  |
| 4 层 Encoder（注意力 + 前馈 + LayerNorm） | 每层 `12,480 + 4,160 + 8,320 + 8,256 + 256` = 33,472，4 层共 133,888 |
| 末层 LayerNorm                            | 128                                                                    |
| 分类头 Linear(64→4)                      | 260                                                                    |
| **合计**                            | **143,108** ✅                                                   |

> 对比 CNN 的 39,268：这个"极小"的 Transformer 参数量已是 CNN 的 3.6 倍，且真实 ViT 通常是几百万级。这就是为什么方案强调"轻量"。

---

## 7. 小样本为什么更难训 Transformer

| 现象         | 原因                                                   |
| ------------ | ------------------------------------------------------ |
| 需要更多数据 | 没有卷积那种"平移不变"的先验，一切靠数据学             |
| 更易过拟合   | 参数多、先验少，小样本容易背答案                       |
| 显存更吃紧   | 注意力矩阵是 `token×token`（9×9 还好，块大了就爆） |
| 对学习率敏感 | 常需 warmup + 较小 lr                                  |

所以本项目把它定位为"进阶对照组"：先用 CNN 打底，Transformer 用来验证"更强结构是否真能提升"，而不是默认它就更好。

---

## 8. 常见坑

| 坑                       | 症状                                   | 解法                              |
| ------------------------ | -------------------------------------- | --------------------------------- |
| 忘 `batch_first=True`  | 维度错位，报 shape 不匹配              | EncoderLayer 里显式写             |
| 忘加位置编码             | 能跑，但精度异常低（图像被当无序集合） | `tokens + pos_embed`            |
| patch_size 不整除        | `9//3=3` 没问题；若 patch=2 会丢边   | 选能整除的 patch                  |
| 拿所有 token 平均做分类  | 也能跑，但与 CLS 设计不符              | 用 `tokens[:, 0]`               |
| token 数随块大小平方增长 | 显存爆                                 | 控制 PATCH_SIZE 或加大 patch_size |

---

## 动手练习

1. 跑冒烟块与用例（冒烟块纯断言、无输出；用例覆盖 token 数与整除校验）：

```powershell
python -m src.dl.models.transformer
pytest tests/test_transformer.py -v
```

2. 手工验证切块逻辑：

```python
import torch
from src.dl.models.transformer import TinyViT
m = TinyViT()
x = torch.zeros(1, 14, 9, 9)
t = m.proj(x)
print(t.shape)                       # torch.Size([1, 64, 3, 3])  9 个 3×3 小块
print(t.flatten(2).transpose(1, 2).shape)   # torch.Size([1, 9, 64])
```

3. 把 `depth` 从 4 改成 6（约定上限），看参数量增加多少，思考"加深一定更好吗"。
4. 回答：为什么 CNN 不需要位置编码，而 Transformer 必须要有？（提示：卷积的滑动窗口天然带"邻接"结构）
