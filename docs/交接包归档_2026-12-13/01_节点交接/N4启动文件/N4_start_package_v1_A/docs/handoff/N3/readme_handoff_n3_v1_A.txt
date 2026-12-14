N3 → N4 交接归档清单（ReadMe）
================================================
版本：v1　　负责人：成员A 贺靖洋　　日期：2026-12-07
用途：N3 结束后、N4 开始前，A 向 B 交付的启动包清单与归档说明
依据：`docs/N3-签收_成员B_唐磊_2026-12-06.md`、第 6 次小组讨论纪要、`AGENTS.md` v7、《数据与接口约定 v3》§4.3

一、归档目录内容（docs/handoff/N3/）
------------------------------------------------
文件名                                                  字节数   MD5
readme_s4_v1_A.txt                                      12,504  e2f8bf62409e62717cf2040c6e54d371
readme_review1992_v1_A.txt                               4,735  19285c1d33d3567cbffd89e385011668
N3-签收_成员B_唐磊_2026-12-06.md                         5,072  09b5df0a7e0052e2bc861a2f4433f12b
第6次小组讨论纪要_N3签收与1992城镇限制_2026-12-06.md    4,776  990a6af10a2d60d85d3be22279694673
readme_handoff_n3_v1_A.txt（本文件）                      —      以实际文件为准

说明：归档目录保存签署件与清单；数据、模型、精度表保留在原路径，按本清单交付。

二、N4 启动必须交付给 B 的文件
------------------------------------------------
A. 规则与背景（必交）
  1. AGENTS.md v7
     MD5 d6fb2766a8a2a395a9961d68b27e7079，12,326 字节
  2. docs/N3-签收_成员B_唐磊_2026-12-06.md
     MD5 09b5df0a7e0052e2bc861a2f4433f12b
  3. docs/meetings/第6次小组讨论纪要_N3签收与1992城镇限制_2026-12-06.md
     MD5 990a6af10a2d60d85d3be22279694673
  4. result/classify/readme_s4_v1_A.txt
     MD5 e2f8bf62409e62717cf2040c6e54d371
  5. result/accuracy/readme_review1992_v1_A.txt
     MD5 19285c1d33d3567cbffd89e385011668

B. 数据输入（B 侧已有，需确认版本）
  1. data/feature/1992_featureStack_v1_A.tif
     30 m、14 波段、float32、EPSG:32648、NoData=-9999
     MD5 81f86998395e647745a64e4b8f7335e3，38,419,520 字节
  2. data/feature/2021_featureStack_v1_A.tif
     15 m、14 波段、float32、EPSG:32648、NoData=-9999
     MD5 46ec56536dafca13807089829dde8fc0，154,026,789 字节
  3. data/feature/readme_s3_v1_A.txt
     MD5 a7743aca3969074157f173a2ba8d2dac，7,854 字节
  4. data/sample/samples_1992_v1_B.shp/.dbf/.shx/.prj/.cpg/.csv
  5. data/sample/samples_2021_v1_B.shp/.dbf/.shx/.prj/.cpg/.csv
  6. data/sample/readme_samples_v1_B.txt
     MD5 8668fd71753f7b8692f431ea451c3e2f，16,162 字节
  7. data/sample/review_1992_v1_B.csv（1992 判读背景，N4 可选）

C. N3 基线指标（必交，供 N4/N5 对比）
  1. result/accuracy/accuracyReport_1992_2021_v1_A.csv
     MD5 5a9f1dcb3aa18ade1b8f3e405c40bfb7
  2. result/accuracy/accuracyReport_1992_rf_v1_A.csv
     MD5 c1ebed6633a1bba9a73f7ce2d9f443e4
  3. result/accuracy/accuracyReport_2021_rf_v1_A.csv
     MD5 bbaccb1730d3e6dbfba9dfadbf2e3191
  4. result/accuracy/accuracyReport_2021_xgb_v1_A.csv
     MD5 639d474e4a085b7c8e9bb4090f252a46
  5. result/accuracy/accuracyReport_2021_stack_v1_A.csv
     MD5 64d1e628bfc8f5bad3d7fff5bece2100
  6. result/accuracy/confusionMatrix_1992_rf_v1_A.csv
     MD5 d640bf6e340f29c88166bd1af5843638
  7. result/accuracy/confusionMatrix_2021_rf_v1_A.csv
     MD5 e07550f7898b8b6df3a3f36cb3b576c4
  8. result/accuracy/confusionMatrix_2021_xgb_v1_A.csv
     MD5 e07550f7898b8b6df3a3f36cb3b576c4
  9. result/accuracy/confusionMatrix_2021_stack_v1_A.csv
     MD5 e07550f7898b8b6df3a3f36cb3b576c4
 10. result/accuracy/featureImportance_1992_rf_v1_A.csv
     MD5 7bf9b3e0f4079a5da3ab8d0f74aedf3f
 11. result/accuracy/featureImportance_2021_rf_v1_A.csv
     MD5 1c5c6897489c2b05fa489785a860c69e
 12. result/accuracy/featureImportance_2021_xgb_v1_A.csv
     MD5 2b7159998c4a81d0c28ad7020968a911
 13. result/accuracy/featureImportance_2021_stack_v1_A.csv
     MD5 7d76db855e69a042826c529cd0806d47
 14. result/accuracy/featureImportance_2021_stack_base_v1_A.csv
     MD5 ebc53066a8e0d1cf8269f6c0a31b9c1b
 15. result/accuracy/featureImportance_1992_2021_v1_A.csv
     MD5 cf23b5289a7ed588be13239257e5d424

