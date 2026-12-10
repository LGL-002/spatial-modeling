A-S4 树模型交付说明（ReadMe）
================================================
版本：v1　　负责人：成员A 贺靖洋　　生成日期：2026-12-05
适用节点：N3　　研究区：成都市龙泉驿区（边界 v1，559.66 km²）
上位依据：《数据与接口约定 v3》§4.3、§6、§7、§8；《总体设计方案 r3》§4.2；《双成员分工与执行指南 v6》§6.2

一、文件清单
------------------------------------------------
文件名                                                  字节数      MD5
result/classify/model_rf_1992_v1_A.joblib              2,839,073  4cae953d0b110a0ab3dd7d3fd7fe15b8
result/classify/model_rf_2021_v1_A.joblib                423,920  dab30a942e89ac03dfd321dbcd85e12d
result/classify/model_xgb_2021_v1_A.joblib               895,087  7e09b8096328e636f241c253e368c00f
result/classify/model_stack_2021_v1_A.joblib           1,343,122  416716dd233d856f593f9034b892558c

result/accuracy/accuracyReport_1992_2021_v1_A.csv           680  5a9f1dcb3aa18ade1b8f3e405c40bfb7
result/accuracy/accuracyReport_1992_rf_v1_A.csv             421  c1ebed6633a1bba9a73f7ce2d9f443e4
result/accuracy/accuracyReport_2021_rf_v1_A.csv             225  bbaccb1730d3e6dbfba9dfadbf2e3191
result/accuracy/accuracyReport_2021_xgb_v1_A.csv            226  639d474e4a085b7c8e9bb4090f252a46
result/accuracy/accuracyReport_2021_stack_v1_A.csv          228  64d1e628bfc8f5bad3d7fff5bece2100

result/accuracy/confusionMatrix_1992_rf_v1_A.csv            135  d640bf6e340f29c88166bd1af5843638
result/accuracy/confusionMatrix_2021_rf_v1_A.csv            135  e07550f7898b8b6df3a3f36cb3b576c4
result/accuracy/confusionMatrix_2021_xgb_v1_A.csv           135  e07550f7898b8b6df3a3f36cb3b576c4
result/accuracy/confusionMatrix_2021_stack_v1_A.csv         135  e07550f7898b8b6df3a3f36cb3b576c4

result/accuracy/featureImportance_1992_rf_v1_A.csv          537  7bf9b3e0f4079a5da3ab8d0f74aedf3f
result/accuracy/featureImportance_2021_rf_v1_A.csv          545  1c5c6897489c2b05fa489785a860c69e
result/accuracy/featureImportance_2021_xgb_v1_A.csv         348  2b7159998c4a81d0c28ad7020968a911
result/accuracy/featureImportance_2021_stack_v1_A.csv       603  7d76db855e69a042826c529cd0806d47
result/accuracy/featureImportance_2021_stack_base_v1_A.csv 1,082  ebc53066a8e0d1cf8269f6c0a31b9c1b
result/accuracy/featureImportance_1992_2021_v1_A.csv      4,300  cf23b5289a7ed588be13239257e5d424

说明：2021 期三组模型混淆矩阵完全相同，故三者 MD5 一致；差异体现在模型文件与重要性表。

二、输入数据
------------------------------------------------
样本：data/sample/samples_1992_v1_B.csv、samples_2021_v1_B.csv
特征：data/feature/1992_featureStack_v1_A.tif（30 m，14 波段）
      data/feature/2021_featureStack_v1_A.tif（15 m，14 波段）
波段顺序：BLUE、GREEN、RED、NIR、SWIR1、SWIR2、NDVI、NDWI、NDBI、MNDWI、
          GLCM_CON、GLCM_ENT、GLCM_HOM、GLCM_VAR
每期 480 点，train 336、valid 144，四类各 84/36；抽样点 NoData=0，NaN/Inf=0；
像元中心与 sample x/y 最大偏差 0.000000 m。样本划分沿用 N2 的 split 字段，未重新划分。

