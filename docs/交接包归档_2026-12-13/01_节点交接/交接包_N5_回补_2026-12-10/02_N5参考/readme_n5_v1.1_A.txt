N5 精度与模型对比交付说明（ReadMe）
================================================
版本：v1.1　　负责人：成员A 贺靖洋　　生成日期：2026-12-10
适用节点：N5 精度与对比　　研究区：成都市龙泉驿区（边界 v1，559.66 km²）
任务编号：暂用 A-N5；最终编号待第 8 次纪要裁定
上位依据：《数据与接口约定 v3》§4.3、§8、§9；《第 7 次小组讨论纪要：N4 签收与 N5 启动》§三；《双成员分工与执行指南 v6》M6；`AGENTS.md` v8 §5—§7

v1.1 说明（2026-12-10）：本版按成员B 复核意见处理 A-1、A-2、A-3、A-4。
A-1 将 §一 补为 17 行并列入 ReadMe 自身；A-2 在报告 v1.1 §九.3 使用成员B 指定措辞；
A-3 补交 14 个文件，列在 §一.1；A-4 附本 ReadMe 与 MD5 清单。v1.1 不改八模型指标，
v1 文件保持只读归档。

一、核心文件清单（17 行）
------------------------------------------------
序号 文件名                                                  字节数      MD5
1    result/accuracy/modelCompare_1992_2021_v1_A.csv            1,508  E4BCB5BCB4C7D8CB10BBDE518B2FE19A
2    result/accuracy/n5_report_v1.1_A.md                       15,230  79F008CED00A7B9A7F9A040CE3E0947C
3    log/A-N5_intake_v1_A.txt                                   5,606  12071DF1C29CAF0777B1AE9133304E7C
4    log/A-N5_metrics_v1_A.txt                                  2,375  1B83F8B0031CC7C9C5B3182CE6E4F77A
5    log/A-N5_compare_v1_A.txt                                  1,746  78712F92EDE76FE53BD7C9A121E6AB89
6    log/A-N5_verify_v1_A.txt                                   2,117  06655F6462FE657FDB1AF794A76B2280
7    src/n5/n5_intake.py                                       16,872  32731C70C6C46B7E7E4C50BC5FB82F66
8    src/n5/n5_metrics.py                                      11,829  BD9F651B6A9EA98ADB495BF6308040D7
9    src/n5/n5_compare.py                                       7,177  C63B17B4E524076AB1393807625AA315
10   src/n5/n5_verify.py                                        8,346  43F0ACADE79C68CF3EB9B0ECF203CDC2
11   tests/test_n5_intake.py                                    8,161  880EDF361D0577A0BB22642E3675DDC5
12   tests/test_n5_metrics.py                                   6,746  8B7330BB07EF347374FBAA0EC9718093
13   tests/test_n5_compare.py                                   6,729  B0300C6064379D600E70A9B12767BE6A
14   tests/test_n5_verify.py                                    5,262  A5400F28394FCDB3A6D31BD29FB23934
15   progress/guidance/A-N5-guidance.md                        11,207  289D8AC1B176869A65702E8EB93CD2E2
16   progress/A-N5_params_v1_A.md                               6,243  DAF181099EB6FD4F6F70B68617836151
17   result/accuracy/readme_n5_v1.1_A.txt                          —   见复核包清单_MD5_N5_v1.1_A.txt

说明：第 17 行是 ReadMe 自身。文件无法在自身内部写入自己的最终 MD5，因此该行写
“见复核包清单”；`docs/handoff/N5/复核包清单_MD5_N5_v1.1_A.txt` 登记本 ReadMe
v1.1 的真实字节数与 MD5。其余 16 行的 MD5 均为文件自身最终值。

一.1 复核补交文件（14 行，A-3）
------------------------------------------------
序号 文件名                                                  字节数      MD5
1    src/n5/s4_dataset.py                                      11,185  17581209D407B386289713BAA19FA00B
2    src/n5/s4_models.py                                       11,409  242E30068B60640EF75A06DDB91F28C1
3    result/classify/model_rf_1992_v1_A.joblib              2,839,073  4CAE953D0B110A0AB3DD7D3FD7FE15B8
4    result/classify/model_rf_2021_v1_A.joblib                423,920  DAB30A942E89AC03DFD321DBCD85E12D
5    result/classify/model_xgb_2021_v1_A.joblib               895,087  7E09B8096328E636F241C253E368C00F
6    result/classify/model_stack_2021_v1_A.joblib           1,343,122  416716DD233D856F593F9034B892558C
7    result/accuracy/confusionMatrix_1992_rf_v1_A.csv             135  D640BF6E340F29C88166BD1AF5843638
8    result/accuracy/confusionMatrix_2021_rf_v1_A.csv             135  E07550F7898B8B6DF3A3F36CB3B576C4
9    result/accuracy/confusionMatrix_2021_xgb_v1_A.csv            135  E07550F7898B8B6DF3A3F36CB3B576C4
10   result/accuracy/confusionMatrix_2021_stack_v1_A.csv          135  E07550F7898B8B6DF3A3F36CB3B576C4
11   result/accuracy/validationPredictions_1992_rf_v1.1_A.csv  11,818  F7E197961CCDDFEED5F152610755580B
12   result/accuracy/validationPredictions_2021_rf_v1.1_A.csv   6,536  AACA278FB8A81BCFED27CD9C03895C8F
13   result/accuracy/validationPredictions_2021_xgb_v1.1_A.csv  9,509  C1F2AE97296682839AFA91570685365B
14   result/accuracy/validationPredictions_2021_stack_v1.1_A.csv 14,313 A8BB189B7D65C76CB37FF4632DD5D9CD