D. 模型文件（可选，供 N5 对比；有版本兼容提醒）
  1. result/classify/model_rf_1992_v1_A.joblib
     MD5 4cae953d0b110a0ab3dd7d3fd7fe15b8，2,839,073 字节
  2. result/classify/model_rf_2021_v1_A.joblib
     MD5 dab30a942e89ac03dfd321dbcd85e12d，423,920 字节
  3. result/classify/model_xgb_2021_v1_A.joblib
     MD5 7e09b8096328e636f241c253e368c00f，895,087 字节
  4. result/classify/model_stack_2021_v1_A.joblib
     MD5 416716dd233d856f593f9034b892558c，1,343,122 字节
  提醒：A 侧 scikit-learn 1.9.1，B 侧 1.7.2；B 侧不强制加载 joblib，优先使用 C 组 CSV 指标。

E. 1992 复核辅助包（N4 可选，A-S5 必用）
  1. result/accuracy/validationPredictions_1992_rf_v1_A.csv
     MD5 2ac8cac5ac28868f2f64991a2572c91b
  2. result/accuracy/misclassified_1992_rf_v1_A.csv
     MD5 bd3141f8f0cf8e18b6727537e6be5fa7
  3. result/accuracy/errorSummary_1992_rf_v1_A.csv
     MD5 20977a03de7966f4433c0f0d84b4c78a

三、N4 启动口径
------------------------------------------------
1. 输入固定：两期 14 维堆栈 + `samples_{period}_v1_B`；不重新划分，保持 7:3、random_state=42。
2. 波段顺序固定：BLUE、GREEN、RED、NIR、SWIR1、SWIR2、NDVI、NDWI、NDBI、MNDWI、GLCM_CON、GLCM_ENT、GLCM_HOM、GLCM_VAR。
3. 调参只用训练集；验证集只评一次；训练轮次、批量大小、学习率、随机种子必须落盘。
4. CNN 建议 7×7 或 9×9 邻域切片；Transformer 建议 8—16 像元切片、4—6 层编码器；配合类别加权、数据增强与早停。
5. N4 交付物：`model_cnn_2021_v1_B.pt`、`model_vit_2021_v1_B.pt`、`classify_2021_cnn_v1_B.tif`、`classify_2021_vit_v1_B.tif` 与训练记录。
6. 2021 验证集四类完全可分，RF/XGBoost/Stacking 均为 1.0；该值只代表验证集，不得外推为全图精度，N4 结果如实报告。
7. `samples_{period}_v2_B` 为纹理采样对照实验，不混入 N4 当前版本；1992 城镇 UA 限制与 `1992_0360` 属 A-S5 复核，不在 N4 训练中处理。
8. N5 前 A 需提供 2021 精度表与必要预测结果；B 需提供 CNN/ViT 2021 推理结果与训练记录，双方按同栈同划分同种子汇总 `modelCompare`。

四、交付方式
------------------------------------------------
1. 归档目录保存签署件与清单；数据、模型、精度表保留在 `data/` 与 `result/` 原路径。
2. `data/` 与 `*.tif` 被 `.gitignore` 排除，数据不随 git 交付；需共享盘、网盘或压缩包。
3. 当前本地仓库未配置 remote，`N3` tag 仅在 A 侧本地；远程发布待配置后执行 `git push origin main --tags`。
4. 如需，A 可另打包 `N4_start_package_v1_A.zip`（文档、指标、模型；不含 192 MB 特征堆栈）。

五、签署
------------------------------------------------
成员A  贺靖洋  2026-12-07  编制并交付
成员B  唐磊    待确认接收

六、依据
------------------------------------------------
第10组. 《数据与接口约定 v3》. 2026. DOCX.

第10组. 《N3 签收记录（成员B → 成员A）》. 2026. MD.

第10组. 《第 6 次小组讨论纪要》. 2026. MD.
