# A-N5 指导文件：N5 精度复算与五模型对比

> 编写日期：2026-12-10　｜　执行人：成员A 贺靖洋　｜　节点：N5
> 上位依据：《数据与接口约定 v3》§4.3、§8、§9；《第 7 次小组讨论纪要：N4 签收与 N5 启动》§三；《双成员分工与执行指南 v6》M6；`AGENTS.md` v8 §5—§7
> 编号说明：本节点暂用 A-N5。分工指南 v6 的 A-S5 已被 1992 过渡带独立核查占用，A-S6 已分配给 N7 报告统稿；最终编号由第 8 次纪要裁定，裁定后按新编号发布新版本，不覆盖本版。

---

## 一、任务目标

成员A 在 N4 v2.1 已签收、A-S4 v1 已交付的基础上，用同一套精度脚本复算 1992 与 2021 两期全部可用模型的验证集指标，合并为 `modelCompare`，完成 N5 报告、ReadMe、交接与签收。本节点不重训模型、不重新划分样本、不使用验证集调参。

模型范围：

- 1992 期：RF（成员A，主结果）、CNN（成员B，v2_B，仅对比）、ViT（成员B，v2_B，仅对比）；
- 2021 期：RF、XGBoost、Stacking（成员A）、CNN、ViT（成员B，v2_B），五模型并列。

交付物：

| 文件 | 说明 |
| --- | --- |
| `result/accuracy/modelCompare_1992_2021_v1_A.csv` | 八行对比表，1992 三行、2021 五行，字段按第 7 次纪要 §三.3 |
| `result/accuracy/n5_report_v1_A.md` | N5 精度与对比报告，含达标线/目标线判定、限制说明与 A-S5 旁证 |
| `result/accuracy/readme_n5_v1_A.txt` | 数据来源、口径、复现命令、字段定义、MD5 与签署 |
| `log/A-N5_intake_v1_A.txt` | 输入接收与三项检查日志 |
| `log/A-N5_verify_v1_A.txt` | 指标交叉复核日志 |
| `src/n5/n5_intake.py`、`src/n5/n5_metrics.py` | 输入检查与统一精度引擎 |
| `tests/test_n5_intake.py`、`tests/test_n5_metrics.py` | 对应 pytest 用例与冒烟 |
| `docs/N5-交接_成员A_贺靖洋_2026-12-XX.md` | N5 交接记录，交成员B 签收 |

---

## 二、前置依赖

1. N4 v2.1 已于 2026-12-09 验收通过并关闭；成员B 的 4 份 v2_B 精度表、4 份混淆矩阵、4 份 `predictions.csv`、`metrics.json` 与 `modelCompare_N4_v2_B.csv` 已归档。
2. A-S4 v1 已交付：4 个 joblib 模型、4 份单模型精度表、4 份混淆矩阵、1992 RF 逐点预测与训练日志。
3. A-S5 报告已给出 1992 过渡带限制的独立核查结论，可作为 N5 报告旁证。
4. N2 两期 480 点样本与 N1 两期 14 维特征堆栈保持只读，版本分别为 `v1_B` 与 `v1_A`。
5. `lqy_rs` 环境可用：Python 3.11.18、pandas 3.1.0、scikit-learn 1.9.1、XGBoost 3.2.0、joblib 1.6.0。
6. 本指导文件经成员A 确认后生效；N5-1 与 N5-2 已获成员A 指示执行。

---

## 三、资料清单

