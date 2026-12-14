A-S5 1992 过渡带独立核查 ReadMe
================================================
版本：v1　　负责人：成员A 贺靖洋　　生成日期：2026-12-07
任务：对成员B《A-S5 独立核查 · 1992 过渡带抽样框 v1_B》的 80 点逐点判读，
      统计 1992 过渡带分类可靠性与城镇/耕地 UA、PA，并复核 1992_0360。
依据：《数据与接口约定 v3》、第 6 次小组讨论纪要、AGENTS.md v7、B 的 A-S5 README。

一、输入（B 侧交付，原件只读，副本在 result/as5/input/）
------------------------------------------------
文件名                                            字节数      MD5
as5_sampling_frame_1992_v1_B.csv                     7,788    F5861AD2142E8B0CAE957982D73D6AFB
as5_candidate_pool_1992_v1_B.csv                24,040,617    C8B04A7FF6F4DC54DC30DCF6E15F4239
as5_summary_1992_v1_B.json                             940    B692097630D8DE743D74B049C7EF8C10
prob_urban_cnn_1992.tif                          2,870,723    DF3524DC0C5F04B712FC79C0DD2072F1
prob_urban_vit_1992.tif                          2,851,529    B4A34E875B84D69E3DA1FEFFE726B9C8
prob_margin_cnn_1992.tif                         2,817,055    A18ADB6ADBCEB6D8DA47F40DCCAF6C60
prob_margin_vit_1992.tif                         2,798,078    322135A11BE6E0E2700DBE96FA7DE8BD
transition_mask_1992.tif                           141,301    E52FD4860CB11F13F87E271AEA1D5711
quicklook_1992.png                                 346,306    26FBD04DA204A3B5362AE0BD135E266A
README.txt                                           3,454    BB5F6D62B893C22DB352EA722C6C2F14

三项检查（2026-12-07）：
- 坐标系：全部 EPSG:32648，与约定一致。
- 字段：12 列完整，80 点，urban/cropland/other = 30/30/20，编号唯一。
- 数值：概率与 margin 均在 [0,1]；transition_mask 为 3 波段 0/1；
  抽样点与 N2 480 样本最小间距 127.279 m（≥100 m）；像元中心与 x/y 偏差 0.000000 m；
  判读点特征值无 NoData。

二、A 侧产物（本目录）
------------------------------------------------
文件名                                            字节数      MD5
as5_worktable_1992_v1_A.csv                         44,044    FE77E42E1FF6695A6B3A231164A2DA35
as5_labels_1992_v1_A.csv                             6,196    C9902E37265D5FB50D6BC17C858E1BDC
as5_interpretation_1992_v1_A.csv                    56,133    822C4426BF108824E39F1688BDE46FB4
as5_stats_by_stratum_1992_v1_A.csv                     654    B51A547ABE44EDA2BD25D6CF3D80D405
as5_stats_class_1992_v1_A.csv                        1,470    5F6B5A628959B2EB07517FABE34089AF
as5_stats_summary_1992_v1_A.json                     7,446    18E8764DB44AB29C695C25A2C5762F32
as5_report_1992_v1_A.md                              7,820    4596EAA85F1353BFDF979A2226FACCE9
as5_L_review_1992_v1_A.csv                           2,493    2AC6AEB6721F84D1775C9DECEE0A79B7
as5_contact_1992_v1_A_p1.png … p9.png              9 张     见文件实际值
as5_overview_1992_v1_A_q1_nw.png … q4_se.png       4 张     见文件实际值
chips/（81 张单点切片）                             81 张    见文件实际值

说明：
- as5_worktable 为判读证据表，不含模型预测，避免判读偏倚；
- as5_labels 为逐点标签与置信度；as5_interpretation 在证据表上合并
  true_label、confidence、basis、note 以及 RF/CNN/ViT 预测；
- 80 点用于统计，1992_0360 仅作附加复核，不进入 80 点分母。

三、代码与测试
------------------------------------------------
文件名                                 字节数    MD5
src/as5/as5_interpret.py                17,935    EE78F085793406EC77C94F55ADDECE4B
src/as5/as5_stats.py                    31,610    2C004EE8686D13EA4E55E1E432D53A6A
tests/test_as5_interpret.py              4,350    9058D61CDCA677BF7B23D98FE94CDAD2
tests/test_as5_stats.py                  4,125    55083BB1EBD8C211A0323A21B8CAA32F

运行：
  python -m src.as5.as5_interpret
  python -m src.as5.as5_stats
  pytest tests/test_as5_interpret.py tests/test_as5_stats.py -q