三、模型范围与最优参数
------------------------------------------------
期次 模型     最优参数
1992 RF       n_estimators=300, max_depth=10, min_samples_leaf=1
2021 RF       n_estimators=300, max_depth=None, min_samples_leaf=1
2021 XGBoost  n_estimators=300, learning_rate=0.05, max_depth=3, subsample=0.8
2021 Stacking RF(n_estimators=300, max_depth=None, min_samples_leaf=1)
              + XGBoost(n_estimators=300, learning_rate=0.05, max_depth=3, subsample=0.8)
              + SVM(StandardScaler + SVC(rbf, C=1.0, gamma='scale', probability=True))
              → LogisticRegression(C=1.0, max_iter=2000)

固定项：random_state=42，n_jobs=1；XGBoost objective='multi:softprob'、num_class=4、
eval_metric='mlogloss'；Stacking 内部 CV 为 StratifiedKFold(5, shuffle=True,
random_state=42)、stack_method='predict_proba'。

四、训练与评估协议
------------------------------------------------
1. 调参仅在训练集 336 点上做 StratifiedKFold(5, shuffle=True, random_state=42)，
   评分 f1_macro；RF 12 组、XGBoost 16 组预登记网格。
2. 验证集 144 点只做最终一次评估，未参与调参、早停或特征选择。
3. RF 1992 训练集 CV f1_macro=0.788797；RF 2021 CV=1.000000；
   XGBoost 2021 CV=0.991174。Stacking 不再单独调参，直接使用 RF/XGB 最优参数。
4. 混淆矩阵按约定 §8：行为真实、列为预测，行列 0—4，末行末列合计；
   本验证集无 class 0 样本，故 0 行 0 列全为 0。

五、验证集指标
------------------------------------------------
期次 模型   n_valid  OA       Kappa    F1_macro
1992 RF     144      0.819444 0.759259 0.819483
2021 RF     144      1.000000 1.000000 1.000000
2021 XGBoost 144     1.000000 1.000000 1.000000
2021 Stacking 144    1.000000 1.000000 1.000000

期次 模型   PA_1     UA_1     PA_2     UA_2     PA_3     UA_3     PA_4     UA_4
1992 RF     0.833333 0.714286 0.805556 0.828571 0.666667 0.750000 0.972222 1.000000
2021 RF     1.000000 1.000000 1.000000 1.000000 1.000000 1.000000 1.000000 1.000000
2021 XGBoost 1.000000 1.000000 1.000000 1.000000 1.000000 1.000000 1.000000 1.000000
2021 Stacking 1.000000 1.000000 1.000000 1.000000 1.000000 1.000000 1.000000 1.000000

类别编码：1 城镇用地，2 植被，3 耕地，4 水域。
1992 RF 达到目标线（OA≥80%、Kappa≥0.75）；2021 三组模型验证集均为满分。

六、1992 RF 混淆矩阵
------------------------------------------------
true\pred   0   1   2   3   4  total
0           0   0   0   0   0      0
1           0  30   2   4   0     36
2           0   3  29   4   0     36
3           0   8   4  24   0     36
4           0   1   0   0  35     36
total       0  42  35  32  35    144

主要误差：8 个耕地验证点被判为城镇，4 个城镇点被判为耕地；城镇 UA=30/42=0.714286，
耕地 PA=24/36=0.666667。植被与水域的误差较小。

七、特征重要性摘要
------------------------------------------------
1992 RF（impurity，14 维合计 1）：
  MNDWI 0.1217、NDWI 0.1013、SWIR2 0.1000、BLUE 0.0919、GREEN 0.0850、
  SWIR1 0.0844、RED 0.0834、NDBI 0.0776、NDVI 0.0774、NIR 0.0668；
  GLCM_CON 0.0302、GLCM_VAR 0.0282、GLCM_HOM 0.0262、GLCM_ENT 0.0260。

