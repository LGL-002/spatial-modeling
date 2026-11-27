# 08 · JM 距离（量化"类与类到底好不好分"）

> 本篇对应 N2-S4 的可分离性检验。样本标完之后、训练模型之前，先回答一个问题：
> 四个类别在 14 维特征空间里是"分得开"还是"糊在一起"？JM 距离就是回答这个问题的量化指标。
> 前置：02 篇的数组形状、07 篇的点位特征提取。数学公式会逐个拆成代码，不需要概率统计基础。

---

## 1. 为什么不能只看样本数量

每类凑够 120 个点只解决了"数量均衡"，没解决"质量可分"。极端情况下，两类样本的特征分布
几乎完全重叠，再多的点也训不出能区分它们的模型。

所以需要一个**类对之间的距离指标**，在训练前给出证据：

- 距离大 → 两类在特征空间中分得开，模型有希望；
- 距离小 → 两类重叠严重，要在答辩和报告里提前解释原因（比如 1992 期 30 m 分辨率下植被与耕地）。

本项目选的是 Jeffries–Matusita（JM）距离，它在遥感分类文献里是类间可分性的常规指标，
实现只有一个文件：[jm.py](file:///e:/develop/engineering_pratice/program/spatial-modeling/src/sample/jm.py)。

---

## 2. 直觉：把每类想象成一朵"高维云"

**对应代码**：[jm.py#L30-L49](file:///e:/develop/engineering_pratice/program/spatial-modeling/src/sample/jm.py#L30-L49)

每个样本点是 14 维空间中的一个点，同一类的一群点聚成一朵云。云有两个统计特征：

| 统计量 | 形状 | 含义 | 代码 |
|---|---|---|---|
| 均值 μ | `(14,)` 向量 | 云的中心 | `X.mean(axis=0)` |
| 协方差 Σ | `(14,14)` 矩阵 | 云的形状与朝向：各维的离散程度 + 维间相关性 | `np.cov(X, rowvar=False)` |

两朵云好不好分，取决于两件事：**中心相距多远**、**云本身胖不胖、朝向是否一致**。
JM 的前身 Bhattacharyya 距离（简称 B）正是把这两件事各写成一项。

> 记忆点：均值管"中心差多远"，协方差管"云形差多少"。只比均值（比如欧氏距离）会忽略云的胖瘦，
> 这是 JM 比直接算均值距离严谨的地方。

---

## 3. Bhattacharyya 距离：公式两项逐行拆

**对应代码**：[jm.py#L59-L83](file:///e:/develop/engineering_pratice/program/spatial-modeling/src/sample/jm.py#L59-L83)

公式（两类各自服从多元正态分布的假设下）：

```
B = 1/8 · (μ1−μ2)ᵀ Σ_pool⁻¹ (μ1−μ2)  +  1/2 · ln( |Σ_pool| / √(|Σ1||Σ2|) )
其中 Σ_pool = (Σ1 + Σ2) / 2
```

### 第一项：中心距离（马氏距离的 1/8）

```python
diff = (mu1 - mu2).reshape(-1, 1)                 # 列向量 (14,1)
quad = diff.T @ np.linalg.inv(sp) @ diff          # 结果是 (1,1)
term1 = 0.125 * float(quad.item())
```

- `@` 是矩阵乘法；`diff.T @ inv(sp) @ diff` 是二次型，输出一个标量；
- 除以 `Σ_pool` 的逆而不是直接平方，相当于**按云的胖瘦归一化**：同样的中心差，
  落在很胖的云里就不算远。这就是马氏距离的思想。

### 第二项：协方差形状差异

```python
_, logdet_sp  = np.linalg.slogdet(sp)
_, logdet_s1  = np.linalg.slogdet(s1)
_, logdet_s2  = np.linalg.slogdet(s2)
term2 = 0.5 * float(logdet_sp - 0.5 * (logdet_s1 + logdet_s2))
```

- `|Σ|` 是矩阵行列式，衡量"云的体积"；14 维下行列式数值会极小，直接 `np.linalg.det`
  容易下溢成 0，所以用 `slogdet` 直接取**对数行列式**，把除法变减法、开根变乘 0.5；
- 两朵云形状完全相同时这一项为 0；形状/朝向差越大，项越大。

两项相加 `B = term1 + term2`，B 本身无上界，可以一直增大。

---

## 4. 两个数值稳定处理：ridge 与 slogdet

**对应代码**：[jm.py#L62-L67](file:///e:/develop/engineering_pratice/program/spatial-modeling/src/sample/jm.py#L62-L67)

```python
s1 = np.atleast_2d(np.cov(X1, rowvar=False))
ridge = reg * np.eye(d)        # reg 默认 1e-6
s1 = s1 + ridge
```

为什么要给协方差对角线加 1e-6？

- 协方差矩阵要求可逆才能算 `inv`。当样本少、或某些特征在类内几乎不变（比如某波段值域很窄）时，
  矩阵会**奇异**（行列式≈0，没有逆）；
- 对角线加一个微小正数相当于给每个维度补一点方差，保证可逆，又不实质改变分布形状。

这是工程上的标准做法，叫 ridge / Tikhonov 正则。面试或答辩被问"协方差奇异怎么办"，
答"对角加边 + slogdet 防下溢"就是满分。另外整个计算包在 `try/except LinAlgError` 里，
真的数值崩了回退 0 而不是让整个流程挂掉（[jm.py#L70-L82](file:///e:/develop/engineering_pratice/program/spatial-modeling/src/sample/jm.py#L70-L82)）。

---

## 5. 从 B 到 JM：为什么还要再做一次变换

**对应代码**：[jm.py#L86-L94](file:///e:/develop/engineering_pratice/program/spatial-modeling/src/sample/jm.py#L86-L94)

```python
def jm_distance(X1, X2, reg=1e-6):
    B = bhattacharyya_distance(X1, X2, reg=reg)
    return float(np.sqrt(2.0 * (1.0 - np.exp(-B))))
```

B 没有上界，而分类问题更关心"可分性的边际收益"：当两类已经离得很远，再远一点对分类器
没有额外意义。变换 `JM = √(2(1−e^(−B)))` 把指标压到固定值域：

| B 的情形 | e^(−B) | JM |
|---|---|---|
| B=0（分布完全相同） | 1 | **0** |
| B 很小 | 接近 1 | 接近 0，增长近似线性 |
| B→∞（完全可分） | →0 | **√2 ≈ 1.4142（饱和上限）** |

> 记忆点：JM 是"封顶的 Bhattacharyya"。值域恒为 `[0, √2]`，所以跨项目、跨期次都能横向比较。
> 冒烟块用两组合成数据验证两端：均值差 5σ 的两类 JM>1.4，同分布两类 JM<0.5，
> 见 [jm.py#L184-L197](file:///e:/develop/engineering_pratice/program/spatial-modeling/src/sample/jm.py#L184-L197)。

---

## 6. 多类矩阵：4 类为什么是 6 个类对

**对应代码**：[jm.py#L100-L140](file:///e:/develop/engineering_pratice/program/spatial-modeling/src/sample/jm.py#L100-L140)

四个类别两两组合数是 C(4,2) = 4×3/2 = **6**。`jm_matrix` 先按标签把样本分组，
再双重循环只算 `i < j` 的类对，结果存进字典 `{(1,2): 值, (1,3): 值, ...}`，
同时返回每类样本数 `counts`。

防御逻辑：任一类样本少于 2 个直接 `ValueError`——一个点连协方差都无法估计。
驱动脚本 [n2_jm_test.py](file:///e:/develop/engineering_pratice/program/spatial-modeling/scripts/n2_jm_test.py)
把字典落成两份 CSV：

- `jm_pairs_*.csv`：6 行类对明细，含 `jm` 原值与 `jm_over_sqrt2`（除以 √2 的归一化值，方便比较）；
- `jm_matrix_*.csv`：4×4 对称矩阵，对角线 0，贴报告直接用。

**本项目的关键口径：只报告、不判定**（[jm.py#L9-L11](file:///e:/develop/engineering_pratice/program/spatial-modeling/src/sample/jm.py#L9-L11)）。
项目没有定义 JM 通过阈值，所以不套用文献里"≥1.9 为优"这类经验线（那是变换前 TD 距离的口径，
混用会出错）。实测 1992 期植被-耕地 JM=0.918、2021 期升到 1.409，陈述事实与物理原因
（30 m 混合像元、物候相近），不擅自下"合格/不合格"结论。

---

## 7. 特征从哪来：`rasterio.sample` 按点取值

**对应代码**：[jm.py#L146-L178](file:///e:/develop/engineering_pratice/program/spatial-modeling/src/sample/jm.py#L146-L178)

JM 的输入 `(N, 14)` 特征矩阵不是现成文件，而是拿定稿点的投影坐标回特征堆栈上"采"出来的：

```python
with rasterio.open(tif_path) as src:
    values = list(src.sample(xy))      # xy 是 [(x, y), ...]，坐标系须与栅格一致
```

`sample` 内部做的就是 07 篇仿射变换的逆运算：坐标 → 行列号 → 取像元值。两个细节：

1. 单点时返回一维，代码里 `reshape(1, -1)` 统一成二维；
2. 取完立刻校验波段数等于 `len(BAND_ORDER)`（14），不符直接报错，防止特征堆栈版本错配。
   这个异常有专门测试 [test_extract_features_band_count_mismatch](file:///e:/develop/engineering_pratice/program/spatial-modeling/tests/test_jm.py#L71-L83)，
   用临时 3 波段 tif 构造出错场景，不依赖真实数据。

驱动脚本还会把含 -9999/NaN 的点剔掉再算（[n2_jm_test.py#L95-L99](file:///e:/develop/engineering_pratice/program/spatial-modeling/scripts/n2_jm_test.py#L95-L99)），
属于第二道防御——理论上 07 篇的掩膜已经排除了它们。

---

## 8. 测试怎么证明公式实现对了

**对应代码**：[test_jm.py](file:///e:/develop/engineering_pratice/program/spatial-modeling/tests/test_jm.py)

数学函数没法用一个"标准答案"测，这里用**性质测试**代替数值核对：

| 性质 | 构造方式 | 断言 |
|---|---|---|
| 可分两类接近上限 | 两簇正态均值差 5σ、同方差 | JM > 1.4 |
| 同分布两类接近 0 | 同参数两次抽样 | JM < 0.5 |
| 值域封闭 | 8 组随机参数 | 0 ≤ JM ≤ √2+1e-9 |
| 非负性 | 任意两类 | B ≥ 0 |
| 类对数量 | 4 类各 60 点 | 恰好 6 对、counts 正确 |
| 异常输入 | 单样本、维数不一致、行数不齐 | 抛 `ValueError` 且消息可匹配 |

这种"用统计性质而非固定数值做断言"的思路，本身就是答辩可讲的测试设计点。

---

## 动手练习

1. 跑 JM 冒烟块与完整用例：

```powershell
E:\MiniForge\envs\spatial-modeling\python.exe -m src.sample.jm
E:\MiniForge\envs\spatial-modeling\python.exe -m pytest tests/test_jm.py -v
```

2. 在 Python 交互里亲手感受饱和现象（观察 JM 随均值差怎么变化、在哪里逼近 1.414）：

```python
import numpy as np
from src.sample.jm import jm_distance
rng = np.random.RandomState(42)
X1 = rng.normal(0, 1, (200, 6))
for shift in (0.5, 1, 3, 5, 10):
    X2 = rng.normal(shift, 1, (200, 6))
    print(shift, round(jm_distance(X1, X2), 4))
```

3. 回答：为什么 `term2` 用 `slogdet` 而不是先 `det` 再 `np.log`？把 ridge 临时设成 0，
   对一组高相关特征（比如两列几乎相同）重算，观察可能出现什么问题。
4. 用自己的话讲清：1992 期植被-耕地 JM=0.918 时，为什么报告里只陈述数值和原因、
   不写"不达标"？这对应 AGENTS 里的哪条纪律？