说明：第 1—2 行是从 src/models/ 复制的源码副本，原文件未移动、未修改；第 3—6 行是
成员A 原有 joblib 模型；第 7—10 行是成员A 原有混淆矩阵；第 11—14 行是本次生成的
v1.1 逐点预测，四份均为 144 行、四类各 36 点，字段为
point_id,class_code,pred_code,prob_1,prob_2,prob_3,prob_4,correct。
四份预测由 joblib 模型推理生成，未重训；1992 v1 逐点预测原件保持只读归档。

二、输入与版本
------------------------------------------------
特征堆栈：data/feature/1992_featureStack_v1_A.tif（30 m，14 波段）
          data/feature/2021_featureStack_v1_A.tif（15 m，14 波段）
          1992 MD5：81f86998395e647745a64e4b8f7335e3
          2021 MD5：46ec56536dafca13807089829dde8fc0
样本：data/sample/samples_1992_v1_B.csv、samples_2021_v1_B.csv
      每期 480 点，train 336 / valid 144，四类各 84/36，random_state=42
      1992 MD5：f695599616b69150d0544bd76f57f5a9
      2021 MD5：ff6b70bce81349fc5d2aba8b2fd2b1f0
成员B 深度学习模型：result/classify/model_{cnn,vit}_{1992,2021}_v2_B.pt
成员B 精度表与逐点预测：result/accuracy/*_v2_B.csv、log/N4_v2/{model}_{period}/predictions.csv
A-S5 报告：result/as5/as5_report_1992_v1_A.md，MD5 4596eaa85f1353bfdf979a2226facce9

三、评测口径与字段规则
------------------------------------------------
1. 验证集每期 144 点，四类各 36 点；样本按 class_code 分层 7:3，random_state=42。
2. OA 为混淆矩阵对角线和除以 144；Kappa 按行和、列和扣除随机一致；PA 为 recall
   （行方向）；UA 为 precision（列方向）；F1 为 PA 与 UA 的调和平均；F1_macro
   为四类 F1 的算术平均。
3. 达标线为 OA > 75% 且 Kappa > 0.70；目标线为 OA ≥ 80% 且 Kappa ≥ 0.75。
4. 成员A 树模型由 joblib 重新推理，不重训；成员B 深度模型使用 v2_B 指标与
   predictions.csv，官方 valid 只在载入最佳权重后评价一次。
5. modelCompare 共 8 行、22 列：第 7 次纪要要求的 21 个必备字段 + standard
   分档列。standard 取 target / threshold / fail。
6. 指标保留 6 位小数；交叉复核容差 1e-6。成员B 精度表本身为 6 位小数，复算最大
   差 4.815e-07 属舍入，不构成不一致。
7. 成员A 树模型的 n_params 为节点数：RF/XGBoost 为各树节点数之和，Stacking 为
   RF 与 XGBoost 节点数之和加 SVM 支持向量数与元学习器系数个数；成员B 为 Torch
   参数量。两类数值不是同一口径，不能直接比较。
8. 成员A 训练日志未记录完整起始时间，train_time_sec 记 NA，不编造；成员B 三项
   从 metrics.json 读取。

四、复现命令
------------------------------------------------
环境：lqy_rs（Python 3.11.18；numpy 2.4.6；pandas 3.1.0；scikit-learn 1.9.1；
      XGBoost 3.2.0；joblib 1.6.0；rasterio 1.4.4）

输入接收：
  conda run -n lqy_rs python src/n5/n5_intake.py
八模型指标：
  conda run -n lqy_rs python src/n5/n5_metrics.py
八行对比表：
  conda run -n lqy_rs python src/n5/n5_compare.py
交叉复核：
  conda run -n lqy_rs python src/n5/n5_verify.py
测试：
  conda run -n lqy_rs python -m pytest tests/test_n5_intake.py tests/test_n5_metrics.py \
      tests/test_n5_compare.py tests/test_n5_verify.py -v

说明：四份 v1.1 逐点预测由 n5_metrics.load_period_valid 与 joblib predict_proba
生成，未重训；复核包不含 data/ 与完整 result/，B 侧可在项目主目录复跑完整管线。

五、结果摘要
------------------------------------------------
期次 模型      OA       Kappa    F1_macro  分档
1992 RF        0.819444 0.759259 0.819483  target
1992 CNN       0.666667 0.555556 0.648381  fail
1992 ViT       0.673611 0.564815 0.676685  fail
2021 RF        1.000000 1.000000 1.000000  target
2021 XGBoost   1.000000 1.000000 1.000000  target
2021 Stacking  1.000000 1.000000 1.000000  target
2021 CNN       0.951389 0.935185 0.951174  target
2021 ViT       0.986111 0.981481 0.986100  target

分档统计：target 6、fail 2。2021 期五模型全部达到目标线；1992 期 RF 达到目标线
并作为主结果，CNN 与 ViT 未达达标线，仅作对比。

六、已知限制
------------------------------------------------
1. 验证集每类仅 36 点，指标存在抽样波动；本轮未做重复划分或多重验证。
2. 样本存在空间自相关可能；N2 已用最小间距约束缓解，验证集指标仍可能偏乐观。
3. 2021 验证集四类完全可分，成员A 三模型满分不能外推为全图精度；报告与答辩不得
   把 1.000000 写成全区精度。
4. 1992 期 30 m 分辨率与城镇—耕地光谱重叠是深度模型未达达标线的主要原因；
   A-S5 的 80 点过渡带核查提供独立旁证。
5. 成员B v1_B 指标采用“验证集早停选最佳 epoch”口径，已被 v2_B 的训练集内部验证
   早停口径取代；v1_B 仅作历史记录，不进入本次对比。
6. 2021 分类栅格 v2 已剔除 10,794 个边界内特征 NoData 像元，有效像元为 2,476,591；
   N6 统计必须继续使用特征有效掩膜。
7. 成员A 树模型 n_params 为节点数、train_time_sec 为 NA，不与成员B 的 Torch 参数
   量或训练耗时直接比较。
8. N5 不含整图分类栅格；成员A 的 RF 两期分类图尚未生成，N6 变化检测前需另行完成。

七、复核门槛与签署
------------------------------------------------
成员B 的四项签收门槛及本包对应证据：
  1. pytest 无桩可收集：解压后直接运行 pytest tests -q；四份测试使用合成数据，
     不依赖 data/ 或 result/，预期 32 项通过。
  2. 8 模型复算差 ≤1e-6：n5_verify.py 日志记录最大差 4.815e-07（B 表 6 位小数
     舍入），A 侧为 0—1.11e-16。
  3. 混淆矩阵逐元素一致：n5_verify.py 断言 8 份矩阵逐元素差为 0，合计 144。
  4. MD5 全过：本 ReadMe §一、§一.1 与复核包清单逐文件核对。

三项接收检查：
  1. 字段检查：modelCompare 8 行、22 列；报告 11 节；ReadMe §一 17 行、§一.1 14 行。
  2. 数值检查：n_valid=144；OA/Kappa/PA/UA/F1 合法；混淆矩阵合计 144。
  3. MD5 检查：17 个核心文件、14 个补交文件与包内全部文件逐项一致。

日期说明：成员B 建议 2026-12-12 前提交；该日期为请求建议，不构成成员A 的承诺。

签署（电子签署）：
  成员A  贺靖洋  2026-12-10  交付
  成员B  唐磊    待签

八、依据
------------------------------------------------
第10组. 《数据与接口约定 v3》. 2026. 内部文档（DOCX）.

第10组. 《第7次小组讨论纪要：N4签收与N5启动》. 2026. 内部文档（MD）.

第10组. 《工程实践III-任务3-双成员分工与执行指南 v6》. 2026. 内部文档（DOCX）.

贺靖洋. 《A-S4 树模型交付说明（ReadMe）v1》. 2026. 内部文档（TXT）.

贺靖洋. 《A-S5 独立核查报告》. 2026. 内部文档（MD）.

唐磊. 《N4 深度学习模型交付说明（CNN / ViT）n4_v2.1_B》. 2026. 内部文档（TXT）.

唐磊. 《N5 复核反馈》. 2026. 协作平台消息.

九、变更记录
------------------------------------------------
v1    2026-12-10  首次交付：八行 modelCompare、N5 报告、四份日志、四个代码模块、
                  四个测试文件；含输入 MD5、口径、复现命令、结果摘要与签署栏。
v1.1  2026-12-10  按成员B 复核意见：A-1 §一 补为 17 行并列入 ReadMe；A-2 报告
                  §九.3 改为“ReadMe 与交付包已随 v1 提供，B 复核与电子签署待完成”；
                  A-3 补交 14 个文件；A-4 附 v1.1 ReadMe 与 MD5 清单。八模型指标
                  未变，v1 文件保持只读归档。