| 资料 | 路径 | 状态 |
| --- | --- | --- |
| 成员A 4 个 joblib 模型 | `result/classify/model_{rf_1992,rf_2021,xgb_2021,stack_2021}_v1_A.joblib` | 已具备（只读） |
| 成员A 单模型精度表 | `result/accuracy/accuracyReport_{1992_rf,2021_rf,2021_xgb,2021_stack}_v1_A.csv` | 已具备（只读） |
| 成员A 精度汇总 | `result/accuracy/accuracyReport_1992_2021_v1_A.csv` | 已具备（只读） |
| 成员A 混淆矩阵 | `result/accuracy/confusionMatrix_{1992_rf,2021_rf,2021_xgb,2021_stack}_v1_A.csv` | 已具备（只读） |
| 成员A 1992 逐点预测 | `result/accuracy/validationPredictions_1992_rf_v1_A.csv` | 已具备（只读） |
| 成员B v2_B 精度表 | `result/accuracy/accuracyReport_{1992,2021}_{cnn,vit}_v2_B.csv` | 已具备（只读） |
| 成员B v2_B 混淆矩阵 | `result/accuracy/confusionMatrix_{1992,2021}_{cnn,vit}_v2_B.csv` | 已具备（只读） |
| 成员B v2_B 逐点预测 | `log/N4_v2/{cnn,vit}_{1992,2021}/predictions.csv` | 已具备（只读） |
| 成员B N4 对比表 | `result/accuracy/modelCompare_N4_v2_B.csv` | 已具备（只读） |
| 成员B 训练指标 | `log/N4_v2/{cnn,vit}_{1992,2021}/metrics.json` | 已具备（只读） |
| A-S5 报告与回执 | `result/as5/as5_report_1992_v1_A.md`、`docs/A-S5-回执_成员A_贺靖洋_2026-12-07.md` | 已具备（只读） |
| 1992/2021 样本 | `data/sample/samples_{1992,2021}_v1_B.csv` | 已具备（只读） |
| 1992/2021 特征堆栈 | `data/feature/{1992,2021}_featureStack_v1_A.tif` | 已具备（只读） |
| 约定 v3 | `docs/数据与接口约定_v3.docx` | 已具备 |
| 第 7 次纪要 | `docs/meetings/第7次小组讨论纪要_N4签收与N5启动_2026-12-09.md` | 已具备 |
| AGENTS v8 | `AGENTS.md` | 已具备 |
| 分工与执行指南 v6 | `docs/工程实践III-任务3-双成员分工与执行指南.docx` | 已具备 |

资料齐全，无“暂停等待”项。

---

## 四、步骤拆解

| 步 | 操作 | 责任 | 产出 |
| --- | --- | --- | --- |
| N5-1 | 立项与口径冻结：建七节指导文件、任务清单、参数表；登记输入版本；明确编号与范围 | 自动起草 + **成员A 确认** | 本文件、`progress/task-A-N5.md`、`progress/A-N5_params_v1_A.md` |
| N5-2 | 输入接收与三项检查：模型可加载、字段与波段一致、精度表与预测 144 点、点集一致、MD5 登记 | 自动 | `log/A-N5_intake_v1_A.txt` |
| N5-3 | 统一精度引擎：从 joblib 重生成成员A 验证预测（不重训），读取成员B `predictions.csv`，统一 0/1 编码，输出 OA、Kappa、PA、UA、F1 与混淆矩阵 | 自动 | `src/n5/n5_metrics.py`、`tests/test_n5_metrics.py` |
| N5-4 | 汇总八行对比：1992 RF/CNN/ViT 三行 + 2021 RF/XGB/Stack/CNN/ViT 五行，补齐 21 个必备字段与 `standard` 分档列 | 自动 | `modelCompare_1992_2021_v1_A.csv` |
| N5-5 | 交叉复核：成员A 用模型重算对 v1 表，成员B 用预测重算对 v2 表；断言混淆矩阵合计 144、指标逐项一致 | 自动 | `log/A-N5_verify_v1_A.txt` |
| N5-6 | 对比报告：2021 五模型与“验证集高分不外推”说明；1992 RF 主结果、深度模型未达达标线、30 m 分辨率与城镇—耕地混淆；A-S5 作旁证 | 自动起草 + **成员A 确认** | `result/accuracy/n5_report_v1_A.md` |
| N5-7 | 交付包：ReadMe、MD5、只读、交接记录，交成员B 签收 | 自动 + **双方确认** | `readme_n5_v1_A.txt`、`docs/N5-交接_成员A_贺靖洋_2026-12-XX.md` |
| N5-8 | 测试与收尾：pytest、模块冒烟、步骤清单打勾、`history.md` 追加；必要时写第 8 次纪要与 AGENTS v9 | 自动 + **本人确认** | 测试结果、`progress/task-A-N5.md`、`progress/history.md` |

范围说明：N5 只做精度复算、对比、报告与交接，不生成整图分类栅格。成员A 的 RF 两期分类栅格是 N6 变化检测的前置，另行任务处理；2021 XGBoost/Stacking 栅格是否需要生成，由 N6 前另行裁决。若双方要求把整图推理纳入 N5，按本文件新版本扩展，不覆盖本版。

---

## 五、验收标准

