# A-S5 步骤清单与完成记录

> 依据：`docs/A-S5-回执_成员A_贺靖洋_2026-12-07.md`、B 的《A-S5 独立核查 · 1992 过渡带抽样框 v1_B》｜任务：A-S5｜负责人：成员A 贺靖洋
> 规则：每项完成后由本人确认再打勾。2026-12-07 成员A 指示继续完成本轮任务，勾选按实际执行结果代填；17 个 L 点抽检已于 2026-12-08 由成员A 完成，最终签署待确认。
> 执行日期：2026-12-07

- [x] S5-0 接收 B 的抽样框并完成三项检查
  证据：`docs/A-S5-回执_成员A_贺靖洋_2026-12-07.md` §一；10 个文件 MD5 已登记；EPSG:32648、12 字段/80 点、概率与 margin ∈ [0,1] 全部通过；与 N2 样本最小间距 127.279 m。

- [x] S5-1 生成逐点判读证据与影像切片
  证据：`src/as5/as5_interpret.py`；`result/as5/as5_worktable_1992_v1_A.csv`（81 行）；`result/as5/chips/` 81 张；拼图 9 张；全区分幅图 4 张；判读前未读取 CNN/ViT 预测列。

- [x] S5-2 80 点逐点判读并回写 true_label
  证据：`result/as5/as5_labels_1992_v1_A.csv`、`result/as5/as5_interpretation_1992_v1_A.csv`；H 32 / M 32 / L 17；低置信度点已单列。

- [x] S5-3 按 stratum 统计判读正确率与 Wilson 95% CI
  证据：`src/as5/as5_stats.py`、`result/as5/as5_stats_by_stratum_1992_v1_A.csv`；urban RF 23/30=0.767 [0.591,0.882]，CNN 16/30=0.533，ViT 21/30=0.700；cropland RF 24/30=0.800；other RF 11/20=0.550。

- [x] S5-4 计算过渡带候选池加权 OA 与城镇/耕地 UA、PA
  证据：`result/as5/as5_stats_summary_1992_v1_A.json`；分层 bootstrap 10,000 次、seed=42；RF 加权 OA 0.762 [0.654,0.858]、城镇 UA 0.855 [0.688,0.990]、城镇 PA 0.757 [0.577,0.916]；与 N3 的 0.714286 并列，CI 覆盖该值。

- [x] S5-5 复核 1992_0360 与低置信度敏感性
  证据：`result/as5/as5_report_1992_v1_A.md` §六/§七；0360 判读为耕地（M），RF 预测城镇，属真实错分而非标签错误；17 个 L 点已给出剔除分析与 UA 上下界。

- [x] S5-6 模块测试与冒烟
  证据：`tests/test_as5_interpret.py`、`tests/test_as5_stats.py`；22 passed；两个模块冒烟退出码 0。全量测试在既有 `test_s4_diagnose` 的 `np.cov` 处触发环境级 0xc06d007f，已在 ReadMe 记录。

- [x] S5-7 ReadMe、报告、回执与 MD5
  证据：`result/as5/readme_as5_v1_A.txt`、`result/as5/as5_report_1992_v1_A.md`、`docs/A-S5-回执_成员A_贺靖洋_2026-12-07.md`；7 个数据/报告产物与 4 个代码/测试文件 MD5 已登记。

- [x] S5-8 步骤清单与 history
  证据：本文件；`progress/history.md` 已追加 2026-12-07 A-S5 记录。

- [x] S5-9 17 个 L 点人工抽检
  证据：`result/as5/as5_L_review_1992_v1_A.csv`；17/17 点，维持 11、存疑维持 6、改判 0；a_label 与 v1 完全一致，统计不重跑。

## 待成员A 确认

1. [已完成 2026-12-08] 17 个 L 点抽检：维持 11、存疑维持 6、改判 0，见 `result/as5/as5_L_review_1992_v1_A.csv`。
2. 待确认：A-S5 报告与回执的电子签署；确认前不得对外引用。
3. N4 签收待成员B 补齐模型、2021 分类栅格、训练记录与精度表。
