# A-N5 步骤清单与完成记录

> 依据：`progress/guidance/A-N5-guidance.md`、`progress/A-N5_params_v1_A.md`｜节点：N5｜负责人：成员A 贺靖洋
> 规则：每项完成后由本人确认再打勾。2026-12-10 成员A 指示执行 N5-1 至 N5-7，勾选按实际执行结果代填；最终签认待本人复核。
> 执行日期：2026-12-10

- [x] N5-1 立项与口径冻结
  证据：`progress/guidance/A-N5-guidance.md`（七节）；`progress/A-N5_params_v1_A.md`（模型清单、标签映射、指标定义、字段规则、命名）；`progress/task-A-N5.md`（本文件）。任务编号暂用 A-N5，范围限定为精度复算、八行对比、报告与交接，不含整图分类栅格。

- [x] N5-2 输入接收与三项检查
  证据：`log/A-N5_intake_v1_A.txt`（MD5 `12071DF1C29CAF0777B1AE9133304E7C`）；`src/n5/n5_intake.py`；`tests/test_n5_intake.py`（10 passed，直接运行 10 passed，脚本退出码 0）。4 个 A 模型可加载，`class_codes_`、14 维波段、期次与模型名全部正确，MD5 与 `readme_s4_v1_A.txt` 登记一致；A 4 份 v1_A 表与 B 4 份 v2_B 表均为 n_valid=144；B 4 份 `predictions.csv` 各 144 行、36 点/类，重算 OA/Kappa/F1 与 v2_B 表逐项一致（容差 1e-6）；A 1992 逐点预测 144 行与 v1_A 表一致；8 份混淆矩阵 4×4 合计 144、6×6 合计自洽；B 对比表 4 行 21 字段；1992/2021 valid 点集与 A/B 预测一致；样本、特征与 A-S5 报告 MD5 已登记；`np.cov` 冒烟通过。

- [x] N5-3 统一精度引擎与测试
  证据：`src/n5/n5_metrics.py`、`tests/test_n5_metrics.py`、`log/A-N5_metrics_v1_A.txt`（MD5 `1B83F8B0031CC7C9C5B3182CE6E4F77A`）。八模型指标已复算：1992 RF OA=0.819444/Kappa=0.759259，CNN 0.666667/0.555556，ViT 0.673611/0.564815；2021 RF/XGB/Stack 均 1.000000/1.000000，CNN 0.951389/0.935185，ViT 0.986111/0.981481；8 份混淆矩阵合计 144；引擎指标与来源精度表逐项一致（容差 1e-6）。`pytest tests/test_n5_metrics.py tests/test_n5_intake.py -v` 为 21 passed；`python src/n5/n5_metrics.py` 退出码 0。

- [x] N5-4 八行 `modelCompare` 汇总
  证据：`result/accuracy/modelCompare_1992_2021_v1_A.csv`（MD5 `E4BCB5BCB4C7D8CB10BBDE518B2FE19A`；8 行、22 列 = 21 个必备字段 + `standard`）；`src/n5/n5_compare.py`；`tests/test_n5_compare.py`（7 passed，直接运行 7 passed；N5 三模块合计 28 passed）；`log/A-N5_compare_v1_A.txt`（MD5 `78712F92EDE76FE53BD7C9A121E6AB89`）。分档 target 6、fail 2；A 侧 `best_epoch` 与 `train_time_sec` 记 `NA`，`n_params` 为节点数（1992 RF 28256、2021 RF 3148、XGB 3020、Stacking 6311）；B 侧取 `metrics.json`。

- [x] N5-5 交叉复核
  证据：`log/A-N5_verify_v1_A.txt`（MD5 `06655F6462FE657FDB1AF794A76B2280`）；`src/n5/n5_verify.py`；`tests/test_n5_verify.py`（4 passed，直接运行 4 passed；N5 四模块合计 32 passed）。8 模型指标最大差 4.815e-07（B 精度表 6 位小数舍入），A 侧为 0—1.11e-16；8 份混淆矩阵逐元素差 0、合计 144；1992 RF 144 点 `class_code` 与 `pred_code` 与已交付逐点预测一致；八模型点集均与官方 valid 144 点一致；`modelCompare` 8 行 22 列的指标、分档与额外字段逐项一致。

