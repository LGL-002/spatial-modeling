# N2-texsample 指导文件（成员B · 采样层空间纹理对照实验）

> 版本：v1　生成日期：2026-12-02　起草：AI 辅助，成员B 唐磊审定
> 适用对象：成员B 唐磊（执行者）
> 上位依据：AGENTS.md v6 §二、§五、§七；《数据与接口约定 v3》§4.2/§5/§6/§7
> 冲突裁定顺序（AGENTS §八）：课程任务说明 > 约定 v3 > AGENTS.md > AI 默认习惯 > 个人判断
> 本文件为**实验方案**，不替代 N2 正式指导文件；N2 v1 成果与 tag 不动。

---

## 1. 任务目标

回应第二次过程答辩中老师的意见：**N2 的样本按像元抽取，采样层没有使用空间纹理**。本实验在采样层引入空间纹理规则，与现有随机抽样做控制变量对照，回答三个问题：

1. 在采样层按纹理分层选点，是否改变 CNN 的分类精度？
2. 纹理分层采样带来的训练/推理成本变化有多大？
3. 在现有样本池与算力条件下，是否值得把纹理分层采样定为 N3/N4 的标准输入？

**唯一变量**：每类 120 个点从同一份判读台账中的抽取规则。其余全部冻结：同一判读台账、同一 14 维特征堆栈、同一 7:3 分层与 seed=42、同一 SimpleCNN 结构与超参、同一评估脚本。

**结论中立**：不预设“不采用纹理更好”。数据支持哪个方向就报哪个方向；若差异不显著，按“成本—收益”论证是否采用，不得编造精度或显著性。

---

## 2. 前置依赖

| 项 | 状态 | 说明 |
|---|---|---|
| N1 两期 14 维特征堆栈（只读） | ✅ 在位 | `data/feature/{period}_featureStack_v1_A.tif`，含 GLCM 四维 |
| 特征堆栈 ReadMe | ✅ 在位 | `data/feature/readme_s3_v1_A.txt` |
| N2 判读台账 | ✅ 在位 | `data/sample/review_{period}_v1_B.csv`，每类 160 个已判读点 |
| N2 v1 定稿样本（只读基线） | ✅ 在位 | `data/sample/samples/{period}/samples_{period}_v1_B.csv`，每类 120 |
| N4 真实训练管线 | ❌ 未实现 | 现有 `src/dl/train.py` 只跑假数据，本实验需先补真实 Dataset/评估/指标采集 |
| GPU 环境 | ✅ 可用 | RTX 4060 Laptop 8 GB，PyTorch CUDA 已装 |
| N3 树模型代码 | ❌ 不在 B 侧 | 本实验不跑 RF/XGBoost；N3 对照需成员A 另行执行 |

**关键约束（必须写进报告）**：判读台账每类仅 160 个点，v1 已用 120 个。v1 与 v2 两套 120 点样本的期望重叠约 90 点（75%）。因此本实验只能检验“采样规则的边际影响”，不能检验“完全独立样本集”的差异。若要扩大效应量，需补判读扩大候选池，属人工工作，不在本轮范围。

---

## 3. 资料清单（执行前逐项核对）

| # | 资料 | 位置 | 用途 |
|---|---|---|---|
| 1 | 两期特征堆栈 14 波段 | `data/feature/*_featureStack_v1_A.tif` | patch 提取、纹理值、归一化统计 |
| 2 | 特征堆栈 ReadMe | `data/feature/readme_s3_v1_A.txt` | 波段序（第 11—14 为 GLCM）、-9999 共掩膜、2021 纹理 30 m 限制 |
| 3 | 判读台账 | `data/sample/review_{period}_v1_B.csv` | 唯一标签来源（`final_label`） |
| 4 | v1 定稿样本 | `data/sample/samples/{period}/samples_{period}_v1_B.csv` | 基线组；重叠率审计 |
| 5 | 现有采样模块 | `src/sample/sampling.py` | 复用 `stack_valid_mask`、`split_train_valid`、导出函数 |
| 6 | 模型与训练骨架 | `src/dl/models/cnn.py`、`src/dl/train.py`、`src/dl/data_patch.py` | 模型结构；训练循环骨架；patch 提取 |
| 7 | 环境清单 | `docs/env_versions_B.txt` | 记录实验环境版本 |

