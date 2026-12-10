# 任务清单 · N4 v2 整改重跑（CNN / ViT）

> 任务编号：N4-v2
> 依据：成员A《N4收尾任务清单_v1_2026-12-09.md》
> 创建日期：2026-12-09
> 状态：🟢 执行完成，待成员A 验收签署
> 硬约束：不覆盖 v1 原件；官方 valid 只评一次不参与早停；1992 如实报告不强行达标；不代签；不 git commit/push

---

## 步骤打勾清单

### A. 代码改造（随代码同步生成测试）

| 子步骤 | 内容 | 状态 | 备注 |
|---|---|---|---|
| A1 | 新建 `src/dl/inner_split.py`：官方 train 分层 8:2 切 inner_train/inner_val，零交集断言 | ✅ | 纯函数模块，numpy/pandas only；seed=42 可复现 |
| A2 | 新建 `tests/test_inner_split.py` | ✅ | 20 用例（正常/边界/异常），含真实数据集成测试 |
| A3 | 改造 `runner._run_core`：inner_val 早停 + 官方 valid 独立 official_loader 只评一次 | ✅ | v1 路径行为不变，保护既有用例 |
| A4 | `runner` 解耦 `sample_version`（加载）/ `samples_version`（标注） | ✅ | 修复 v2_B 样本点集与 v1_B 不相交导致掩膜为空的 bug |
| A5 | 新增 `runner.run_n4_v2` 入口 | ✅ | 产物 v2_B，记录落盘 `log/N4_v2/` |
| A6 | `infer.py` 新增 `apply_feature_nodata_mask` + `predict_raster` 参数 `mask_feature_nodata` | ✅ | 边界掩膜后叠加：任一波段 ≤ -9000 或非有限 → 0 |
| A7 | `tests/test_infer.py` 补 5 个掩膜用例 | ✅ | 正常/边界/异常三类 |
| A8 | 新建编排脚本 `scripts/run_n4_v2.py` | ✅ | 含 sys.path 引导；一键生成 inner_split + 4 组训练 + 4 幅推理 + modelCompare + 复算断言 |

### B. 内层划分

| 子步骤 | 内容 | 状态 | 备注 |
|---|---|---|---|
| B1 | 生成 `inner_split_{1992,2021}_v1_B.csv` | ✅ | inner_train 268 / inner_val 68（每期） |
| B2 | 断言与官方 valid 144 点零交集 | ✅ | `assert_no_overlap_with_official` 通过 |

### C. 训练（官方 valid 仅最终评价一次）

| 子步骤 | 内容 | 状态 | 备注 |
|---|---|---|---|
| C1 | CNN 1992 | ✅ | OA=0.666667 / Kappa=0.555556 / best_epoch=25（内层早停） |
| C2 | ViT 1992 | ✅ | OA=0.673611 / Kappa=0.564815 / best_epoch=27 |
| C3 | CNN 2021 | ✅ | OA=0.951389 / Kappa=0.935185 / best_epoch=25 |
| C4 | ViT 2021 | ✅ | OA=0.986111 / Kappa=0.981481 / best_epoch=36 |

### D. 推理与 NoData 修复

| 子步骤 | 内容 | 状态 | 备注 |
|---|---|---|---|
| D1 | 4 幅分类栅格 `classify_{period}_{model}_v2_B.tif` | ✅ | 边界 + 特征 NoData 双重掩膜 |
| D2 | 2021 剔除边界内特征缺失像元 | ✅ | v1 2,487,385 → v2 2,476,591，差 10,794（与 A 指出一致） |
| D3 | 1992 与 v1 一致 | ✅ | 621,849 = 621,849，差 0 |

### E. 校验与复算

| 子步骤 | 内容 | 状态 | 备注 |
|---|---|---|---|
| E1 | predictions.csv 复算 ↔ accuracyReport ↔ metrics.json official_valid_* 三方一致 | ✅ | 独立脚本断言通过 |
| E2 | modelCompare_N4_v2_B.csv 4 行正确 | ✅ | 可由各 predictions.csv 完全复算 |
| E3 | 全量 pytest | ✅ | 292 passed, 4 skipped（既有 267 + 新增 25 未破坏） |

