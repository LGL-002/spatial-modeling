N4 深度学习模型交付说明（CNN / ViT）
================================================
版本：n4_v1_B（2026-12-07 最终重跑版）
负责人：成员B（唐磊）
交付日期：2026-12-07
上游输入：N1 特征堆栈 v1_A + N2 样本 samples_{period}_v1_B
下游节点：N5（与 A 侧 RF / XGBoost / Stacking 合并五模型对比）

命名口径说明（2026-12-07 裁定）：
  依据 N3→N4 交接 ReadMe §三.5（A 侧已签署交付件，优先级高于演示步骤文档），
  本版本交付物统一采用规范名：
    - 模型名对外为 cnn / vit；transformer 仅作代码内别名（→ 归一化为 vit）。
    - 权重：      model_{model}_{period}_v1_B.pt
    - 分类栅格：  classify_{period}_{model}_v1_B.tif      （无 _model_ 中缀）
    - 精度 CSV：  {confusionMatrix,accuracyReport}_{period}_{model}_v1_B.csv
  旧的 model_transformer_* / classify_*_model_transformer_* 产物已清理，不再交付。

一、交付物清单（文件本体 + 字节数 + MD5）
------------------------------------------------
result/classify/model_cnn_1992_v1_B.pt        161,141  be85f1a2541d6c5da36167e15c8e8fa1
result/classify/model_cnn_2021_v1_B.pt        161,141  068aee6c9b1e9e90bce8b2704f4e49f3
result/classify/model_vit_1992_v1_B.pt        593,507  3b918405fbba68ab3f5cdc6abbf44d2f
result/classify/model_vit_2021_v1_B.pt        593,507  b19676dd62a240cace3104f8e39f4de7

result/classify/classify_1992_cnn_v1_B.tif     53,046  860dcf3ccc8277145bec17f1a384e019
result/classify/classify_1992_vit_v1_B.tif     58,899  db0f1d5c885058b8481c4834203f650c
result/classify/classify_2021_cnn_v1_B.tif    159,916  d56d39421f5643bda0404c1733790411
result/classify/classify_2021_vit_v1_B.tif    220,084  54baaa4420bf60306ac56cb6f47cfa6a

result/accuracy/accuracyReport_1992_cnn_v1_B.csv    252  1a65966732f46194c666c150496099ca
result/accuracy/accuracyReport_1992_vit_v1_B.csv    252  3a05d773c47883616bae517eec4b2c7a
result/accuracy/accuracyReport_2021_cnn_v1_B.csv    252  e51efdb90cc9bb06814533f7d45330fc
result/accuracy/accuracyReport_2021_vit_v1_B.csv    252  03382d310cadbacb7496def7ea9ea1fb
result/accuracy/confusionMatrix_1992_cnn_v1_B.csv   140  f1b3c1bffd9e40286b68c29f7e8d1077
result/accuracy/confusionMatrix_1992_vit_v1_B.csv   139  8b76b54751f9ba64298a489e8955a366
result/accuracy/confusionMatrix_2021_cnn_v1_B.csv   138  fd3857668199318092b8721544120871
result/accuracy/confusionMatrix_2021_vit_v1_B.csv   138  233078bdc7ea126bf1c8a80596dc452e
result/accuracy/modelCompare_N4_v1_B.csv            792  01bfb6deeba6698209301de568894010

训练记录：log/N4/{cnn|vit}_{1992|2021}/
  history.csv / loss_curve.png / predictions.csv / metrics.json /
  confusion_matrix.csv / confusion_matrix.png / speed.json /
  run_config.json / model_card.md
运行日志：log/N4/{cnn|vit}_{1992|2021}.log

二、数据与预处理口径
------------------------------------------------
特征堆栈：data/feature/1992_featureStack_v1_A.tif（14 波段、30 m）
          data/feature/2021_featureStack_v1_A.tif（14 波段、15 m）
样本：data/sample/samples/{period}/samples_{period}_v1_B.csv
      每期 480 点，train 336 / valid 144，分层 7:3，random_state=42
      （沿用 N2/N3 同一份划分，未重新划分）
输入：14×9×9 邻域块，中心像元对齐 pixel_row / pixel_col
归一化：逐期逐波段 Min-Max → [0,1]，统计来自全图有效像元（排除 -9999/NaN）
        与 N2 对照实验共用冻结统计 norm_stats_{period}.json
类别：1 urban / 2 vegetation / 3 cropland / 4 water；训练时转 0-based，输出转回 1-based

三、模型与训练超参（两模型同口径，N4 启动口径要求已全部满足）
------------------------------------------------
CNN：SimpleCNN，参数量 39,268（7×7/9×9 邻域建议已覆盖，PATCH=9）
ViT：TinyViT（patch 3×3、9 token、dim 64、4 层、4 头），参数量 143,108
      （8—16 像元 / 4—6 层建议已覆盖：4 层、有效感受野 9 像元）
