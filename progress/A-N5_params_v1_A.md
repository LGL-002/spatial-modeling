# A-N5 参数与口径表 v1

> 日期：2026-12-10　｜　负责人：成员A 贺靖洋　｜　节点：N5
> 依据：`progress/guidance/A-N5-guidance.md`；《数据与接口约定 v3》§4.3、§8、§9；第 7 次纪要 §三
> 用途：冻结 N5 的模型范围、输入版本、标签映射、指标定义、字段规则与命名，供 N5-3 至 N5-7 执行与复核。

---

## 一、任务编号与范围

| 事项 | 决定 | 说明 |
| --- | --- | --- |
| 任务编号 | 暂用 A-N5 | 分工指南 v6 的 A-S5 已被 1992 过渡带独立核查占用，A-S6 已分配给 N7 报告统稿；最终编号由第 8 次纪要裁定，裁定后发新版本 |
| 节点范围 | 精度复算、八行对比、N5 报告、交付签收 | 不重训、不重新划分、不使用验证集调参 |
| 整图分类栅格 | 不在 N5 范围 | 成员A 的 RF 两期栅格列为 N6 前置；2021 XGB/Stack 栅格由 N6 前另行裁决 |
| 深度模型版本 | N4 v2_B | v1_B 仅作历史记录，不进入对比表 |

---

## 二、输入版本与模型清单

| 期次 | 模型 | 负责人 | 模型文件 | 精度表 | 预测来源 |
| --- | --- | --- | --- | --- | --- |
| 1992 | RF | A | `model_rf_1992_v1_A.joblib` | `accuracyReport_1992_rf_v1_A.csv` | `validationPredictions_1992_rf_v1_A.csv`（已有） |
| 1992 | CNN | B | `model_cnn_1992_v2_B.pt` | `accuracyReport_1992_cnn_v2_B.csv` | `log/N4_v2/cnn_1992/predictions.csv` |
| 1992 | ViT | B | `model_vit_1992_v2_B.pt` | `accuracyReport_1992_vit_v2_B.csv` | `log/N4_v2/vit_1992/predictions.csv` |
| 2021 | RF | A | `model_rf_2021_v1_A.joblib` | `accuracyReport_2021_rf_v1_A.csv` | N5-3 由 joblib 重生成（不重训） |
| 2021 | XGBoost | A | `model_xgb_2021_v1_A.joblib` | `accuracyReport_2021_xgb_v1_A.csv` | N5-3 由 joblib 重生成（不重训） |
| 2021 | Stacking | A | `model_stack_2021_v1_A.joblib` | `accuracyReport_2021_stack_v1_A.csv` | N5-3 由 joblib 重生成（不重训） |
| 2021 | CNN | B | `model_cnn_2021_v2_B.pt` | `accuracyReport_2021_cnn_v2_B.csv` | `log/N4_v2/cnn_2021/predictions.csv` |
| 2021 | ViT | B | `model_vit_2021_v2_B.pt` | `accuracyReport_2021_vit_v2_B.csv` | `log/N4_v2/vit_2021/predictions.csv` |

样本与特征版本：

- 样本：`data/sample/samples_1992_v1_B.csv`、`samples_2021_v1_B.csv`；每期 480 点，train 336 / valid 144，四类各 84/36，`random_state=42`。
- 特征：`data/feature/1992_featureStack_v1_A.tif`（30 m）、`2021_featureStack_v1_A.tif`（15 m），14 维顺序锁定。
- A-S5 旁证：`result/as5/as5_report_1992_v1_A.md`、`docs/A-S5-回执_成员A_贺靖洋_2026-12-07.md`。

---

## 三、标签与编码

| 来源 | 原始编码 | N5 统一编码 | 转换 |
| --- | --- | --- | --- |
| 成员A 精度表、混淆矩阵、逐点预测 | 1—4 | 1—4 | 不变 |
| 成员B `predictions.csv` | 0—3 | 1—4 | `+1` |
| 成员B `accuracyReport`、`confusionMatrix` | 1—4 | 1—4 | 不变 |

类别映射：1 urban 城镇用地、2 vegetation 植被、3 cropland 耕地、4 water 水域；0 为未分类/NoData，不参与验证集指标。