以上 1—7 均需在位。**缺失项按“暂停等待”处理，不得用假数据替代真实结论。**

---

## 4. 步骤拆解

### S0　冻结实验配置（先于一切训练）

新建 `progress/exp/N2-texsample-config.md`，固定并留痕：

| 项 | 冻结值 |
|---|---|
| 模型 | `SimpleCNN`（`src/dl/models/cnn.py`，14 通道输入） |
| 输入 | 14×9×9 patch，中心像元对齐样本点 |
| 归一化 | 逐期、逐波段 Min-Max，统计时排除 -9999；两套样本共用同一份统计文件 |
| 优化器 | Adam，lr=1e-3 |
| 损失 | CrossEntropyLoss |
| batch_size | 16 |
| 最大 epoch | 80 |
| 早停 | patience=10，监控 val_loss，min_delta=1e-4 |
| 随机种子 | 42（Python/NumPy/PyTorch/DataLoader 全部固定） |
| 数据划分 | 每期独立、按 class_code 分层 7:3，seed=42（复用 `split_train_valid`） |
| 设备 | CUDA，`torch.backends.cudnn.deterministic=True` |

归一化统计缓存为 `result/experiment/texture_sampling/norm_stats_{period}.json`，两套样本必须读取同一文件。

### S1　实现纹理分层抽样模块

新建 `src/sample/texture_sampling.py`，纯函数、可测试：

**纹理指标**：取样本点第 13 波段 `GLCM_HOM`（索引 12）的值 `s ∈ [0,1]`，越大越均质。

**分层规则**（每类独立）：
1. 取该类判读池（160 点）的 `s`，计算 33.3% 与 66.7% 分位数 `q1/q2`；
2. 分层：`low = {s ≤ q1}`（异质）、`mid = {q1 < s ≤ q2}`、`high = {s > q2}`（均质）；
3. 配额按各层候选数比例分配，用**最大余数法**保证合计恰为 120；某层候选不足分配额时全取，余额按比例回补其余层；
4. 层内无放回随机抽取，`RandomState(42)`；
5. 输出字段与 v1 **完全一致**：`point_id, class_code, class_name, period, split, pixel_row, pixel_col, x_32648, y_32648`；
6. 纹理分层审计信息（`tex_hom`、`tex_stratum`）另存 `texture_strata_{period}_v2_B.csv`，不写入主交付 shp。

**必须处理的边界**：某类点数 < 120、分层后某层为空、分位数并列导致某层为 0、标签含 1—4 以外值、空输入。对应抛 `ValueError` 或按规则退化，并在日志留痕。

### S2　生成 v2 样本集

新建 `scripts/n2t_build_texture_samples.py`：

- 读取 `review_{period}_v1_B.csv` → 提取 14 维值 → 纹理分层 → 每类 120；
- 复用 `split_train_valid(seed=42)` 生成 train/valid；
- 导出 `data/sample/samples/{period}/samples_{period}_v2_B.{shp,csv}`，**v1 不覆盖**；
- 输出审计表：`result/experiment/texture_sampling/samples_audit/{period}/texture_strata_v2_B.csv`、`overlap_v1_v2.csv`（重叠点号、Jaccard、每类重叠数、各纹理层分布）；
- 控制台/日志给出每类每层配额、与 v1 重叠率。

### S3　补齐真实训练管线

新建以下模块，全部可单测：

