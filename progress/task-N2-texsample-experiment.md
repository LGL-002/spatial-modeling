# 对照实验初步执行计划

> 关联指导书：`progress/guidance/N2-texsample-guidance.md`
> 生成日期：2026-12-03　起草：成员B 唐磊
> 本计划为**执行清单**，不替代指导书的技术规范；所有步骤按依赖顺序排列，未经过的核验项标记 ⏸

---

## 1. 前置核验（已完成，数据实采）

| # | 核验项 | 状态 | 证据 |
|---|---|---|---|
| P-1 | 1992 特征堆栈在位 | ✅ | `data/feature/1992_featureStack_v1_A.tif`，38.4 MB，14 波段，EPSG:32648，shape (955,1005) |
| P-2 | 2021 特征堆栈在位 | ✅ | `data/feature/2021_featureStack_v1_A.tif`，154 MB，14 波段，EPSG:32648，shape (1909,2010) |
| P-3 | 波段序含 GLCM_HOM | ✅ | ReadMe §4 行 40：波段 13 = GLCM_HOM（NIR 同质性，30 m 网格，值域 0—1） |
| P-4 | 判读台账两期在位 | ✅ | `review_{1992,2021}_v1_B.csv`，final_label 每类 160 点 |
| P-5 | pixel_row/col 在 tif 边界内 | ✅ | 1992 范围 15–944、8–1001；tif 高 955、宽 1005；2021 对应边界内 |
| P-6 | v1 定稿样本只读 | ✅ | git status 无修改；每类 120，7:3 |
| P-7 | GPU 与 PyTorch 在位 | ✅ | RTX 4060 Laptop 8 GB，PyTorch CUDA 已装 |

**硬阻塞项**：`src/dl/train.py` 仅跑 `FakePatchDataset`（行 35–238），`src/dl/data_patch.py` 的 `load_feature_stack`、`load_samples` 为 `NotImplementedError`（行 148、183、210）。**不补真实训练管线，v2 样本生成出来也无法做对照**。

---

## 2. 工作包拆解（WBS）

### WP-1 冻结实验配置

| 项 | 内容 |
|---|---|
| 工作 | 在 `progress/exp/N2-texsample-config.md` 固定超参、种子、归一化口径，作为实验期间的唯一配置源 |
| 依赖 | 无 |
| 输入 | `src/dl/constants.py`（batch_size 等）、GPU 显存上限 8 GB |
| 输出 | `progress/exp/N2-texsample-config.md` |
| 估算 | 0.5 h |
| 验收 | 配置文件包含：模型结构、输入 patch 尺寸 (14×9×9)、优化器/lr/batch_size/max_epoch/patience、随机种子、归一化策略、设备 |

### WP-2 补齐真实训练管线（硬阻塞，优先最高）

| 项 | 内容 |
|---|---|
| 工作 | 替换 `FakePatchDataset` 为真实 `PatchDataset`，落地 `src/dl/dataset.py`、`src/dl/metrics.py`、`src/dl/runner.py`、`scripts/n4t_run_experiment.py` |
| 依赖 | WP-1 |
| 输入 | `data/feature/*_featureStack_v1_A.tif`、`data/sample/samples/*/samples_*_v1_B.csv` |
| 输出 | `src/dl/dataset.py`、`src/dl/metrics.py`、`src/dl/runner.py`、`scripts/n4t_run_experiment.py`、真实 `load_feature_stack` / `load_samples` |
| 估算 | 4 h |
| 验收 | ① 用 1992 v1 的 train 集跑 1 epoch，loss 有值、OA 不是全猜同类；② `run_config.json` 自动生成；③ `speed.json` 含 patch/s 和显存；④ pytest 单测通过 |
| 暂停条件 | patch 边界溢出 tif、-9999 中心像元报错、CUDNN deterministic 下 loss 波动过大 |

### WP-3 纹理分层采样模块

| 项 | 内容 |
|---|---|
| 工作 | 新建 `src/sample/texture_sampling.py`，纯函数：读判读台账 → 取 GLCM_HOM（第 13 波段）→ 类内三分位 → 最大余数法配额 → 层内 seed=42 随机抽 120 |
| 依赖 | WP-1（可与 WP-2 并行） |
| 输入 | `review_{1992,2021}_v1_B.csv`、`{period}_featureStack_v1_A.tif` 第 13 波段 |
| 输出 | `src/sample/texture_sampling.py` |
| 估算 | 2 h |
| 验收 | pytest 覆盖：① 全同值退化、② 单层为空、③ 配额合计=120、④ 候选不足回补、⑤ seed=42 可复现、⑥ 空输入抛错、⑦ 非法标签抛错 |
| 暂停条件 | GLCM_HOM 在某类全部为 -9999（掩膜问题）、判读池某类 < 120 |