- [x] N5-6 N5 报告
  证据：`result/accuracy/n5_report_v1_A.md`（MD5 `F2513032256C5CAF14F8FE9E230F13B5`；11 节）。报告含八模型总体结果、2021 五模型对比、1992 三模型对比、A-S5 旁证、交叉复核、不确定性与结论；明确写上 2021 验证集高分不外推、1992 CNN/ViT 仅作对比、A-S5 过渡带限制；报告状态为草案，待成员B 复核与 N5 签收。

- [x] N5-7 交付包与 ReadMe/MD5
  证据：`result/accuracy/readme_n5_v1_A.txt`（MD5 `7831D6B6892688DC7FD0E9B2FE43E6D1`）；`docs/N5-交接_成员A_贺靖洋_2026-12-10.md`（MD5 `BB07A2AC71F372209A56E949C1C26B55`）；`docs/handoff/N5/交付清单_MD5_N5_v1_A.txt`（17 个文件，MD5 `634AA67C92F737747674571BAA5EA48D`）；`docs/handoff/N5/N5复核说明_成员A_贺靖洋_2026-12-10.md`（MD5 `DC719CFA6659597CC59A25F41DD1905A`）；`docs/handoff/N5/复核包清单_MD5_N5_v1_A.txt`（20 个文件，MD5 `EF96235DE864C93FF90788E3FC6E10F7`）；`docs/handoff/N5/N5_review_package_v1_A_2026-12-10.zip`（56,135 字节，MD5 `D40D1EB9894F4952B83144E318C95417`；21 个条目，解压核对 21/21，条目无反向斜杠）。17 个交付文件逐项 MD5 校验 17/17 一致并设为只读；三项检查为 modelCompare 8 行 22 列、n_valid=144 且混淆矩阵合计 144、MD5 17/17。原文件位置未移动、未修改。成员B 电子签署待完成。
  v1.1 补正证据：`result/accuracy/n5_report_v1.1_A.md`（MD5 `79F008CED00A7B9A7F9A040CE3E0947C`）；`result/accuracy/readme_n5_v1.1_A.txt`（MD5 `EA85399ADFC75F014AB4A8D95618D798`）；4 份 `validationPredictions_*_v1.1_A.csv`（144 行、36 点/类）；`src/n5/s4_dataset.py`（MD5 `17581209D407B386289713BAA19FA00B`）、`s4_models.py`（MD5 `242E30068B60640EF75A06DDB91F28C1`）；`docs/N5-交接_成员A_贺靖洋_2026-12-10_v1.1.md`（MD5 `52687C3AC281DB42A0153CF712E07F16`）；`docs/handoff/N5/N5复核说明_成员A_贺靖洋_2026-12-10_v1.1.md`（MD5 `57548B9D929B7388DB3F78BC2A88831D`）；`docs/handoff/N5/复核包清单_MD5_N5_v1.1_A.txt`（33 个文件，MD5 `A3DCC244C9AD77FD4D27CE3AC185A3A2`）；`docs/handoff/N5/N5_review_package_v1.1_A_2026-12-10.zip`（829,033 字节，MD5 `B921B4726D226AA15200208F11A34409`；34 个条目，解压核对 34/34，无反向斜杠）。v1.1 在解压包内 `pytest tests -q` 为 32 passed；门槛 2/3 只读复核退出码 0；v1 文件保持只读，原文件未移动。

- [ ] N5-8 测试与收尾
  产出：`pytest tests/test_n5_intake.py tests/test_n5_metrics.py -v` 结果、模块冒烟退出码 0、本文件勾选、`progress/history.md` 追加；必要时第 8 次纪要与 AGENTS v9。

## 待确认

1. 任务编号 A-N5 为暂用；最终编号待第 8 次纪要裁定。
2. 整图分类栅格不在 N5 范围；如双方要求纳入，按指导文件新版本扩展。
3. 树模型 `train_time_sec` 因训练日志未记录完整起始时间，N5-4 记 `NA`；如成员B 要求估算，按新版本调整。