| 文件 | 职责 |
|---|---|
| `src/dl/dataset.py` | 真实 `PatchDataset`：读特征堆栈 + 样本 csv，按 `pixel_row/pixel_col` 取 9×9 patch；边界补 0；-9999 中心像元必须报错；标签转 0-based |
| `src/dl/metrics.py` | 混淆矩阵、OA、Kappa、每类 P/R/F1、macro-F1；输入校验 |
| `src/dl/runner.py` | 单次训练：固定种子、训练/验证循环、早停、逐 epoch 记录 loss、保存最佳权重、采集速度与显存 |
| `scripts/n4t_run_experiment.py` | 实验驱动：`--period --group --seed`，输出到 `result/experiment/texture_sampling/{period}/{group}/` |

**指标定义与落盘**：

| 指标 | 采集方式 | 文件 |
|---|---|---|
| 训练/验证 loss | 每 epoch 均值 | `history.csv` + `loss_curve.png` |
| OA / Kappa / macro-F1 | 最佳权重在 valid 上计算 | `metrics.json` |
| 每类 P/R/F1 | 同上 | `metrics.json` |
| 混淆矩阵 | 同上 | `confusion_matrix.csv` + `.png` |
| 点级预测 | 同上 | `predictions.csv`（point_id, y_true, y_pred, prob_*） |
| 推理速度 | warmup 10 batch，正式测 3 次取中位数 | `speed.json`（patch/s、ms/patch） |
| 峰值显存 | `torch.cuda.max_memory_allocated/reserved`，训练结束后读取 | `speed.json` |
| 训练时长、最佳 epoch、参数量 | runner 记录 | `metrics.json` |
| 运行配置 | 超参、seed、环境版本、git commit、时间戳 | `run_config.json` |

### S4　执行实验矩阵

| 期次 | 组 | 样本 | 次数 |
|---|---|---|---|
| 1992 | baseline_random | v1 | 1 |
| 1992 | texture_stratified | v2 | 1 |
| 2021 | baseline_random | v1 | 1 |
| 2021 | texture_stratified | v2 | 1 |

固定 seed=42，共 4 次训练。**不得用验证集调参**；超参在 S0 已冻结，任何改动必须新开一组并记录。

若两组差异 < 1 个百分点，追加稳健性检查：v2 用 seed=43/44 各重抽一次样本并训练，报告均值±标准差；v1 因已定稿不重抽，只作参照。是否追加由执行者在看到首轮结果后判断，并在报告中说明。

### S5　汇总与统计

新建 `scripts/n2t_compare_report.py`：

1. 汇总 4 次运行到 `summary.csv`（期次、组、OA、Kappa、macro-F1、最佳 epoch、训练时长、patch/s、峰值显存、参数量）；
2. 绘制对比图：loss 曲线（同期两组同图）、OA/Kappa 柱状图、速度/显存柱状图；
3. 对验证集做分层 bootstrap（1000 次）给出 OA/Kappa 的 95% 置信区间；
4. 计算 v1/v2 验证点重叠；若存在“两套训练集都未使用”的公共点，补一组公共点评估并做 McNemar；若公共点不足（每类 < 10），**只报描述性统计与置信区间，不做显著性声明**。

### S6　报告与产物

新建 `docs/experiment/N2空间纹理采样对照实验报告_成员B_2026-12-02.md`，结构：

1. 问题与老师意见原文；
2. 实验设计：唯一变量、冻结项、样本池限制；
3. 方法：纹理分层算法、公式、伪代码；
4. 数据：v2 样本规模、分层分布、与 v1 重叠率；
5. 结果：loss 曲线、精度表（含 95% CI）、速度、显存、训练时长；
6. 讨论：精度差异是否超出抽样波动；成本收益；2021 纹理 30 m 上采样的限制；
7. 结论：是否建议采用，分“精度”“成本”“可复现性”三条给结论；
8. 局限与后续：样本池 160 的限制、多 seed 稳健性、N3/N4 正式接入需 A 验收。

产物目录：