2021 RF（impurity，14 维合计 1）：
  NDWI 0.1455、SWIR2 0.1422、MNDWI 0.1236、NDVI 0.1138、SWIR1 0.1093、
  RED 0.1078、GREEN 0.0804、BLUE 0.0755、NIR 0.0623、NDBI 0.0350；
  GLCM_ENT 0.0020、GLCM_HOM 0.0019、GLCM_VAR 0.0004、GLCM_CON 0.0002。

2021 XGBoost（gain，14 维合计 1）：
  SWIR2 0.1896、NDWI 0.1857、GREEN 0.1539、MNDWI 0.1404、NDVI 0.1248、
  BLUE 0.0858、RED 0.0766、SWIR1 0.0366、NDBI 0.0036、NIR 0.0028；
  GLCM_HOM 0.00008、GLCM_CON 0.00001、GLCM_ENT 与 GLCM_VAR 为 0。

2021 Stacking（验证集置换重要性，20 次重复，f1_macro）：
  NDVI 0.00935±0.00665、RED 0.00486±0.00387、NDWI 0.00452±0.00331、
  MNDWI 0.00346±0.00557、GREEN 0.00104±0.00248；其余 9 维均值为 0。
  基学习器重要性：XGBoost 前五为 SWIR2、NDWI、GREEN、MNDWI、NDVI；
  RF 前五为 NDWI、SWIR2、MNDWI、NDVI、SWIR1。

解读：1992 期 MNDWI、NDWI、SWIR2 贡献最高，GLCM 四项合计约 0.11；2021 期
光谱与指数特征占主导，GLCM 贡献接近 0。Stacking 置换重要性出现较多 0，是因为
2021 验证集完全可分且特征高度冗余，置换单个特征不改变预测；此时应结合基学习器
重要性阅读，不能把 0 直接解释为“该特征无用”。

八、1992 城镇类专项结论
------------------------------------------------
N2 关注项在训练集复现：城镇类 NDVI 中位 0.5082，NDBI 全部为负，NDBI>0 占比 0%。
RF 1992 验证结果：城镇 PA=0.833333、UA=0.714286；耕地 PA=0.666667、UA=0.750000。
城镇 UA 低于 75% 目标线，主要来源是城镇与耕地互相错分（8 个耕地→城镇、4 个城镇→耕地）。

结论：1992 期城镇—耕地光谱混淆确实存在，但未导致整体精度失守；OA 81.94%、Kappa 0.7593
仍达到目标线。建议成员B 评估是否对 1992 期城镇与耕地补点或发布 samples v2；
本 ReadMe 与模型仍基于 N2 v1 样本，未改动任何 N2 原件。若 B 发布 v2，A 侧按新版本重跑
S4-4 并发布模型 v2，不覆盖本版。

九、已知限制
------------------------------------------------
1. 1992 期城镇 UA=71.4%、耕地 PA=66.7%，城镇—耕地边界仍是主要误差源；整体精度达标，
   但分类图在村镇—农田过渡带可能出现城镇高估。
2. 2021 期验证集四类完全可分，三组模型 OA 均为 1.0；训练集 JM 距离接近 √2，说明样本
   纯度高、类间分离强。该结果不能外推为全图分类精度，需在 A-S5 的整图分类与独立
   核查中检验；报告不得把验证集 1.0 写成全区精度。
3. Stacking 置换重要性在完全可分验证集上出现大量 0，解释力有限；已同时提供基学习器
   重要性，二者需并列阅读。
4. 验证集每类仅 36 点，指标存在抽样波动；本轮未做重复划分或多重验证，结论按单次
   7:3 划分报告。
5. 2021 期 GLCM 有效分辨率仍为 30 m（A-S3 约定），模型未区分 15 m 光谱与 30 m 纹理的
   分辨率差异。
6. 样本存在空间自相关可能，N2 已用最小间距约束缓解，但验证集指标仍可能偏乐观。