### F. 文档与打包

| 子步骤 | 内容 | 状态 | 备注 |
|---|---|---|---|
| F1 | 包内 `ReadMe_N4_v2_B.txt` | ✅ | 七节完整说明 |
| F2 | 包内 `交付清单_MD5.txt` | ✅ | 脚本遍历生成，63 文件逐一对应，计数=实际 |
| F3 | 包内 `给成员A_交付说明_v2.txt` | ✅ | 逐条回应整改，不代签 |
| F4 | 工作区 `docs/handoff/N4/readme_n4_v2_B.txt` | ✅ | ReadMe 全文 + 内嵌逐文件 MD5 |
| F5 | 打包到 `docs/N4_交付包_v2_B_2026-12-09/` | ✅ | v1 原件未触碰 |
| F6 | 留痕 `progress/task-N4-v2.md` + `progress/history.md` | ✅ | 本轮 |

---

## 核心交付物

- 模型权重：`result/classify/model_{cnn,vit}_{1992,2021}_v2_B.pt`（4）
- 分类栅格：`result/classify/classify_{1992,2021}_{cnn,vit}_v2_B.tif`（4）
- 精度：`result/accuracy/{accuracyReport,confusionMatrix}_*_v2_B.csv`（8）+ `modelCompare_N4_v2_B.csv`
- 训练记录：`log/N4_v2/{model}_{period}/`（各 9 文件）+ `log/N4_v2/{model}_{period}.log`（4）
- 内层划分：`result/n4_v2/inner_split_{1992,2021}_v1_B.csv`（2）
- 交付包：`docs/N4_交付包_v2_B_2026-12-09/`（64 文件，含 3 份文档）
- 工作区 ReadMe：`docs/handoff/N4/readme_n4_v2_B.txt`

## v2.1 文档口径修正（2026-12-09，按成员A v2 评审 5 项反馈）

> 仅改文档/生成器，不重训、不覆盖 v2 模型产物（4 权重 + 4 栅格 + 9 精度 CSV 的 MD5 与 v2 完全一致，已逐文件核验）。

| # | 反馈 | 修正 | 状态 |
|---|---|---|---|
| 1 | 4 份 run_config.json 的 inner_split 为 E:\ 绝对路径 | 8 份（workspace log/N4_v2 + 包内 train_log）改为相对路径 `inner_split/inner_split_{period}_v1_B.csv` | ✅ |
| 2 | 4 份 model_card.md 样本版本写成 v2_B，实际样本是 v1_B | 8 份区分「样本版本（加载）v1_B」与「产物标注版本 v2_B」；runner.py 生成器同步修正（`_write_model_card` 新增 `sample_version`、run_config `inner_split` 改相对），重跑不复现 | ✅ |
| 3 | 缺官方清单标注 | ReadMe §一 明确《交付清单_MD5.txt》为官方文件清单；工作区 docs/handoff/N4/readme_n4_v2_B.txt 为同源副本 | ✅ |
| 4 | 未明确 v1 指标已被 v2 取代 | ReadMe 补写：v1 为验证集早停选最佳 epoch 口径，已被 v2 官方单次评价取代；v1 仅作历史记录，N5 以 v2 为准 | ✅ |
| 5 | 签署状态前后矛盾 + train_log/ 路径表述不一 | ReadMe §七 与 交付说明 §七 统一为「B 已签署、A 待签、B 不代签 A 栏」；训练记录路径统一说明（工作区 log/N4_v2/ ↔ 包内 train_log/） | ✅ |

- 重新生成《交付清单_MD5.txt》（v2.1）：63 文件逐一登记 + 清单自身 = 64，计数=实际；
  桌面副本同步更新，模型产物字节不变。
- 桌面交付：`C:\Users\MR\Desktop\N4_交付包_v2_B_2026-12-09\`（v2.1 修正版）。

## 遗留 / 待办

1. 成员A 三项检查（CRS / 波段或字段 / 数值范围与 NoData）与电子签署 — 待 A
2. 1992 两模型未达达标线，如实报告；留待 N5 与 A 侧模型并列对比
3. 未执行 git commit / push（需用户许可）