### WP-4 生成 v2 样本集

| 项 | 内容 |
|---|---|
| 工作 | `scripts/n2t_build_texture_samples.py`：跑 WP-3 模块 → 7:3 分层划分 → 导出 `samples_{period}_v2_B.{shp,csv}` + 分层审计表 + v1/v2 重叠统计 |
| 依赖 | WP-3 |
| 输入 | 判读台账、特征堆栈、v1 样本（用于重叠审计） |
| 输出 | `data/sample/samples/{period}/samples_{period}_v2_B.{shp,csv}`、`result/experiment/texture_sampling/samples_audit/{period}/texture_strata_v2_B.csv`、`overlap_v1_v2.csv` |
| 估算 | 1 h |
| 验收 | ① 每类 120、train 84/valid 36；② 字段与 v1 完全一致；③ EPSG:32648；④ v1 未被修改（git diff 无改动）；⑤ 重叠率与预期 ~75% 相符 |

### WP-5 执行 4 次训练

| 项 | 内容 |
|---|---|
| 工作 | 1992 v1 baseline → 1992 v2 texture → 2021 v1 baseline → 2021 v2 texture，seed=42 固定 |
| 依赖 | WP-2 + WP-4 |
| 输入 | v1/v2 样本 + 归一化统计（首次跑时生成并缓存到 `norm_stats_{period}.json`，后续两组共用同一文件） |
| 输出 | `result/experiment/texture_sampling/{period}/{baseline_random|texture_stratified}/` 下全套产物 |
| 估算 | 3 h（单次 ~45 min，含早停） |
| 验收 | 每次运行产出：`run_config.json`、`history.csv` + `loss_curve.png`、`metrics.json`（OA/Kappa/每类 F1）、`confusion_matrix.csv/.png`、`predictions.csv`、`speed.json` |
| 暂停条件 | 训练不收敛（30 epoch 后 loss 仍 > 初始值 90%）、valid OA < 50%、显存 OOM |

### WP-6 汇总与统计

| 项 | 内容 |
|---|---|
| 工作 | `scripts/n2t_compare_report.py`：汇总 4 次结果、分层 bootstrap OA/Kappa 95% CI、v1/v2 验证点重叠分析、McNemar（若公共点 ≥ 10） |
| 依赖 | WP-5 |
| 输入 | 4 次运行的 `metrics.json` + `predictions.csv` + `history.csv` |
| 输出 | `result/experiment/texture_sampling/summary.csv`、`summary.md`、对比图（loss/柱状图） |
| 估算 | 1.5 h |
| 验收 | summary.md 含：精度对比表（±95% CI）、速度/显存对比表、v1/v2 重叠率、McNemar 或"公共点不足，仅描述性统计"声明 |
| 暂停条件 | 公共点 < 10 无法做 McNemar → 仅报描述性统计 |

### WP-7 报告撰写与交付

| 项 | 内容 |
|---|---|
| 工作 | 写 `docs/experiment/N2空间纹理采样对照实验报告_成员B_2026-12-03.md`，按指导书 §4 S6 结构 |
| 依赖 | WP-6 |
| 输入 | summary.md + 对比图 + 运行配置 |
| 输出 | 实验报告 md、v2 样本集 |
| 估算 | 2 h |
| 验收 | 报告 §5 "结果" 四类指标齐全、§6 "讨论" 含 2021 纹理 30 m 上采样限制、§8 "局限" 明确写出每类池 160/重叠约 75% |

---

## 3. 里程碑与时间线（优先级从高到低）

```
Day 1 ──────────────────────────────────────────────────
  上午  WP-1  冻结配置 (0.5h)
  下午  WP-2  补真实训练管线（优先） + WP-3 纹理采样模块（并行）
        关键检查点：1992 v1 跑通 1 epoch，loss 正常下降
Day 2 ──────────────────────────────────────────────────
  上午  WP-4  生成 v2 样本 + pytest 跑 WP-2/WP-3/WP-4 单测
  下午  WP-5  1992 baseline + 1992 texture 两次训练
Day 3 ──────────────────────────────────────────────────
  上午  WP-5  2021 baseline + 2021 texture 两次训练
  下午  WP-6  汇总统计 + WP-7 报告撰写
Day 4  预留缓冲（若训练不收敛或 WP-2 单测未过）
```