```
result/experiment/texture_sampling/
├── norm_stats_{period}.json
├── samples_audit/{period}/texture_strata_v2_B.csv
├── samples_audit/{period}/overlap_v1_v2.csv
├── summary.csv / summary.md
├── figures/
└── {period}/{baseline_random|texture_stratified}/
    ├── run_config.json
    ├── history.csv
    ├── loss_curve.png
    ├── metrics.json
    ├── confusion_matrix.csv / .png
    ├── predictions.csv
    ├── speed.json
    └── model_best.pt
```

### S7　测试（与代码同步，不单独等确认）

| 文件 | 必覆盖 |
|---|---|
| `tests/test_texture_sampling.py` | 分层边界（全同值、单层为空）、最大余数合计=120、候选不足回补、非法标签、seed 可复现、空输入抛错 |
| `tests/test_metrics.py` | 已知混淆矩阵的 OA/Kappa/F1 手算值、单类缺失、空输入、标签越界 |
| `tests/test_dataset.py` | patch shape (14,9,9)、边界补 0、中心 -9999 抛错、标签 0-based、样本数一致 |
| `tests/test_runner.py` | 1 epoch 小样本可跑通、history 长度、最佳权重保存、指标文件字段齐全（可用 8×8 假图与 8 点） |

运行：`pytest tests -v`；各模块 `python -m` 冒烟块退出码 0。

---

## 5. 验收标准

| 编号 | 标准 | 判定 |
|---|---|---|
| E-1 | v2 样本每类 120、7:3 分层、字段与 v1 完全一致、EPSG:32648 | 脚本自检 + 人工抽查 |
| E-2 | v1 与 N1/N2 产物零改动（git status 可证） | 交付前检查 |
| E-3 | 4 次训练全部产出完整指标文件，无缺项 | 脚本校验 |
| E-4 | 两套样本使用同一归一化统计、同一超参、同一 seed | `run_config.json` 逐项比对 |
| E-5 | 报告给出 loss 曲线、精度、速度、显存四类数据，并标注 95% CI | 人工审阅 |
| E-6 | 结论与数据一致，不出现预设结论或无依据的显著性表述 | 人工审阅 |
| E-7 | `pytest tests -v` 全通过；冒烟块退出码 0 | 命令输出留痕 |
| E-8 | 报告明确写出“每类池 160、重叠约 75%”的局限 | 人工审阅 |

---

## 6. 执行约束

1. 不覆盖、不移动 `data/sample/**/samples_*_v1_B.*`；v2 只新增。
2. 不改 `data/raw/`、`data/feature/`；不重算 N1 特征。
3. 不跑 N3 树模型；N3 对照由成员A 按同一 v1/v2 样本执行，B 只提供数据与配置。
4. 不使用验证集调参；超参冻结后改动必须新开实验组。
5. 不编造精度、速度、显存数据；无法采集的指标写“未采集”并说明原因。
6. 路径一律 `pathlib` 相对项目根；`src/` 内不用 `print` 验证，指标走 `logging`。
7. 新增依赖（如 matplotlib）先在 `requirements.in` 声明，锁文件后置；不绕过清单。
8. 深度学习权重 `model_best.pt` 不进 Git，按命名放 `result/experiment/`，报告里给路径。
9. 报告与数据交付前，由成员B 自检 E-1—E-9；作为 N3/N4 标准输入需成员A 按交接规则验收签字。

---

## 7. 审核记录

| 轮次 | 日期 | 审核人 | 意见 | 状态 |
|---|---|---|---|---|
| 1 | 2026-12-02 | 成员B 唐磊 | 待审：纹理指标选 GLCM_HOM、分层比例配额、仅跑 SimpleCNN、v2 并存 | 🟡 待签 |
| 2 | | | | |

> 审核通过后，执行者方可创建代码文件并按 S1—S7 顺序执行。执行中如需变更唯一变量或指标口径，先改本文件并重新签认。
