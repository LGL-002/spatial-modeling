# 09 · 标注工作流与 AI 辅助的边界（人机各干什么、错了怎么回滚）

> 本篇对应 N2-S2/S3/S5 的完整标注链路：机器预标签 → 人工目视 → AI 辅助补标 → 配平裁剪 → 定稿。
> 老师允许用 AI，但要求"懂 AI"。这篇讲的就是怎么证明你懂：AI 碰了哪些数据、依据是什么、
> 留了什么痕、出错如何整批撤回。前置：07 篇采样骨架、08 篇 JM 检验。

---

## 1. 一张表贯穿全程：review 判读工作表

**对应代码**：[n2_gee_prelabel.py#L183-L193](file:///e:/develop/engineering_pratice/program/spatial-modeling/scripts/n2_gee_prelabel.py#L183-L193)

所有标注动作都围绕同一张 CSV 表 `review_{period}_v1_B.csv`，列结构固定：

| 列 | 谁写的 | 含义 |
|---|---|---|
| `cand_id / pixel_row / pixel_col / x_32648 / y_32648` | S1 脚本 | 候选点身份与位置，全程不动 |
| `wc_value` | GEE 脚本 | WorldCover 产品原始类别值（10/20/…/90） |
| `water_prior` | GEE 脚本 | 本地 MNDWI>0 的水域先验，0/1 |
| `prelabel` | GEE 脚本 | 映射后的预标签 1—4，0 表示必须人工 |
| `final_label` | **人工 + AI 辅助** | 唯一定稿标签列，空值=未标注 |
| `note` | 人工 + AI 辅助 | 改判原因与 AI 留痕，是追溯的关键 |

> 记忆点：`prelabel` 是"参考意见"，`final_label` 是"法律事实"。任何模型结果不经过这张表的
> final_label 列，就不允许进入样本集。

脚本读表时用 `pd.to_numeric(..., errors="coerce")` 解析标签（[n2_finalize.py#L66-L71](file:///e:/develop/engineering_pratice/program/spatial-modeling/scripts/n2_finalize.py#L66-L71)）：
空串和非法值变 NaN 再过滤，而不是 `astype(str)` 硬匹配——后者会把整数 1 变成字符串 `"1.0"`
造成误过滤，这是本项目真实踩过的坑。

---

## 2. WorldCover 预标签：产品映射与时相问题

**对应代码**：[n2_gee_prelabel.py#L40-L54](file:///e:/develop/engineering_pratice/program/spatial-modeling/scripts/n2_gee_prelabel.py#L40-L54)

ESA WorldCover v200 是 2021 年的全球 10 m 土地覆盖产品。GEE 侧用 `sampleRegions`
在每个候选点上取产品值，再查映射表转成项目的 1—4 编码：

```python
WC_TO_CLASS = {
    10: 2, 20: 2, 30: 2,   # 林木/灌木/草地 → 植被
    40: 3,                 # 耕地 → cropland
    50: 1,                 # 建成区 → urban
    80: 4, 90: 4,          # 水体/湿地 → water
}
WC_EXCLUDE = {70, 95, 100}  # 研究区不出现的类，出现即 prelabel=0 强制人工
```

两个必须讲清的设计决策：

1. **两期口径不同**（[n2_gee_prelabel.py#L186](file:///e:/develop/engineering_pratice/program/spatial-modeling/scripts/n2_gee_prelabel.py#L186)）：
   2021 期产品与影像同年，预标签可预填进 final_label 供逐点确认；1992 期产品时相错了 29 年，
   `final_label` **一律留空**，WorldCover 只作空间分布引导，标签全部以 1992 影像目视为准。
2. **1992 期加水域先验**：WorldCover 只认出 124 个水域点，而本地 MNDWI>0 的候选有 273 个。
   `local_water_prior` 直接在特征堆栈上算 MNDWI，把 1992 期的水域预标签覆盖修正
   （[n2_gee_prelabel.py#L168-L173](file:///e:/develop/engineering_pratice/program/spatial-modeling/scripts/n2_gee_prelabel.py#L168-L173)）。

GEE 数据集 ID、波段名、映射表都标了"需人工核对"，并提供 `--inspect` 只打印不写文件的核对模式，
对应 AGENTS §六.6。还有一个实测坑：v200 在 GEE 里是 ImageCollection 不是 Image，
必须 `.first()`，直接 `ee.Image(...)` 会报错（[n2_gee_prelabel.py#L62-L71](file:///e:/develop/engineering_pratice/program/spatial-modeling/scripts/n2_gee_prelabel.py#L62-L71)）。

---

## 3. 人工目视：GEE 底图是怎么做出来的

**对应代码**：[n2_visual_check.js](file:///e:/develop/engineering_pratice/program/spatial-modeling/scripts/n2_visual_check.js)

判读在 GEE Code Editor 里完成，JS 脚本负责把底图调到"看得清"。四个技术点：

1. **年度中值合成**（L76-L79）：把全年影像逐像元取中位数，薄云和单景异常被自动压掉；
2. **QA_PIXEL 位运算云掩膜**（L49-L56）：`qa.bitwiseAnd(1 << k)` 逐位检查云/云影/卷云标志位，
   命中即掩掉；
3. **L2 定标**：`.multiply(0.0000275).add(-0.2)` 把整型 DN 还原成 0—1 的表面反射率；
4. **三套合成切换判读**：真彩看城镇/水体，假彩（NIR,R,G）区分林地与耕地，短波红外（SWIR1,NIR,R）
   区分建成区与裸土。

判读纪律写在脚本头注释里：放大到 16—18 级、拿不准留空写"存疑"、不猜。人工判读量经过减量设计——
每类判满 156 个有效候选即可停，不必判完全部 3000 点。

---

## 4. AI 辅助的四条边界（答辩核心）

三个辅助脚本（[n2_auto_water.py](file:///e:/develop/engineering_pratice/program/spatial-modeling/scripts/n2_auto_water.py)、
[n2_auto_urban.py](file:///e:/develop/engineering_pratice/program/spatial-modeling/scripts/n2_auto_urban.py)、
[n2_rebalance.py](file:///e:/develop/engineering_pratice/program/spatial-modeling/scripts/n2_rebalance.py)）
共用同一套约束，这是"懂 AI"最直接的证据：

1. **人工锚点是唯一真值来源**。所有判据的参数（阈值、分位箱、均值方差）都从 `final_label`
   已填的人工点估计，AI 不自己发明标准；没有锚点直接报错停机（如 [n2_auto_water.py#L94-L95](file:///e:/develop/engineering_pratice/program/spatial-modeling/scripts/n2_auto_water.py#L94-L95)）。
2. **绝不覆盖已标注点**。选点条件都含 `lab.isna()`，人工点与存疑点一个不动。
3. **每个自动点留痕**。note 写入 `AI_auto_water:MNDWI>0`、`AI_auto_urban:typbox>=4/4`、
   `AI_auto_*:rebalance` 等标签，配平脚本靠 `note.str.contains("AI_auto_")` 就能整批撤销。
4. **先 dry-run 后 apply，写回前自动备份**。互斥参数保证不会误写；每次写回先把原表复制到
   `log/backup/` 带时间戳留存，回滚就是把备份拷回来。

> 反例对照：如果 AI 直接覆盖人工标签、不留 note、不备份，结果就不可信也无法复核。
> 本项目的设计让"AI 参与了多少、参与了哪些点"随时可查、可撤、可统计。

---

## 5. 三种 AI 判据：阈值法、典型箱、标准化距离

### 5.1 阈值法（水系补标）

**对应代码**：[n2_auto_water.py#L97-L117](file:///e:/develop/engineering_pratice/program/spatial-modeling/scripts/n2_auto_water.py#L97-L117)

以人工水系锚点的 MNDWI 分布为依据：实测锚点均值 +0.15、75% 为正；MNDWI>0 的未标注点
全部落在既有水域候选内（零误伤），阈值放宽到 -0.1 即混入植被/耕地，所以定 0.0。
判据只有一行布尔：`unlabeled & (mndwi > threshold)`。**阈值不是拍的，是用锚点分布试出来的。**

### 5.2 典型箱法（城镇补标）

**对应代码**：[n2_auto_urban.py#L67-L92](file:///e:/develop/engineering_pratice/program/spatial-modeling/scripts/n2_auto_urban.py#L67-L92)

为什么不用 NDBI 单指数？1992 期 NDBI 整体偏负，城镇与植被中位数仅差 0.04，单指数分不开。
改用 4 个特征联合：取可信城镇锚点的 p10—p90 构成"典型箱"，未标注点 4 个条件全中（4/4）才补标：

```python
in_box = {
    "green": F["green"] >= lo["green"],   # 反射率类取下界
    "swir1": F["swir1"] >= lo["swir1"],
    "ndvi":  F["ndvi"]  <= hi["ndvi"],    # 指数类取上界：城镇植被指数低
    "ndbi":  F["ndbi"]  >= lo["ndbi"],
}
```

注意条件方向是反的，讲反了会被追问。脚本还会把已标城镇中 NDVI 超 p90 的可疑点列出来
**提示人工复核但不改动**（[n2_auto_urban.py#L95-L102](file:///e:/develop/engineering_pratice/program/spatial-modeling/scripts/n2_auto_urban.py#L95-L102)）。

### 5.3 标准化距离（配平与裁剪的核心）

**对应代码**：[n2_rebalance.py#L102-L124](file:///e:/develop/engineering_pratice/program/spatial-modeling/scripts/n2_rebalance.py#L102-L124)、[n2_trim.py#L92-L101](file:///e:/develop/engineering_pratice/program/spatial-modeling/scripts/n2_trim.py#L92-L101)

10 个光谱/指数特征（6 反射率 + 4 指数，**排除 GLCM 纹理**——纹理在类内噪声大）量纲不同，
先标准化再算欧氏距离：

```python
z = (Fmat[pool] - mu) / sd                    # 逐特征标准化
dist = np.sqrt(np.mean(z ** 2, axis=1))      # 标准化欧氏距离（RMS）
order = np.argsort(dist)                      # 距离升序：越像该类排越前
```

- **配平（1992 期，数量不足）**：撤销全部自动点 → 以人工锚点建 μ/σ → 未标注且 prelabel 匹配的
  候选按距离升序补到每类 160；
- **裁剪（2021 期，数量超量）**：在该类已标点内，以类中位数为中心算距离，保留最"中心"的 160 个，
  其余清空并记 `AI_trimmed_from`，下采样不丢追溯信息。

### 5.4 为什么波段都从 descriptions 动态定位

三个脚本都写了 `desc = [d.upper() for d in ds.descriptions]; idx = desc.index("NDBI")`，
而不是写死第几个波段。背景是一次真实隐患排查：tif 实测波段序中索引 8=NDBI、9=MNDWI，
与 [constants.py#L23-L30](file:///e:/develop/engineering_pratice/program/spatial-modeling/src/dl/constants.py#L23-L30)
`BAND_ORDER` 里的顺序相反（用重算值与文件波段做相关分析，r=1.0/MAE=0 证实）。
在 A 确认修改前，新脚本全部改为按波段名定位以绕开争议，并发了书面核对说明走交接流程——
**发现协作方文件有疑点时，不擅自改，留证据、发确认、自己先规避**，这本身就是工程素养考点。

---

## 6. 定稿：配额、分层划分与三道校验

**对应代码**：[n2_finalize.py#L94-L132](file:///e:/develop/engineering_pratice/program/spatial-modeling/scripts/n2_finalize.py#L94-L132)

配平到每类 160 只是"候选余量"，定稿还要过三道关：

1. **配额随机抽 120/类**：`stratified_quota_select` 固定种子分层无放回抽取，候选冗余 1.33 倍
   保证有选择余地；
2. **每期独立 7:3 分层划分**：`train_test_split(stratify=class_code, random_state=42)`，
   每类 train 84 / valid 36。函数检测到多期混在一起会直接报错（[sampling.py#L249-L250](file:///e:/develop/engineering_pratice/program/spatial-modeling/src/sample/sampling.py#L249-L250)），
   防止跨期信息泄漏；
3. **F-6 无效像元复核**：对全部定稿点回 tif 采样，断言 480 点中含 -9999/NaN 的数量为 0
   （[n2_finalize.py#L83-L91](file:///e:/develop/engineering_pratice/program/spatial-modeling/scripts/n2_finalize.py#L83-L91)）。

最后组装定稿字段（point_id/class_code/class_name/period/split/行列号/坐标），
导出 shp + csv 双格式，命名 `samples_{period}_v1_B`。端到端行为由
[test_n2_finalize.py](file:///e:/develop/engineering_pratice/program/spatial-modeling/tests/test_n2_finalize.py) 用临时 CSV +
合成 14 波段 tif 验证：480 点、每类 84/36、非法标签被过滤、配额不足抛 SystemExit——
全程不碰真实数据、不依赖网络。

---

## 7. 全流程命令串（答辩可以现场跑的顺序）

```powershell
# 0. 环境与代理（GEE 步骤需要，本地脚本不需要）
$env:HTTPS_PROXY = "http://127.0.0.1:7897"

# 1. 候选点（本地）
E:\MiniForge\envs\spatial-modeling\python.exe scripts/n2_generate_candidates.py
# 2. 水域定向补点（本地）
E:\MiniForge\envs\spatial-modeling\python.exe scripts/n2_supplement_water.py
# 3. WorldCover 预标签（GEE，先 --inspect 人工核对）
E:\MiniForge\envs\spatial-modeling\python.exe scripts/n2_gee_prelabel.py --inspect
E:\MiniForge\envs\spatial-modeling\python.exe scripts/n2_gee_prelabel.py --period 1992
# 4. 人工目视：GEE Code Editor 粘贴 n2_visual_check.js，回填 review 表
# 5. AI 辅助（每个都先 dry-run）
E:\MiniForge\envs\spatial-modeling\python.exe scripts/n2_auto_water.py --period 1992 --dry-run
E:\MiniForge\envs\spatial-modeling\python.exe scripts/n2_rebalance.py --period 1992 --dry-run
# 6. JM 检验 + 定稿导出
E:\MiniForge\envs\spatial-modeling\python.exe scripts/n2_jm_test.py --period both
E:\MiniForge\envs\spatial-modeling\python.exe scripts/n2_finalize.py --period both
# 7. 测试与冒烟
E:\MiniForge\envs\spatial-modeling\python.exe -m pytest tests/test_sampling.py tests/test_jm.py tests/test_n2_finalize.py -v
```

---

## 动手练习

1. 打开 `data/sample/review_1992_v1_B.csv`（若本地数据已交付），用筛选统计 note 列中
   `AI_auto_` 开头的行数，再对照人工锚点数，口述"自动点占比多少、为什么这个比例可接受"。
2. 阅读 [n2_rebalance.py#L84-L91](file:///e:/develop/engineering_pratice/program/spatial-modeling/scripts/n2_rebalance.py#L84-L91)，
   回答：为什么配平第一步要先撤销所有自动点，而不是在其基础上继续补？（提示：误差累积与标准统一。）
3. 在典型箱法中把 `--min-hits` 从 4 改成 3 先 `--dry-run`，观察补标数量变化，解释为什么
   项目默认取最严的 4/4。
4. 回答：如果老师问"你怎么保证 AI 没有替你做标注决策"，结合 note 留痕、dry-run、备份、
   人工锚点四个机制给出 1 分钟回答。
5. 把 review 表用 Excel 打开再保存（建议复制一份实验），观察表头可能被怎样改写，
   再看 `resolve_label_col` 的兜底逻辑是怎么救回来的。