---

## 四、指标定义

| 指标 | 定义 | 实现要点 |
| --- | --- | --- |
| n_valid | 验证集样本数 | 固定 144 |
| OA | 对角线和 / n_valid | 6×6 矩阵中 1—4 类 |
| Kappa | `(po - pe) / (1 - pe)` | `pe` 由行和、列和计算；`pe=1` 时记 `NA` |
| PA_i | recall = CM[i,i] / 行和_i | 行方向为真实类 |
| UA_i | precision = CM[i,i] / 列和_i | 列方向为预测类 |
| F1_i | `2 * PA_i * UA_i / (PA_i + UA_i)` | 分母为 0 时记 `NA` |
| F1_macro | 四类 F1 的算术平均 | 与 sklearn `f1_score(average="macro")` 对齐 |
| 混淆矩阵 | 行为真实、列为预测，0—4 + 合计 | 6×6，末行末列为合计 |

阈值：达标线 OA > 75% 且 Kappa > 0.70；目标线 OA ≥ 80% 且 Kappa ≥ 0.75。

---

## 五、`modelCompare` 字段规则

字段顺序：`model, period, n_valid, OA, Kappa, F1_macro, PA_1, UA_1, F1_1, PA_2, UA_2, F1_2, PA_3, UA_3, F1_3, PA_4, UA_4, F1_4, best_epoch, n_params, train_time_sec`。另加 `standard` 列，取值 `target` / `threshold` / `fail`，分别对应目标线、达标线与未达标；21 个必备字段保持不变。

| 字段 | 树模型（RF/XGB/Stack） | 深度模型（CNN/ViT） |
| --- | --- | --- |
| `best_epoch` | `NA` | 取 `metrics.json` 的 `best_epoch` |
| `n_params` | RF/XGB 为各树节点数之和；Stacking 为 RF 与 XGB 节点数之和 + SVM 支持向量数 + 元学习器系数个数；ReadMe 注明为异构规模描述，不与 CNN/ViT 参数量直接比较 | 取 `metrics.json` 的 `n_params` |
| `train_time_sec` | 按训练日志首尾时间戳估算，注明“含训练集 CV”；无法估算填 `NA` | 取 `metrics.json` 的 `train_time_sec` |

精度与格式：

- `modelCompare` 的指标保留 6 位小数；源精度表保留原精度，不回写。
- 行顺序：1992 RF、1992 CNN、1992 ViT、2021 RF、2021 XGBoost、2021 Stacking、2021 CNN、2021 ViT。
- 模型名统一小写：`rf`、`xgb`、`stack`、`cnn`、`vit`。

---

## 六、命名与输出

| 产物 | 命名 | 位置 |
| --- | --- | --- |
| 八行对比表 | `modelCompare_1992_2021_v1_A.csv` | `result/accuracy/` |
| N5 报告 | `n5_report_v1_A.md` | `result/accuracy/` |
| ReadMe | `readme_n5_v1_A.txt` | `result/accuracy/` |
| 输入接收日志 | `A-N5_intake_v1_A.txt` | `log/` |
| 交叉复核日志 | `A-N5_verify_v1_A.txt` | `log/` |
| 交接记录 | `N5-交接_成员A_贺靖洋_2026-12-XX.md` | `docs/` |

命名遵循约定 §7：精度与对比表按“要素_期次_版本_负责人”；要素词 ASCII。

---

## 七、待确认项

1. 任务编号 A-N5 为暂用，最终编号待第 8 次纪要裁定。
2. 整图分类栅格不在 N5 范围；如双方要求纳入，按指导文件新版本扩展。
3. 树模型 `train_time_sec` 采用日志区间估算，估算口径需在 N5-4 写入 ReadMe；如成员B 要求统一为 `NA`，按新版本调整。

---

## 八、依据

第10组. 《数据与接口约定 v3》. 2026. 内部文档（DOCX）.

第10组. 《第7次小组讨论纪要：N4签收与N5启动》. 2026. 内部文档（MD）.

贺靖洋. 《A-N5 指导文件：N5 精度复算与五模型对比》. 2026. 内部文档（MD）.