结果：A-S5 两个测试文件 22 passed；两个模块冒烟退出码 0。
已知环境问题：`pytest tests -q` 在既有 tests/test_s4_diagnose.py::test_diagnose_normal
处触发 Windows 0xc06d007f；最小复现为 `np.cov` 单独调用即崩溃，属 numpy 2.4.6/BLAS
环境问题，与 A-S5 代码无关。建议 N5 前在 lqy_rs 环境复核 numpy/BLAS 安装。

四、判读与统计口径
------------------------------------------------
1. 判读底图：1992 期 Landsat 5 SR 30 m（BLUE、GREEN、RED、NIR、SWIR1、SWIR2）。
2. 每点看 15x15（450 m）假彩色特写与 61x61（1.8 km）SWIR 上下文；
   光谱指数、3x3/5x5 邻域统计与 GLCM 仅作旁证。
3. 置信度 H/M/L：H 明确、M 较可信、L 存疑或混合像元；L 点保留原判并做敏感性分析。
4. 按 stratum 计算模型硬分类与判读真值的一致率，Wilson 95% CI。
5. 加权指标以 B 候选池分层规模为权：urban 147,173、cropland 96,211、other 20,638，
   合计 264,264 像元；CI 为分层 bootstrap 10,000 次（seed=42）。
6. 加权总体只代表过渡带候选池，不代表龙泉驿全区，也不替代整图精度评价。

五、主要结果（详见 as5_report_1992_v1_A.md）
------------------------------------------------
按 stratum 的判读正确率（正确/n，Wilson 95% CI）：
  urban    RF 23/30 0.767 [0.591,0.882]  CNN 16/30 0.533 [0.361,0.698]  ViT 21/30 0.700 [0.521,0.833]
  cropland RF 24/30 0.800 [0.627,0.905]  CNN 29/30 0.967 [0.833,0.994]  ViT 26/30 0.867 [0.703,0.947]
  other    RF 11/20 0.550 [0.342,0.742]  CNN 13/20 0.650 [0.433,0.819]  ViT 13/20 0.650 [0.433,0.819]

过渡带候选池加权指标：
  RF  加权 OA 0.762 [0.654,0.858]；城镇 UA 0.855 [0.688,0.990]；城镇 PA 0.757 [0.577,0.916]
  CNN 加权 OA 0.700 [0.596,0.802]；城镇 UA 0.667 [0.455,0.864]；城镇 PA 0.628 [0.423,0.815]
  ViT 加权 OA 0.757 [0.652,0.857]；城镇 UA 0.750 [0.565,0.917]；城镇 PA 0.808 [0.644,0.943]

与 N3 的 RF 城镇 UA=0.714286 对照：本次 UA 的 95% CI 覆盖 0.714286，
不能在 95% 水平上判定两者存在差异；两者总体定义不同，只作描述性并列。

1992_0360：判读为耕地（置信度 M），不否定 N2 的 AI 辅助耕地标签；
该点在 N3 验证集中真实耕地、RF 预测城镇，属“耕地→城镇”错分，
说明该错分更可能来自 RF 的混合像元光谱混淆，而非标签错误。

2026-12-08 成员A 已完成 17 个 L 点人工抽检：维持 11 点、存疑维持 6 点、改判 0 点；
a_label 与 v1 标签完全一致，因此不发布 labels v2，不重跑统计，报告数字不变。
抽检记录见 as5_L_review_1992_v1_A.csv。

六、限制
------------------------------------------------
1. 本环境无法访问 Google Earth 历史影像；判读仅基于 1992 期 SR 影像与邻域上下文。
2. 判读为 A 侧 AI 辅助初判，17 个 L 点需成员A 逐点抽检后签署方可用于对外报告。
3. 30 m Landsat 5 在村镇—农田过渡带存在混合像元，单点真值本身具有不确定性。
4. 抽样框 stratum 由 CNN/ViT 预测定义，加权结果仅代表过渡带候选池。

七、签署
------------------------------------------------
成员A  贺靖洋  2026-12-08  编制、抽检（待电子签署确认）
成员B  唐磊    待复核

八、依据
------------------------------------------------
第10组. 《数据与接口约定 v3》. 2026. DOCX.

第10组. 《第 6 次小组讨论纪要：N3 签收与 1992 城镇限制》. 2026. MD.

唐磊. 《A-S5 独立核查 · 1992 过渡带抽样框 v1_B》. 2026. TXT.

Wilson, Edwin B. "Probable Inference, the Law of Succession, and Statistical Inference."
*Journal of the American Statistical Association*, vol. 22, no. 158, 1927, pp. 209–212.
