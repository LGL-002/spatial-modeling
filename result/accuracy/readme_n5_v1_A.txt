N5 精度与模型对比交付说明（ReadMe）
================================================
版本：v1　　负责人：成员A 贺靖洋　　生成日期：2026-12-10
适用节点：N5 精度与对比　　研究区：成都市龙泉驿区（边界 v1，559.66 km²）
任务编号：暂用 A-N5；最终编号待第 8 次纪要裁定
上位依据：《数据与接口约定 v3》§4.3、§8、§9；《第 7 次小组讨论纪要：N4 签收与 N5 启动》§三；《双成员分工与执行指南 v6》M6；`AGENTS.md` v8 §5—§7

一、文件清单
------------------------------------------------
文件名                                                  字节数      MD5
result/accuracy/modelCompare_1992_2021_v1_A.csv            1,508  E4BCB5BCB4C7D8CB10BBDE518B2FE19A
result/accuracy/n5_report_v1_A.md                         14,669  F2513032256C5CAF14F8FE9E230F13B5
log/A-N5_intake_v1_A.txt                                   5,606  12071DF1C29CAF0777B1AE9133304E7C
log/A-N5_metrics_v1_A.txt                                  2,375  1B83F8B0031CC7C9C5B3182CE6E4F77A
log/A-N5_compare_v1_A.txt                                  1,746  78712F92EDE76FE53BD7C9A121E6AB89
log/A-N5_verify_v1_A.txt                                   2,117  06655F6462FE657FDB1AF794A76B2280
src/n5/n5_intake.py                                       16,872  32731C70C6C46B7E7E4C50BC5FB82F66
src/n5/n5_metrics.py                                      11,829  BD9F651B6A9EA98ADB495BF6308040D7
src/n5/n5_compare.py                                       7,177  C63B17B4E524076AB1393807625AA315
src/n5/n5_verify.py                                        8,346  43F0ACADE79C68CF3EB9B0ECF203CDC2
tests/test_n5_intake.py                                    8,161  880EDF361D0577A0BB22642E3675DDC5
tests/test_n5_metrics.py                                   6,746  8B7330BB07EF347374FBAA0EC9718093
tests/test_n5_compare.py                                   6,729  B0300C6064379D600E70A9B12767BE6A
tests/test_n5_verify.py                                    5,262  A5400F28394FCDB3A6D31BD29FB23934
progress/guidance/A-N5-guidance.md                        11,207  289D8AC1B176869A65702E8EB93CD2E2
progress/A-N5_params_v1_A.md                               6,243  DAF181099EB6FD4F6F70B68617836151

说明：本 ReadMe、`docs/N5-交接_成员A_贺靖洋_2026-12-10.md` 与
`docs/handoff/N5/交付清单_MD5_N5_v1_A.txt` 的 MD5 见交接记录与交付清单，不在上表重复。

二、输入与版本
------------------------------------------------
特征堆栈：data/feature/1992_featureStack_v1_A.tif（30 m，14 波段）
          data/feature/2021_featureStack_v1_A.tif（15 m，14 波段）
          波段顺序：BLUE、GREEN、RED、NIR、SWIR1、SWIR2、NDVI、NDWI、NDBI、MNDWI、
          GLCM_CON、GLCM_ENT、GLCM_HOM、GLCM_VAR
          1992 MD5：81f86998395e647745a64e4b8f7335e3
          2021 MD5：46ec56536dafca13807089829dde8fc0
样本：data/sample/samples_1992_v1_B.csv、samples_2021_v1_B.csv
      每期 480 点，train 336 / valid 144，四类各 84/36，random_state=42
      1992 MD5：f695599616b69150d0544bd76f57f5a9
      2021 MD5：ff6b70bce81349fc5d2aba8b2fd2b1f0
成员A 模型：result/classify/model_{rf_1992,rf_2021,xgb_2021,stack_2021}_v1_A.joblib
            MD5 与 readme_s4_v1_A.txt 登记一致
成员A 精度表：result/accuracy/accuracyReport_{1992_rf,2021_rf,2021_xgb,2021_stack}_v1_A.csv
成员B 模型与栅格：result/classify/model_{cnn,vit}_{1992,2021}_v2_B.pt、
                  classify_{period}_{model}_v2_B.tif
成员B 精度表与预测：result/accuracy/accuracyReport_{period}_{model}_v2_B.csv、
                    confusionMatrix_{period}_{model}_v2_B.csv、
                    log/N4_v2/{model}_{period}/predictions.csv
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
  python tests/test_n5_intake.py
  python tests/test_n5_metrics.py
  python tests/test_n5_compare.py
  python tests/test_n5_verify.py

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

七、交接检查与签署
------------------------------------------------
接收方三项检查（本节点无新增栅格，坐标系/波段/NoData 检查不适用；以表格与报告
检查替代）：
  1. 字段检查：modelCompare 为 8 行、22 列，21 个必备字段 + standard；报告 11 节。
  2. 数值检查：n_valid=144；OA/Kappa/PA/UA/F1 在合法范围；混淆矩阵合计 144。
  3. MD5 检查：上表逐文件与 docs/handoff/N5/交付清单_MD5_N5_v1_A.txt 一致。
三项通过后由成员B 电子签署；签署前本 ReadMe 与报告不得对外引用。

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

九、变更记录
------------------------------------------------
v1  2026-12-10  首次交付：八行 modelCompare、N5 报告、输入接收/指标/对比/复核
                 四份日志、四个代码模块与四个测试文件；含输入 MD5、口径、复现
                 命令、结果摘要、已知限制与签署栏。