十、复现方式
------------------------------------------------
环境：lqy_rs（Python 3.11.18；scikit-learn 1.9.1；XGBoost 3.2.0；joblib 1.6.0；
rasterio 1.4.4；pandas 3.1.0；numpy 2.4.6）。

训练与输出：
  conda run -n lqy_rs python src/models/s4_run.py
复核：
  conda run -n lqy_rs python src/models/s4_verify.py
测试：
  conda run -n lqy_rs python -m pytest tests -v --basetemp=log/pytest_tmp
冒烟：
  conda run -n lqy_rs python src/models/s4_dataset.py
  conda run -n lqy_rs python src/models/s4_diagnose.py
  conda run -n lqy_rs python src/models/s4_models.py

注意：本 ReadMe 与模型、精度表交付后设为只读；复现请先复制到新目录或解除只读，
修改须发布 v2 并记录原因与影响范围。

模型加载与类别映射：
  import joblib
  model = joblib.load("result/classify/model_rf_2021_v1_A.joblib")
  model.class_codes_   # [1, 2, 3, 4]
  model.band_names_    # 14 维顺序
  proba = model.predict_proba(X)   # 列 0—3 依次对应 class_codes_ 的 1—4
  pred_code = model.predict(X) + 1 # 模型内部使用 0—3 编码

十一、交接状态
------------------------------------------------
交付内容：4 个 joblib 模型、4 份单模型精度表、1 份精度汇总、4 份混淆矩阵、
          6 份重要性表（含 Stacking 置换与基学习器）、本 ReadMe。
接收检查（建议成员B 执行）：
  1. joblib.load 成功，class_codes_=[1,2,3,4]，band_names_ 为 14 维锁定顺序；
  2. predict_proba 形状 (n,4)，每行概率和与 1 的偏差不超过 1e-6；
  3. 运行 s4_verify.py，验证集 OA/Kappa/PA/UA 与精度表逐项一致，MD5 与第一节一致。
签署（电子签署）：
  成员A  贺靖洋  2026-12-05  交付
  成员B  唐磊    2026-12-06  接收（签收结论：有条件接收；1992 城镇 UA=71.4% 记为已知限制，
                              不补点、不修改 N2 v1 验证点；后续按 A-S5 独立核查，详见
                              docs/handoff/N3/N3-签收_成员B_唐磊_2026-12-06.md）
[补记 2026-12-06] 依 AGENTS.md v6 §五，电子签署即时生效。本文件为 B 侧签收归档副本，
A 侧原件不改；如需修改须发布 v2 并记录原因与影响范围。

十二、依据
------------------------------------------------
第10组. 《数据与接口约定 v3》. 2026. DOCX.

第10组. 《工程实践3总体设计方案》. 2026. DOCX.

Chen, Tianqi, and Carlos Guestrin. "XGBoost: A Scalable Tree Boosting System."
*Proceedings of the 22nd ACM SIGKDD International Conference on Knowledge Discovery
and Data Mining*, ACM, 2016, pp. 785–794.

Pedregosa, Fabian, et al. "Scikit-learn: Machine Learning in Python."
*Journal of Machine Learning Research*, vol. 12, 2011, pp. 2825–2830.

scikit-learn developers. "sklearn.ensemble.StackingClassifier." *scikit-learn*,
https://scikit-learn.org/stable/modules/generated/sklearn.ensemble.StackingClassifier.html.
Accessed 5 Dec. 2026.

scikit-learn developers. "sklearn.inspection.permutation_importance." *scikit-learn*,
https://scikit-learn.org/stable/modules/generated/sklearn.inspection.permutation_importance.html.
Accessed 5 Dec. 2026.

变更记录
v1  2026-12-05  首次交付：RF 两期、XGBoost 2021、Stacking 2021；含验证指标、
                混淆矩阵、三类重要性、1992 城镇专项与已知限制