共同：Adam、lr=1e-3、batch=16、max_epoch=80、patience=10、min_delta=1e-4、
      CrossEntropyLoss（类别加权）、seed=42、CUDNN deterministic
数据增强：仅训练集 —— 随机水平翻转 + 随机垂直翻转 + 随机 90° 旋转（k∈{1,2,3}），
          基于已固定 seed 的全局 torch RNG，可复现；验证集不增强。
类别加权：训练集各类逆频率（n / (C·count)）；本期样本均衡，权重退化为全 1，
          仍计算并落盘 run_config.json 的 class_weights，满足口径。
早停：监控验证损失，取最佳 epoch 权重；epochs / batch / lr / seed 全部落盘。
设备：NVIDIA RTX 4060 Laptop 8 GB，PyTorch 2.13.0+cu126

四、验证集精度（v1_B valid，n=144，仅评价一次）
------------------------------------------------
期次 模型  OA       Kappa    macro-F1  best_epoch
1992 CNN  0.701389 0.601852 0.694747  10
1992 ViT  0.729167 0.638889 0.724950  16
2021 CNN  0.958333 0.944444 0.958301  26
2021 ViT  0.979167 0.972222 0.979163  39

分档：达标线 OA>75% 且 Kappa>0.70；目标线 OA≥80% 且 Kappa≥0.75。
2021 两模型均达目标线；1992 两模型未达达标线，主要受 30 m 较粗分辨率限制，
误差集中在城镇—耕地混淆（1992 耕地 F1：CNN≈0.45，ViT≈0.48）。
1992 城镇限制口径由 A-S5 承接；本结果如实报告，留待 N5 与 A 侧模型并列对比。
各类 PA/UA/F1 见 accuracyReport CSV；混淆矩阵行为真实、列为预测，0—4 + 合计。

五、推理栅格检查（四项接收检查）
------------------------------------------------
- 坐标系：CRS 与参考特征堆栈完全一致（WGS 84 / UTM zone 48N，EPSG:32648）✅
- 网格：transform、行列数与参考 TIFF 完全相同
        （1992: 955×1005 @ 30 m；2021: 1909×2010 @ 15 m）✅
- 数值范围与 NoData：dtype uint8，nodata=0；类别码仅 1/2/3/4，边界外为 0 ✅
- 有效像元：1992 = 621,849（≈559.66 km²）；2021 = 2,487,385（≈559.66 km²）✅
- 推理方式：像素级滑窗（stride=1），非块状拼接；边界按 longquanyi_boundary_v1.shp 裁剪

全图类别分布（有效像元）：
  1992 CNN: {1:155016, 2:282598, 3:153315, 4:30920}
  1992 ViT: {1:156593, 2:281495, 3:160690, 4:23071}
  2021 CNN: {1:777463, 2:983617, 3:686715, 4:39590}
  2021 ViT: {1:758618, 2:1030914, 3:635477, 4:62376}

环境说明（需人工核对一次即可）：
  本机 PROJ 数据库（E:\PostgreSQL\...\proj.db）版本过低，读取 EPSG 码会打印
  proj_create_from_database 警告；已用 "输出 CRS == 参考 TIFF CRS 且 WKT 含
  'UTM zone 48N'" 验证，写出栅格 CRS 与参考一致，不影响数据。

六、复现命令
------------------------------------------------
训练（4 组）：
  E:\MiniForge\envs\spatial-modeling\python.exe scripts/run_n4_models.py --all

推理（4 组，--model 支持 cnn / vit；transformer 为 vit 别名）：
  E:\MiniForge\envs\spatial-modeling\python.exe -m src.dl.infer --period 1992 --model cnn
  E:\MiniForge\envs\spatial-modeling\python.exe -m src.dl.infer --period 1992 --model vit
  E:\MiniForge\envs\spatial-modeling\python.exe -m src.dl.infer --period 2021 --model cnn
  E:\MiniForge\envs\spatial-modeling\python.exe -m src.dl.infer --period 2021 --model vit

测试：
  E:\MiniForge\envs\spatial-modeling\python.exe -m pytest tests -q
  （本轮结果：239 passed, 4 skipped）

七、交接与签署
------------------------------------------------
成员B 电子签署：唐磊  2026-12-07（最终重跑，命名更正 + 增强/类别加权）
成员A 接收三项检查（CRS / 波段或字段 / 数值范围与 NoData）：
  检查结论：待填
  签署：待填

备注：
- .pt 权重不进 Git，按本 ReadMe 提供文件副本或网盘链接。
- 样本 v1_B 为 N4 当前口径；samples_v2_B 纹理样本不混入 N4。
- 2021 验证集高分仅代表验证集，不外推全图精度。
