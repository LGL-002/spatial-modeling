# 01 · 遥感采样工程（从一张栅格到 480 个样本点）

> 本篇对应 N2 样本工程的"采样骨架"，不讲模型，只讲样本点是怎么从 14 维特征堆栈里
> 一步步产生的。读完你应该能对着 [sampling.py](file:///e:/develop/engineering_pratice/program/spatial-modeling/src/sample/sampling.py) 说出每一步在防什么错。
> 前置：01 篇的函数/异常套路、02 篇的 NumPy 形状读法。

---

## 1. 先看全景：样本在整个项目里处于什么位置

**对应代码**：[sampling.py#L1-L15](file:///e:/develop/engineering_pratice/program/spatial-modeling/src/sample/sampling.py#L1-L15)（文件头注释里的全流程）

N1 交付的是一张 14 维特征堆栈（GeoTIFF 栅格），N3/N4 的五个模型需要的是"带类别标签的点"。
N2 做的就是把栅格变成点、再给点打上可信标签：

```
特征堆栈 tif ──► 有效掩膜 ──► 随机候选点(无标签) ──► 预标签+人工目视 ──► 配额筛选 ──► 7:3 划分 ──► samples_*.shp/csv
   (14,H,W)       (H,W)bool        约 3000 点           review 表            每类 120      train/valid     480 点定稿
```

两个锁定口径先记住，后面每个函数都在维护它们：

| 口径     | 值                                            | 出处                |
| -------- | --------------------------------------------- | ------------------- |
| 坐标系   | EPSG:32648（WGS84/UTM 48N）                   | AGENTS §二         |
| nodata   | -9999，14 个波段**共掩膜**              | N1 ReadMe           |
| 最小间距 | ≥2 像元（1992 期 60 m，2021 期 30 m）        | 约定 §6            |
| 随机种子 | 42，全链路可复现                              | `RANDOM_STATE`    |
| 定稿配额 | 每类 120（train 84 / valid 36），每期独立划分 | `QUOTA_PER_CLASS` |

---

## 2. 共掩膜：任一波段无效，整像元排除

**对应代码**：[sampling.py#L55-L72](file:///e:/develop/engineering_pratice/program/spatial-modeling/src/sample/sampling.py#L55-L72)

特征堆栈 shape 是 `(14, H, W)`：14 个波段叠在一起，每个 `(H, W)` 是一层。
云、区界外、拼接缺口会让某些像元在部分或全部波段上等于 -9999。采样不能落在这种像元上，
否则模型吃到的是假值。

```python
def stack_valid_mask(stack, nodata=-9999.0):
    if stack.ndim != 3:
        raise ValueError(f"stack must be 3D (C,H,W), got shape {stack.shape}")
    return ~((stack == nodata).any(axis=0) | np.isnan(stack).any(axis=0))
```

拆开读这一行：

| 片段                          | 形状变化          | 含义                                          |
| ----------------------------- | ----------------- | --------------------------------------------- |
| `stack == nodata`           | `(14,H,W)` bool | 每个波段每个像元是否等于 -9999                |
| `.any(axis=0)`              | `(H,W)` bool    | 沿波段维压掉：**任一波段**命中即为 True |
| `np.isnan(...).any(axis=0)` | `(H,W)` bool    | NaN 同样视为无效（防御性，tif 里一般没有）    |
| 最外层 `~`                  | `(H,W)` bool    | 取反：True = 14 个波段全部有效                |

> 记忆点：`any(axis=0)` 是"沿第 0 轴压扁"。输入三维、输出二维，被压掉的正好是波段维。
> 测试里专门有一条：单波段命中 nodata 的像元必须出现在掩膜外，见 [test_sampling.py#L67-L75](file:///e:/develop/engineering_pratice/program/spatial-modeling/tests/test_sampling.py#L67-L75)。

`load_feature_mask` 还会把掩膜与区界 shp 求交（[sampling.py#L99-L107](file:///e:/develop/engineering_pratice/program/spatial-modeling/src/sample/sampling.py#L99-L107)）：
`geometry_mask(..., invert=True)` 得到"面内为 True"的布尔数组，与有效掩膜做 `&`，
保证候选点既有效、又在龙泉驿区界内。CRS 不一致时先 `to_crs` 对齐，这是几何运算前的固定动作。

---

## 3. 随机抽样与可复现：`RandomState(42)` 到底保证了什么

**对应代码**：[sampling.py#L147-L155](file:///e:/develop/engineering_pratice/program/spatial-modeling/src/sample/sampling.py#L147-L155)

```python
rng = np.random.RandomState(seed)          # 固定种子的随机数生成器
n_pick = min(n_candidates, n_valid)
idx = rng.choice(n_valid, size=n_pick, replace=False)
```

三个要点：

1. **不用 `np.random.xxx` 全局函数**，而是自建 `RandomState` 对象。全局随机流可能被别的库改动，
   自建对象的随机序列只受 seed 控制，这是工程代码的标准写法。
2. `replace=False` 是**无放回抽样**：同一个像元不可能被抽中两次。
3. 同种子 + 同输入 = 同输出。测试 [test_candidates_reproducible_same_seed](file:///e:/develop/engineering_pratice/program/spatial-modeling/tests/test_sampling.py#L132-L135)
   连跑两次，直接断言两次的行列号逐点相等。答辩时这就是"可复现"的硬证据。

`np.nonzero(mask)` 返回所有有效像元的 `(rows, cols)`，抽中的 `idx` 再去这两个数组里取行列号——
注意抽的是**有效像元序列中的位置**，不是整张图的位置。

---

## 4. 行列号怎么变成地图坐标：仿射变换

**对应代码**：[sampling.py#L157-L159](file:///e:/develop/engineering_pratice/program/spatial-modeling/src/sample/sampling.py#L157-L159)

栅格只认识"第几行第几列"，但 shp 和 GEE 只认识投影坐标（米）。两者之间靠 rasterio 的
`Affine` 仿射变换换算，6 个系数 `(a, b, c, d, e, f)`：

```python
xs = transform.c + (cols + 0.5) * transform.a + (rows + 0.5) * transform.b
ys = transform.f + (cols + 0.5) * transform.d + (rows + 0.5) * transform.e
```

在 UTM、无旋转的常规 GeoTIFF 里 `b=d=0`，公式退化成本项目的实际形式：

```
x = c + (col + 0.5) * a        # a = 像元宽(米)，30m 期就是 30
y = f + (row + 0.5) * e        # e = 像元高，通常为负（行向下增加、北坐标减小）
```

`+0.5` 是关键：行列号定位的是像元**左上角**，采样点要落在像元**中心**，所以行列各加半个像元。
测试 [test_candidates_pixel_center_coordinates](file:///e:/develop/engineering_pratice/program/spatial-modeling/tests/test_sampling.py#L122-L129)
用已知 Affine 手算坐标做断言，这条公式你应当能白板写出来。

> 踩过的坑：栅格行号向下增长而 UTM 北坐标向上增长，所以 `e` 是负数。写反符号会让所有点南北颠倒，
> 但因为 CRS 声明不变，报错不一定明显——这也是为什么要有坐标手算测试。

---

## 5. 最小间距过滤：贪心算法与空间自相关

**对应代码**：[sampling.py#L165-L182](file:///e:/develop/engineering_pratice/program/spatial-modeling/src/sample/sampling.py#L165-L182)

抽出来的点可能挤在一起。相邻像元的光谱值几乎相同（**空间自相关**），如果两个近邻点一个进
train、一个进 valid，模型等于"考前看过答案"，验证精度会虚高。所以约定要求点间距 ≥2 像元。

实现是按随机顺序的**贪心保留**：

```python
for r, c, x, y in zip(rows, cols, xs, ys):
    p = np.array([x, y])
    if k > 0:
        d = np.sqrt(((kept_xy[:k] - p) ** 2).sum(axis=1)).min()  # 到已保留点的最小欧氏距离
        if d < min_distance:
            continue                                              # 太近，丢弃
    kept_xy[k] = p; k += 1                                        # 接受
```

- 每个新点只和**已保留**的点比距离，全部达标才收下；
- `existing_xy` 参数让补采样时还能避让上一批旧点（[sampling.py#L172-L175](file:///e:/develop/engineering_pratice/program/spatial-modeling/src/sample/sampling.py#L172-L175)）；
- 过滤后数量可能少于请求值，这是正常现象，不是错误——边界测试
  [test_candidates_fewer_than_requested_after_filter](file:///e:/develop/engineering_pratice/program/spatial-modeling/tests/test_sampling.py#L158-L163) 专门锁定这个行为。

间距本身按各期分辨率换算，写在 [sampling.py#L29-L31](file:///e:/develop/engineering_pratice/program/spatial-modeling/src/sample/sampling.py#L29-L31)：
`MIN_DISTANCE = 2 × 分辨率`，所以 1992 期 60 m、2021 期 30 m，同一个函数两期通用。

---

## 6. GeoDataFrame：点数据的标准容器与双格式导出

**对应代码**：[sampling.py#L184-L193](file:///e:/develop/engineering_pratice/program/spatial-modeling/src/sample/sampling.py#L184-L193)、[sampling.py#L299-L320](file:///e:/develop/engineering_pratice/program/spatial-modeling/src/sample/sampling.py#L299-L320)

```python
gpd.GeoDataFrame(
    {"pixel_row": ..., "pixel_col": ..., "x_32648": ..., "y_32648": ...},
    geometry=gpd.points_from_xy(x, y),   # 几何列
    crs="EPSG:32648",                    # 坐标系声明，缺了它几何值只是普通数字
)
```

GeoPandas = pandas 加一列 `geometry`。本项目的两条导出纪律：

1. **shp + csv 双格式**：shp 是交接主件（带几何、带 .prj 坐标系），csv 给脚本消费（无几何、纯表格）。
   两者内容同源，见 `export_samples`。
2. **shapefile 字段名 ≤10 字符**：这是 shp 格式的硬限制，所以定稿字段叫 `point_id`、`class_code`
   而不是更长的名字；测试里对 `SAMPLE_FIELDS` 有长度断言（[test_sampling.py#L271](file:///e:/develop/engineering_pratice/program/spatial-modeling/tests/test_sampling.py#L271)）。

读回校验在 [test_export_roundtrip_shp_and_csv](file:///e:/develop/engineering_pratice/program/spatial-modeling/tests/test_sampling.py#L298-L315)：
shp 读回后 CRS 必须还是 32648、行数一致；csv 里必须没有 geometry 列。

---

## 7. 少数类不够怎么办：水域定向补点

**对应代码**：[n2_supplement_water.py#L44-L78](file:///e:/develop/engineering_pratice/program/spatial-modeling/scripts/n2_supplement_water.py#L44-L78)

水域只占龙泉驿面积约 1%，3000 个随机点里只命中 33/40 个水域，离每类上百的配额差很远。
把随机池加到几万点来凑水域，会浪费大量判读量。解决办法是**换采样空间**：

```
水域掩膜 = 14 波段共掩膜 ∩ 区界 ∩ (MNDWI > 0)
```

先在特征堆栈里用 MNDWI 指数把"像水域的像元"筛出来，再在这个缩小的掩膜内调用同一个
`generate_candidates`，并把旧点坐标作为 `existing_xy` 传入做间距避让。函数一个字都没改，
只是输入掩膜换了——这就是把核心逻辑与业务策略分层的好处。

波段定位优先读 tif 自带的 `descriptions`（波段名写在文件里），找不到 MNDWI 才回退 NDWI、
再回退第 10 波段，三级兜底见 [n2_supplement_water.py#L58-L69](file:///e:/develop/engineering_pratice/program/spatial-modeling/scripts/n2_supplement_water.py#L58-L69)。

---

## 8. 异常输入的三种防御写法

采样模块把"失败要响"做成了统一风格，答辩时可以逐条举例：

| 防御对象 | 写法                                            | 位置                                                                                                                     |
| -------- | ----------------------------------------------- | ------------------------------------------------------------------------------------------------------------------------ |
| 维度错误 | 入参先查 `ndim`，不对立刻 `ValueError`      | `stack_valid_mask`、`generate_candidates`                                                                            |
| 空输入   | 掩膜全 False / 点数为 0，显式报错而非返回空结果 | [sampling.py#L149-L150](file:///e:/develop/engineering_pratice/program/spatial-modeling/src/sample/sampling.py#L149-L150) |
| 非法参数 | 间距、数量 ≤0 直接拒；类别值不在 1—4 直接拒   | `generate_candidates`、`stratified_quota_select`                                                                     |

原则：**让错误在离原因最近的地方爆出来**。与其让一个非法掩膜在几百行后产生形状错误，
不如入口处一行断言拦住。

---

## 动手练习

1. 跑采样模块冒烟块（纯断言、无输出，退出码 0 即通过）：

```powershell
E:\MiniForge\envs\spatial-modeling\python.exe -m src.sample.sampling
```

2. 跑采样模块全部用例，重点观察三条边界用例的名字：

```powershell
E:\MiniForge\envs\spatial-modeling\python.exe -m pytest tests/test_sampling.py -v
```

3. 手算坐标（不运行代码）：`Affine(30, 0, 500000, 0, -30, 4100000)` 下，第 5 行第 8 列像元中心的
   `(x, y)` 是多少？写完再用 [test_candidates_pixel_center_coordinates](file:///e:/develop/engineering_pratice/program/spatial-modeling/tests/test_sampling.py#L122-L129) 的公式核对。
4. 回答：如果把 `replace=False` 改成 `True`，`point_id` 唯一性断言可能在哪个环节失败？
   再想一想：为什么补采样必须传 `existing_xy`，不传会违反哪条约定？
