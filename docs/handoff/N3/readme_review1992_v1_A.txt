1992 期城镇/耕地样本复核辅助包说明（ReadMe）
================================================
版本：v1　　负责人：成员A 贺靖洋　　生成日期：2026-12-05
用途：供成员B 评估是否对 1992 期城镇/耕地补点或发布 samples v2
性质：A-S4 v1 交付包的辅助复核文件，不修改已只读的 A-S4 v1 正式包

一、文件清单
------------------------------------------------
文件名                                                  字节数   MD5
result/accuracy/validationPredictions_1992_rf_v1_A.csv  61,921  2ac8cac5ac28868f2f64991a2572c91b
result/accuracy/misclassified_1992_rf_v1_A.csv          11,871  bd3141f8f0cf8e18b6727537e6be5fa7
result/accuracy/errorSummary_1992_rf_v1_A.csv              165  20977a03de7966f4433c0f0d84b4c78a

二、数据来源
------------------------------------------------
模型：result/classify/model_rf_1992_v1_A.joblib
      MD5 4cae953d0b110a0ab3dd7d3fd7fe15b8
样本：data/sample/samples_1992_v1_B.csv（N2 v1，480 点，valid 144）
特征：data/feature/1992_featureStack_v1_A.tif（30 m，14 波段）
划分：严格使用 N2 的 split 字段，未重新划分；验证集 144 点未参与训练或调参。

三、字段说明
------------------------------------------------
validationPredictions_1992_rf_v1_A.csv（144 行）：
  point_id                 样本点编号，可与 review_1992_v1_B.csv 直接连接
  class_code/class_name    真实类别（1 城镇、2 植被、3 耕地、4 水域）
  split                    固定为 valid
  pixel_row/pixel_col      特征堆栈行列号
  x_32648/y_32648          EPSG:32648 坐标（米）
  pred_code/pred_name      RF 预测类别
  prob_1—prob_4            四类概率，列序对应 class_code 1—4
  BLUE—GLCM_VAR            14 维特征实测值，列序与 readme_s3_v1_A.txt 一致
  correct                  1 正确、0 错分
  error_type               correct 或“真实类->预测类”
  urban_cropland_confusion 1 表示真实/预测为城镇—耕地互换，否则 0
  prob_margin              top1 概率减 top2 概率，越小表示模型越犹豫

misclassified_1992_rf_v1_A.csv（26 行）：上述字段的错分子集，按 point_id 排序。
errorSummary_1992_rf_v1_A.csv（7 行）：真实类→预测类的计数汇总。

四、错分概况
------------------------------------------------
验证集 144 点，正确 118、错分 26。
城镇—耕地类对错分 12 点：8 个耕地→城镇、4 个城镇→耕地。
其余错分：耕地→植被 4、植被→耕地 4、植被→城镇 3、城镇→植被 2、水域→城镇 1。
1992 RF 指标：OA=0.819444、Kappa=0.759259；城镇 PA=0.833333、UA=0.714286；
耕地 PA=0.666667、UA=0.750000。

五、建议复核方法
------------------------------------------------
1. 先用 point_id 连接 review_1992_v1_B.csv，核对 final_label、判读备注与 AI 辅助标记，
   判断错分点是否存在标签错误或混合像元。
2. 用 pixel_row/pixel_col 或 x/y 在 1992 期影像与 14 维堆栈上定位，重点看
   urban_cropland_confusion=1 的 12 个点是否位于村镇—农田过渡带、道路边缘或混合像元。
3. 结合 prob_margin 判断模型是否犹豫：margin 小的点更可能是边界或混合像元。
4. 若错分主要来自标签本身，建议修正标签并发 samples v2；若标签正确但光谱重叠，
   建议在城镇/耕地过渡带补充纯净样本点，再发 v2。
5. 本包只提供证据，不预设“必须补点”的结论；是否发 v2 由 B 结合判读与野外/影像证据决定。

六、使用限制
------------------------------------------------
1. 本包基于 A 侧 scikit-learn 1.9.1 训练的 RF 模型；B 侧环境为 scikit-learn 1.7.2，
   joblib 跨版本加载可能报版本不一致或行为差异。建议 B 直接使用本包 CSV，不要强依赖
   joblib 模型；若需复核模型，请在 A 侧 lqy_rs 环境运行 s4_run.py/s4_verify.py。
2. 验证集每类仅 36 点，错分计数存在抽样波动；本包用于定位问题点，不用于重新估计精度。
3. 本包不改变 N2 v1 样本与 A-S4 v1 正式交付物；如需 samples v2，由 B 按 N2 流程发布，
   A 侧再按新版本重跑 S4-4。

七、签署
------------------------------------------------
成员A  贺靖洋  2026-12-05  导出并说明
成员B  唐磊    2026-12-06  接收（电子签署；12 个城镇—耕地混淆点判读结论见
                            docs/handoff/N3/N3-签收_成员B_唐磊_2026-12-06.md）
[补记 2026-12-06] 依 AGENTS.md v6 §五，电子签署即时生效；本文件为 B 侧签收归档副本。

八、依据
------------------------------------------------
第10组. 《数据与接口约定 v3》. 2026. DOCX.

第10组. 《工程实践3总体设计方案》. 2026. DOCX.

Pedregosa, Fabian, et al. "Scikit-learn: Machine Learning in Python."
*Journal of Machine Learning Research*, vol. 12, 2011, pp. 2825–2830.