**并行策略**：WP-3（纹理采样）不依赖 dl 管线，与 WP-2 可完全并行；WP-5 四次训练必须串行（显存 8 GB 一次只够跑一个）。

---

## 4. 风险预案

| 风险 | 概率 | 影响 | 预案 |
|---|---|---|---|
| 训练管线补完后跑 FakePatchDataset 正常、换真实数据 loss 崩 | 中 | 阻塞 WP-5 | 先跑 1992 v1 的 **train-only 小样本 16 点** smoke test，确认 patch 形状、标签 0-based、归一化正确后再跑全量 |
| v2 分层后某类某层候选为 0（全同类值或极端分布） | 低 | 仅该层配额需回补 | 最大余数法已内置回补逻辑；日志记录退化事件并在报告"局限"节注明 |
| 2021 期 GLCM_HOM 全部在 0.5 以上（异质区少），三分位分层仍有效但层次偏斜 | 中 | v2 与 v1 差异偏小，效应量不足 | 执行后若两组 OA 差 < 1 个百分点，追加稳健性检查（seed=43/44 重抽 v2 并重训）；不追加则按"效应量小、成本不抵"论证 |
| v2 样本写入时覆盖 v1 | 极低 | 破坏只读交接物 | 导出脚本用 `Path(v1).exists()` 断言拒绝覆盖；写完用 `git status` 确认 v1 目录零改动 |
| 训练早停后 OA 仍低于 75% 达标线 | 低 | 无法判断采样规则影响 | 先排查 train loss 是否收敛 → 若收敛但 OA 低，说明 SimpleCNN 在 14 维像元上上限如此；报告如实陈述，不调整超参 |

---

## 5. 暂停条件（满足其一即停，不得硬跑）

1. WP-2 真实 PatchDataset 无法正确读 9×9 patch（边界溢出、中心 -9999 未报错）
2. WP-4 生成 v2 时发现某类判读池 final_label 有效数 < 120
3. WP-5 第一次训练后 loss 发散（连续 5 epoch 上升超过 2 倍）
4. 发现 v1 样本已被修改（git status 显示 `data/sample/samples/**/samples_*_v1_B.*` 有改动）

---

## 6. 产物落盘清单

```
progress/
  exp/N2-texsample-config.md
  guidance/N2-texsample-guidance.md          (已存在)

src/
  sample/texture_sampling.py                 (新增)
  dl/dataset.py                              (新增)
  dl/metrics.py                              (新增)
  dl/runner.py                               (新增，替换 train.py 的循环)
  dl/data_patch.py                           (修改：落地真实 load_feature_stack / load_samples)
  dl/train.py                                (修改：FakePatchDataset → 真实 Dataset)

scripts/
  n2t_build_texture_samples.py               (新增)
  n4t_run_experiment.py                      (新增)
  n2t_compare_report.py                      (新增)

data/sample/samples/{1992,2021}/
  samples_{period}_v2_B.{shp,csv,dbf,shx,cpg,prj}    (新增，v1 不动)

result/experiment/texture_sampling/
  norm_stats_{1992,2021}.json                (归一化统计缓存)
  samples_audit/{period}/texture_strata_v2_B.csv
  samples_audit/{period}/overlap_v1_v2.csv
  summary.csv / summary.md
  figures/
  {period}/{baseline_random|texture_stratified}/
    run_config.json / history.csv / loss_curve.png
    metrics.json / confusion_matrix.csv / confusion_matrix.png
    predictions.csv / speed.json / model_best.pt

tests/
  test_texture_sampling.py
  test_metrics.py
  test_dataset.py
  test_runner.py

docs/experiment/
  N2空间纹理采样对照实验报告_成员B_2026-12-03.md
```

---

## 7. 执行前签字

> 本计划已与 `progress/guidance/N2-texsample-guidance.md` 技术规范对齐；所有前置核验完成；风险与暂停条件明确。执行者签字后开始。

- 执行者：唐磊　日期：2026-12-03　电子签署：✅（AI 辅助，成员B 审定后手动签）
- 指导书审核：成员A 贺靖洋（如需作为 N3/N4 标准输入，需 A 按交接规则验收 v2 样本）
