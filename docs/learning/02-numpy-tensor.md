# 02 · NumPy 数组与张量：先把 `(14, 9, 9)` 读明白

> 深度学习的输入永远是"一堆数排成多维表格"。读懂 shape（形状），就懂了一半。
> 本篇对应文件：[data_patch.py](file:///e:/develop/engineering_pratice/program/spatial-modeling/src/dl/data_patch.py)

---

## 1. shape 怎么读

| shape                | 有几个维度 | 读法                                           |
| -------------------- | ---------- | ---------------------------------------------- |
| `(200, 200)`       | 2          | 200 行 × 200 列（一张单波段灰度图）           |
| `(14, 200, 200)`   | 3          | **14 个图层**，每层 200×200（特征堆栈） |
| `(14, 9, 9)`     | 3          | 14 个通道，每个通道 9×9（一个邻域块）       |
| `(10, 14, 9, 9)` | 4          | 10 个邻域块打包成一批                          |
| `(2, 4)`           | 2          | 2 个样本，每个样本 4 个类别分数                |

**本项目铁律：通道在前 `(C, H, W)`**，不是 `(H, W, C)`。这来自 PyTorch 的约定（后面 03 会讲）。两期数据必须一致，否则模型无法复用。

**为什么是 14 个通道**（[constants.py#L15-L28](file:///e:/develop/engineering_pratice/program/spatial-modeling/src/dl/constants.py#L15-L28)：`N_CHANNELS` 与 `BAND_ORDER`）：

| 通道区间      | 内容                           | 为什么需要                                           |
| ------------- | ------------------------------ | ---------------------------------------------------- |
| 0~5（6 个）   | blue/green/red/nir/swir1/swir2 | 不同地物对不同波段的反射率不同，这是最基础的光谱信息 |
| 6~9（4 个）   | NDVI / NDWI / MNDWI / NDBI     | 把波段算成"指数"，放大植被/水体/建成区的差异         |
| 10~13（4 个） | GLCM 对比度/熵/同质性/方差     | 纹理，刻画"这块地是规则的还是破碎的"                 |

> 一个像元有 14 个数，一个 9×9 邻域块就有 14×9×9 = 1134 个数。这就是深度模型的输入量。

---

## 2. 生成假数据：`np.random` + 固定种子

**对应代码**：[data_patch.py#L24-L41](file:///e:/develop/engineering_pratice/program/spatial-modeling/src/dl/data_patch.py#L24-L41)（`make_fake_feature_stack`）

```python
def make_fake_feature_stack(height=200, width=200, n_channels=N_CHANNELS, seed=RANDOM_STATE):
    rng = np.random.RandomState(seed)
    stack = rng.rand(n_channels, height, width).astype("float32")
    return stack
```

三个要点：

1. `rng.rand(14, 200, 200)` 直接产出 shape 为 `(14, 200, 200)` 的 [0,1) 均匀随机数——**用一条语句造出"假影像"**。
2. `seed=42` 固定：同一个种子生成的随机数序列永远一样。这是"可复现"的底层机制（方案要求 `random_state=42`）。
3. `.astype("float32")`：深度学习默认用 32 位浮点，比 64 位省一半内存，精度够用。

**"可复现"到底可复现什么**：A 和你各自跑，只要种子、数据、代码一致，得到的数字就一致。换种子结果会变，但趋势不变——所以论文/报告里必须写明种子。

---

## 3. 索引：`stack[:, y, x]` 三个位置的含义

```python
patch[:, i, j] = stack[:, y, x]
```

逐个解：

| 写法               | 含义                                                                     |
| ------------------ | ------------------------------------------------------------------------ |
| `stack[y, x]`    | 取单点（这里会拿到 14 个数）                                             |
| `stack[:, y, x]` | 冒号 `:` 表示"这个维度全要"→ 取第 y 行第 x 列**全部 14 个通道** |
| `patch[:, i, j]` | 把上面那 14 个数写进 patch 的第 i 行第 j 列                              |

> 记忆：`:` = "我全都要"，写数字 = "只要这一个"。

---

## 4. 邻域块截取：为什么要双循环 + padding

**对应代码**：[data_patch.py#L73-L88](file:///e:/develop/engineering_pratice/program/spatial-modeling/src/dl/data_patch.py#L73-L88)（`extract_patch`）

```python
def extract_patch(stack, cy, cx, size=PATCH_SIZE):
    _, H, W = stack.shape          # 下划线 = 不要通道数，只取高宽
    half = size // 2               # 15 // 2 = 7（整除，向下取整）
    patch = np.zeros((stack.shape[0], size, size), dtype="float32")   # 先全填 0
    for i, dy in enumerate(range(-half, half + 1)):      # -7..+7 共 15 个
        for j, dx in enumerate(range(-half, half + 1)):
            y, x = cy + dy, cx + dx
            if 0 <= y < H and 0 <= x < W:                # 只在图内才取值
                patch[:, i, j] = stack[:, y, x]
    return patch
```

分四步理解：

1. **`half = size // 2 = 4`**：中心点左右各取 4 个，加上自己 = 9 个。
2. **先建一个全 0 的 9×9 画布**（`np.zeros`）。0 在这里表示"没有数据"（NoData）。
3. **双循环遍历 9×9 个相对位置**：`dy, dx` 是相对中心的偏移，`i, j` 是在 patch 里的位置。
4. **`if 0 <= y < H and 0 <= x < W`**：越界的像元不写，保持 0。这就是 **padding（补边）**。

**为什么必须 padding**：样本点可能落在图的最边上（比如 `cy=2`），周围 4 圈有一部分在图外。若不 padding 就得丢弃这些样本，样本本来就少，丢不起。实测 `(2, 2)` 补 448 个 0，`(0, 0)` 补 784 个，图中央则补 0。

> 直觉：就像给一张纸镶白边，保证"以任意一点为中心的 9×9 窗口"都能取到。

---

## 5. 批量截取：`np.stack` 把 N 个块叠成 N 维

**对应代码**：[data_patch.py#L106-L124](file:///e:/develop/engineering_pratice/program/spatial-modeling/src/dl/data_patch.py#L106-L124)（`extract_patches_batch`）

```python
patches = np.zeros((n, stack.shape[0], size, size), dtype="float32")
for idx in range(n):
    cy, cx = int(coords[idx, 0]), int(coords[idx, 1])
    patches[idx] = extract_patch(stack, cy, cx, size)
```

结果 shape `(N, 14, 9, 9)`。`int(...)` 是因为 numpy 整数类型在某些场景会引发类型错误，显式转成 Python int 更稳。

批量有用的原因：GPU 一次算 32 个块比算 32 次 1 个块快得多（并行）。

---

## 6. 坐标与标签：`np.column_stack` 和 1-based 编码

**对应代码**：[data_patch.py#L44-L67](file:///e:/develop/engineering_pratice/program/spatial-modeling/src/dl/data_patch.py#L44-L67)（`make_fake_samples`）

```python
coords = np.column_stack([rng.randint(0, height, n), rng.randint(0, width, n)])   # (N,2)
labels = rng.randint(1, n_classes + 1, n).astype("int64")                        # 取值 1..4
```

- `np.column_stack` 把两个一维数组按列拼成 `(N, 2)`，每行 `[cy, cx]`。
- `rng.randint(1, 5, n)` 的**上界不含**：取 1、2、3、4，正好对应 `CLASS_MAP` 的 1 城镇 / 2 植被 / 3 耕地 / 4 水域。
- ⚠️ 注意这里标签是 **1 起**（业务编码），而 PyTorch 的交叉熵损失要求 **0 起**。中间转换发生在 [train.py#L39-L41](file:///e:/develop/engineering_pratice/program/spatial-modeling/src/dl/train.py#L39-L41)（假数据 `self.labels = self.rng.randint(0, N_CLASSES, n)` 直接生成 0-based）和 [infer.py#L83](file:///e:/develop/engineering_pratice/program/spatial-modeling/src/dl/infer.py#L83)（`pred + 1` 转回业务编码）。这是本项目最容易搞混的一处，务必记住。

---

## 7. dtype：`float32` vs `int64`

| dtype       | 用在哪                  | 原因                       |
| ----------- | ----------------------- | -------------------------- |
| `float32` | 影像数值（特征、patch） | 省内存，GPU 计算主力类型   |
| `int64`   | 坐标、类别编码、预测图  | 类别是离散编号，不能带小数 |

如果把类别存成 float32，后面算混淆矩阵会出现 `1.0000001` 这种脏数据。

---

## 8. 常见坑清单

| 坑                           | 现象                                      | 正确做法                                                   |
| ---------------------------- | ----------------------------------------- | ---------------------------------------------------------- |
| 把 shape 读成 `(H, W, C)`  | 卷积层报 `expected 14 channels, got 15` | 本项目统一 `(C, H, W)`                                   |
| 忘记 padding                 | 边界样本 patch 全是黑的/报越界            | `np.zeros` 先建画布再填                                  |
| 用全局 `np.random.rand`    | 两次跑结果不同                            | `RandomState(seed)` 或 `np.random.seed(42)`            |
| 1-based / 0-based 混用       | 训练 loss 报 `index out of bounds`      | 训练 0-based，输出转 1-based                               |
| `int`/`float` dtype 混用 | `torch.from_numpy` 报类型错             | 显式 `astype` 或 `torch.tensor(..., dtype=torch.long)` |

---

## 动手练习

1. 验证 shape 语义：

```python
import numpy as np
from src.dl.data_patch import make_fake_feature_stack, extract_patch
s = make_fake_feature_stack()
print(s.shape)                              # (14, 200, 200)
p = extract_patch(s, 100, 100)
print(p.shape, p.dtype)                     # (14, 9, 9) float32
```

2. 验证 padding：取边界点，数 0 的个数

```python
p = extract_patch(s, 2, 2)
print((p == 0).sum())        # 448（上/左各 2 行(列)在图外，2×9×14 + 2×5×14 = 448 个补 0）
p = extract_patch(s, 0, 0)
print((p == 0).sum())        # 784（4×9×14 + 4×5×14 = 784，越靠边补 0 越多）
```

3. 验证中心点与源数据一致：

```python
p = extract_patch(s, 100, 100)
print(np.allclose(p[:, 4, 4], s[:, 100, 100]))   # True，中心像元原样保留
```

4. 思考题：如果 `PATCH_SIZE` 改成偶数 10，`half = 10 // 2 = 5`，循环会变成 `-5..+5` 共 11 个位置，和 10 对不上。**这就是为什么块大小必须取奇数**（约定 r5 取 9×9）。