1. 输入完整：成员A 4 个 joblib 模型可加载，`class_codes_` 为 1—4、`band_names_` 为 14 维锁定顺序；成员A 4 份 v1_A 表与成员B 4 份 v2_B 表齐全。
2. 点集一致：1992/2021 验证集均为 144 点，四类各 36 点；成员B 的 `predictions.csv` 点集与官方 valid 样本点集一致；成员A 1992 逐点预测点集与成员B 1992 点集一致。
3. 版本正确：对比只使用 N4 v2_B 与 A-S4 v1 指标；v1_B 深度模型指标不得进入 `modelCompare`。
4. 对比表完整：`modelCompare` 共 8 行、21 个必备字段 + 1 个 `standard` 分档列；1992 三行、2021 五行；必备字段名与第 7 次纪要 §三.3 一致。
5. 指标可复算：由预测或模型重算的 OA、Kappa、PA_1—4、UA_1—4、F1_1—4、F1_macro 与来源精度表逐项一致，容差 1e-6。
6. 混淆矩阵合规：6×6（含 0 类与合计），行和、列和与总数 144 自洽；class 0 全零。
7. 分档判定：2021 五模型逐项给出达标线/目标线结论；1992 RF 给出主结果结论；1992 CNN/ViT 如实标注未达达标线、仅作对比。
8. 报告限制说明：写明 2021 验证集高分仅代表验证集、1992 深度模型受 30 m 与城镇—耕地混淆限制、A-S5 独立核查作为旁证，不得外推全图精度。
9. 交付合规：ReadMe 含来源、字段定义、复现命令、MD5 与签署；交接件只读；命名符合约定 §7。
10. 测试合规：`pytest tests/test_n5_intake.py tests/test_n5_metrics.py -v` 全通过；两个模块 `__main__` 冒烟退出码 0；`src/` 不用 print 验证。

---

## 六、执行约束

1. N2 样本、N1 特征、A-S4 模型与精度表、N4 v2.1 交付物均为只读输入，不修改原件；需要变更时由原负责人发布新版本。
2. N5 不重训模型、不重新划分样本、不使用验证集调参、不更换随机种子；所有复算固定沿用原模型与原划分。
3. 深度模型只使用 `v2_B` 指标与 `v2_B` 预测；`v1_B` 仅作历史记录，不进入对比表。
4. 标签编码统一：成员B 的 `predictions.csv` 为 0—3，使用前加 1；成员A 的逐点预测为 1—4，直接使用；转换规则写入 ReadMe。
5. 指标定义统一：PA 为 recall（行方向），UA 为 precision（列方向），F1 为二者调和平均，F1_macro 为四类算术平均；实现后必须与来源表逐项复核。
6. `modelCompare` 指标保留 6 位小数；源精度表保留原精度，不回写、不覆盖。
7. 树模型的字段口径：`best_epoch` 填 `NA`；`n_params` 填模型规模，RF/XGB 为各树节点数之和，Stacking 为 RF 与 XGB 节点数之和加 SVM 支持向量数与元学习器系数个数，并在 ReadMe 注明该字段为异构模型规模描述、不与 CNN/ViT 参数量直接比较；`train_time_sec` 按训练日志首尾时间戳估算并注明“含训练集 CV”，无法估算时填 `NA`，不得编造。
8. 路径一律 `pathlib` 相对项目根，不出现 `D:\`、`E:\` 绝对路径；全部产物与中间文件写项目目录，不在 C 盘生成。
9. 运行统一用 `conda run -n lqy_rs`；日志写 `log/`；`src/` 内验证用 `assert` 与 `logging`，不用 `print`。
10. 不执行 `git commit`、`git push` 或 tag；不改动 AGENTS.md、分工指南与已签署文件；编号与范围如需调整，由第 8 次纪要固化后再发新版本。
11. 本节点范围外：整图分类栅格、N6 转移矩阵、街道统计与专题图；不得在 N5 内顺带生成或修改。

---

## 七、审核记录

| 角色 | 姓名 | 确认事项 | 签署日期 |
| --- | --- | --- | --- |
| 执行者 | 贺靖洋 | 任务目标、模型范围、指标口径、字段规则、验收标准；N5-1 与 N5-2 执行指令 | 2026-12-10（电子确认） |
| 复核 | 唐磊 | N5 对比表字段、v2_B 指标引用、交接格式 | 待 N5 签收 |

---

## 依据

第10组. 《数据与接口约定 v3》. 2026. 内部文档（DOCX）.

第10组. 《第7次小组讨论纪要：N4签收与N5启动》. 2026. 内部文档（MD）.

第10组. 《工程实践III-任务3-双成员分工与执行指南 v6》. 2026. 内部文档（DOCX）.

贺靖洋. 《A-S4 树模型交付说明（ReadMe）v1》. 2026. 内部文档（TXT）.

唐磊. 《N4 深度学习模型交付说明（CNN / ViT）n4_v2.1_B》. 2026. 内部文档（TXT）.
