N4 深度学习模型交付说明 v2（CNN / ViT）
================================================
版本：n4_v2_B（2026-12-09，按成员A《N4收尾任务清单 v1》整改重跑）
      文档口径修正 v2.1（2026-12-09）：仅修正 run_config 路径、model_card 样本版本、
      官方清单标注与签署表述，模型产物（权重/栅格/精度数字）未变，MD5 已重算。
负责人：成员B（唐磊）
交付日期：2026-12-09
上游输入：N1 特征堆栈 v1_A + N2 官方样本 samples_{period}_v1_B
下游节点：N5（与 A 侧 RF / XGBoost / Stacking 合并五模型对比）

本版本为 v1_B 的整改重跑版，不覆盖 v1_B 任何原件；全部产物以 v2_B 命名。
v2 相对 v1 的三项实质变更：
  1. 早停口径：官方 train 336 点按类别分层 8:2 切 inner_train(268) / inner_val(68)，
     仅 inner_val 用于早停；官方 valid 144 点训练结束后只评价一次，不参与早停/调参。
  2. 分类栅格 NoData 修复：v1 中 2021 边界内约 10,794 个特征堆栈 -9999 像元被错误
     填充分类，v2 叠加特征 NoData 掩膜置 0（1992 无此问题，与 v1 一致）。
  3. 产物口径：全部 v2_B 命名；新增 inner_split 清单与复算校验记录。

指标取代说明：v1_B 精度采用「验证集早停选最佳 epoch」口径，已被本 v2 口径
（官方 valid 仅最终评价一次、不参与早停/调参）正式取代；v1 结果仅作历史记录，
N5 五模型联合对比以 v2 指标为准。

命名口径（与 v1 一致，要素词 ASCII）：
  - 模型名对外 cnn / vit；transformer 仅作代码内别名（→ 归一化为 vit）。
  - 权重：     model_{model}_{period}_v2_B.pt
  - 分类栅格： classify_{period}_{model}_v2_B.tif
  - 精度 CSV： {confusionMatrix,accuracyReport}_{period}_{model}_v2_B.csv
  - 五模型对比：modelCompare_N4_v2_B.csv
  - 内层划分： inner_split_{period}_v1_B.csv   （基于官方 v1_B 样本生成）

一、交付物清单（官方文件清单 = 同目录《交付清单_MD5.txt》）
------------------------------------------------
本包官方文件清单为《交付清单_MD5.txt》：由脚本遍历包内实际文件生成，逐文件列
相对路径 + 字节数 + MD5，清单登记的文件总数 = 包内实际文件数（不含清单自身），
逐一对应、可逐文件复核；工作区 docs/handoff/N4/readme_n4_v2_B.txt 为同源副本。

包内目录结构：
  model/        4 个权重 .pt
  classify/     4 幅分类栅格 .tif
  accuracy/     4 个 accuracyReport + 4 个 confusionMatrix + 1 个 modelCompare = 9 CSV
  train_log/    4 个训练记录子目录（各 9 文件）+ 4 个运行日志 .log = 40 文件
                （工作区同源路径为 log/N4_v2/{model}_{period}/）
  norm_stats/   norm_stats_1992.json / norm_stats_2021.json（与 v1 同份冻结统计）
  inner_split/  inner_split_{1992,2021}_v1_B.csv（内层划分清单，可复算）
全部产物文件的逐文件 MD5 见《交付清单_MD5.txt》。

二、数据与预处理口径
------------------------------------------------
特征堆栈：data/feature/1992_featureStack_v1_A.tif（14 波段、30 m）
          data/feature/2021_featureStack_v1_A.tif（14 波段、15 m）
样本（加载）：data/sample/samples/{period}/samples_{period}_v1_B.csv
      每期 480 点，train 336 / valid 144，分层 7:3，random_state=42
      （沿用 N2/N3 同一份官方划分，未重新划分；samples_v2_B 纹理对照样本不混入 N4）
内层划分（v2 新增）：官方 train 336 点按 class_code 分层 8:2 →
      inner_train 268 / inner_val 68，seed=42；与官方 valid 144 点零交集
      （已由 src/dl/inner_split.assert_no_overlap_with_official 断言通过）
输入：14×9×9 邻域块，中心像元对齐 pixel_row / pixel_col
归一化：逐期逐波段 Min-Max → [0,1]，统计来自全图有效像元（排除 -9999/NaN）
        与 N2 对照实验共用冻结统计 norm_stats_{period}.json
类别：1 urban / 2 vegetation / 3 cropland / 4 water；训练时转 0-based，输出转回 1-based

三、模型与训练超参（两模型同口径，与 v1 完全一致）
------------------------------------------------
CNN：SimpleCNN，参数量 39,268（PATCH=9）
ViT：TinyViT（patch 3×3、9 token、dim 64、4 层、4 头），参数量 143,108
共同：Adam、lr=1e-3、batch=16、max_epoch=80、patience=10、min_delta=1e-4、
      CrossEntropyLoss（类别加权）、seed=42、CUDNN deterministic
数据增强：仅 inner_train —— 随机水平/垂直翻转 + 随机 90° 旋转（k∈{1,2,3}），
          基于固定 seed 的全局 torch RNG，可复现；inner_val / 官方 valid 不增强。
早停：监控 inner_val 损失，取最佳 epoch 权重；训练轮次 / batch / lr / seed 全部落盘。
设备：NVIDIA RTX 4060 Laptop 8 GB，PyTorch 2.13.0+cu126
官方 valid 仅在载入最佳权重后评价一次，绝不参与早停或任何参数选择。

四、官方验证集精度（v2_B，n=144，仅评价一次）
------------------------------------------------
期次 模型  OA       Kappa    macro-F1  best_epoch(内层早停)
1992 CNN  0.666667 0.555556 0.648381  25
1992 ViT  0.673611 0.564815 0.676685  27
2021 CNN  0.951389 0.935185 0.951174  25
2021 ViT  0.986111 0.981481 0.986100  36

分档：达标线 OA>75% 且 Kappa>0.70；目标线 OA≥80% 且 Kappa≥0.75。
2021 两模型均达目标线（ViT OA 0.986 / Kappa 0.981）；
1992 两模型未达达标线，如实报告（不强行达标）——主要受 30 m 较粗分辨率限制，
误差集中在城镇—耕地混淆，与 v1 结论一致；留待 N5 与 A 侧模型并列对比。
各类 PA/UA/F1 见 accuracyReport CSV；混淆矩阵行为真实、列为预测，0—4 + 合计。

复算一致性已校验：从各 train_log/{model}_{period}/predictions.csv 重算的
OA / Kappa / macro-F1 与 accuracyReport CSV、metrics.json 的 official_valid_*
三方完全一致（独立脚本断言通过）。

五、推理栅格检查（四项接收检查）+ v1→v2 NoData 修复验证
------------------------------------------------
- 坐标系：CRS 与参考特征堆栈完全一致（WGS 84 / UTM zone 48N，EPSG:32648）✅
- 网格：transform、行列数与参考 TIFF 完全相同
        （1992: 955×1005 @ 30 m；2021: 1909×2010 @ 15 m）✅
- 数值范围与 NoData：dtype uint8，nodata=0；类别码仅 1/2/3/4，边界外为 0 ✅
- 掩膜顺序：先行政边界裁剪（边界外 0），再叠加特征 NoData 掩膜（任一波段 ≤ -9000
        或非有限 → 0），修复 v1 边界内特征缺失像元被分类的问题。

有效像元 v1 vs v2（验证修复）：
            v1 有效像元   v2 有效像元   差值(v1−v2)
  1992 CNN    621,849      621,849         0
  1992 ViT    621,849      621,849         0
  2021 CNN  2,487,385    2,476,591    10,794
  2021 ViT  2,487,385    2,476,591    10,794
  → 1992 无边界内特征缺失，与 v1 完全一致；2021 恰剔除成员A 指出的 10,794 个像元。

全图类别分布（v2 有效像元）：
  1992 CNN: {1:200014, 2:268561, 3:127282, 4:25992}
  1992 ViT: {1:137137, 2:261831, 3:201534, 4:21347}
  2021 CNN: {1:829217, 2:955488, 3:633674, 4:58212}
  2021 ViT: {1:798746, 2:973419, 3:636844, 4:67582}

环境说明（需人工核对一次即可）：
  本机 PROJ 数据库（E:\PostgreSQL\...\proj.db）版本过低，读取 EPSG 码会打印
  proj_create_from_database 警告；已用 "输出 CRS == 参考 TIFF CRS 且 WKT 含
  'UTM zone 48N'" 验证，写出栅格 CRS 与参考一致，不影响数据。

六、复现命令
------------------------------------------------
一键重训 + 推理 + 汇总（4 组，含 inner_split 生成与复算校验）：
  E:\MiniForge\envs\spatial-modeling\python.exe scripts/run_n4_v2.py

单独推理（默认叠加特征 NoData 掩膜；--model 支持 cnn / vit，transformer 为别名）：
  E:\MiniForge\envs\spatial-modeling\python.exe -m src.dl.infer --period 2021 --model vit

测试：
  E:\MiniForge\envs\spatial-modeling\python.exe -m pytest tests -q
  （本轮结果：292 passed, 4 skipped；新增 inner_split 20 例 + infer 掩膜 5 例）

七、交接与签署
------------------------------------------------
成员B 电子签署：唐磊  2026-12-09（v2 整改重跑：内层划分口径 + 2021 NoData 修复；
  v2.1 文档口径修正：run_config 路径 / model_card 样本版本 / 官方清单与签署表述）
成员A 接收三项检查（CRS / 波段或字段 / 数值范围与 NoData）：
  检查结论：待成员A 填写
  签署：待成员A 本人电子签署；成员B 不代签成员A 的接收栏。

备注：
- .pt 权重不进 Git，按本 ReadMe 提供文件副本。
- 内层划分 inner_split_{period}_v1_B.csv 基于官方 v1_B 样本生成，与官方 valid 零交集，
  可由 src/dl/inner_split.make_inner_split(period, seed=42) 复现。
- 2021 验证集高分仅代表验证集，不外推全图精度。


附录：逐文件 MD5 清单（与 docs/N4_交付包_v2_B_2026-12-09/交付清单_MD5.txt 一致，v2.1）
================================================================
N4 v2_B 交付清单（逐文件 MD5）—— 文档口径修正 v2.1
================================================================
生成时间：2026-12-09  负责人：成员B（唐磊）
版本说明：v2.1 仅修正 run_config 路径 / model_card 样本版本 / 
          官方清单与签署表述；模型产物（权重/栅格/精度）MD5 与 v2 完全一致。
覆盖范围：包内全部产物文件（不含本清单自身）
文件总数：63

相对路径                                                    字节数  MD5
------------------------------------------------------------------------------------------------------------------
[ReadMe_N4_v2_B.txt]
  ReadMe_N4_v2_B.txt                                  9,048  6d0c56eb46252b6d5ab3e3d16af6ec63
[accuracy]
  accuracy/accuracyReport_1992_cnn_v2_B.csv             252  8954d60f7cac13eb8ec4075522e36224
  accuracy/accuracyReport_1992_vit_v2_B.csv             252  5f05e6c7e1b42b44935ac6b641c515f0
  accuracy/accuracyReport_2021_cnn_v2_B.csv             252  42d17e1d0efe2c749045e6207de3f040
  accuracy/accuracyReport_2021_vit_v2_B.csv             252  bc3f98fe9ee98640d7c79b174884e633
  accuracy/confusionMatrix_1992_cnn_v2_B.csv            138  f8a3d2a1d1ceac08e2f1307e71864835
  accuracy/confusionMatrix_1992_vit_v2_B.csv            141  56975c2b880d21779548d911e2248427
  accuracy/confusionMatrix_2021_cnn_v2_B.csv            138  6228a1e2cdc73076b4d5af10e27a653f
  accuracy/confusionMatrix_2021_vit_v2_B.csv            138  b5ecacb6afdf2cb56833f33e852abb01
  accuracy/modelCompare_N4_v2_B.csv                     792  f1b84460eb4f4b9d4b207cc3295ac5b0
[classify]
  classify/classify_1992_cnn_v2_B.tif                53,294  39491730b6f5fa63dee73bbb41068b5c
  classify/classify_1992_vit_v2_B.tif                65,243  86c679088727af1c970bdbfe5224554b
  classify/classify_2021_cnn_v2_B.tif               167,320  557c6bd8cfd525482139205322405bb5
  classify/classify_2021_vit_v2_B.tif               213,751  491c8bacface49f239d9025b6b235bcb
[inner_split]
  inner_split/inner_split_1992_v1_B.csv               9,987  65a625012a7f5aa3f42f00e72c51dd0f
  inner_split/inner_split_2021_v1_B.csv               9,987  c4dff11ebeae18213d90337cd3f0752b
[model]
  model/model_cnn_1992_v2_B.pt                      161,141  4a1b637991e273c6face6e17f15dcee3
  model/model_cnn_2021_v2_B.pt                      161,141  205745a35e94e0f463dbd960c09a1395
  model/model_vit_1992_v2_B.pt                      593,507  509631a60ad83ffc93e40412b18ecc3b
  model/model_vit_2021_v2_B.pt                      593,507  5373c0501de24392bbea6b5da0e01405
[norm_stats]
  norm_stats/norm_stats_1992.json                       735  45394673ac96fa35e9e8976f49f3ff7d
  norm_stats/norm_stats_2021.json                       545  a90c56a29adbdf7e5322487e24720038
[train_log]
  train_log/cnn_1992.log                              5,056  f46fd412644a4957115648d976e39dc8
  train_log/cnn_1992/confusion_matrix.csv               118  efac37ab0dfeb1fda0ef9333e2ae23c4
  train_log/cnn_1992/confusion_matrix.png            33,439  63bfcbb017a851755ac20abc787d9558
  train_log/cnn_1992/history.csv                      1,497  6e0009329d1b1b41c3c1fcd561092ae7
  train_log/cnn_1992/loss_curve.png                  48,901  c64001e95fbd781bc66f602827ab81bc
  train_log/cnn_1992/metrics.json                     1,503  e7b092897c46f24cf9690916bbd1606f
  train_log/cnn_1992/model_card.md                    1,290  13bde4bb3473e699b27f92cc61ba796d
  train_log/cnn_1992/predictions.csv                  7,695  9a6fd258b06f3b8cab4a3614c1ed57c3
  train_log/cnn_1992/run_config.json                  1,104  becf98257242356aef14b573425fa6c3
  train_log/cnn_1992/speed.json                         272  396aeb8999a5b0cb21f8d1a7d78d658b
  train_log/cnn_2021.log                              5,064  529092ff28bffc814d752976ef91b983
  train_log/cnn_2021/confusion_matrix.csv               118  0ba4029ed641ee177e26f02ba2703ea1
  train_log/cnn_2021/confusion_matrix.png            32,956  58e2918352880f87b6a5555cd4aeb58f
  train_log/cnn_2021/history.csv                      1,561  7ea12f800b0ecd955f5880acbc2825d5
  train_log/cnn_2021/loss_curve.png                  46,341  ca740ca8adca9a80c8f6b8c9903bb3eb
  train_log/cnn_2021/metrics.json                     1,484  ae8779fe79674f12883d88e0943007e9
  train_log/cnn_2021/model_card.md                    1,290  b734b4b3caa6ca9ef5891273a0a47f4d
  train_log/cnn_2021/predictions.csv                  7,695  b04c87fa9edd82964f2c900b6b6ccf93
  train_log/cnn_2021/run_config.json                  1,104  88cd9b4e1cdcab05fdf401f731b99701
  train_log/cnn_2021/speed.json                         274  b326c0ac3117b50676ef66cbb4eac7af
  train_log/vit_1992.log                              5,057  673b9011b6b46bcae7ab1d7a3a464158
  train_log/vit_1992/confusion_matrix.csv               121  e6cd572824a7a7e1c5588e8c6918ec1b
  train_log/vit_1992/confusion_matrix.png            33,310  2bd5fefc8b49b2b35456d4bcad8d3136
  train_log/vit_1992/history.csv                      1,578  409d6b263c9fc5929d46624ae3177306
  train_log/vit_1992/loss_curve.png                  50,011  eff469eb62c2cc15c69f173daeb00540
  train_log/vit_1992/metrics.json                     1,564  248e10bd38733c2c09b4a6a7fbf45c54
  train_log/vit_1992/model_card.md                    1,292  fc5847fd4e11bc6b8be9cfd311c2a377
  train_log/vit_1992/predictions.csv                  7,695  fbd38be45b150004bf9eb5505e77eea2
  train_log/vit_1992/run_config.json                  1,104  2b55161c300b15968e26d40ded32fecf
  train_log/vit_1992/speed.json                         271  250567b5587dfce596b678ec383ce780
  train_log/vit_2021.log                              5,142  317c85ca6041b3e97e289894e21b14b1
  train_log/vit_2021/confusion_matrix.csv               118  aba009c2e7f9b78f4dfdb0d08cc2eb7a
  train_log/vit_2021/confusion_matrix.png            32,616  e0cdaa1cd7406bfa81d5f3aa8aac0c59
  train_log/vit_2021/history.csv                      2,048  1946db2b4aaebdc6d7f01069f3ae19bc
  train_log/vit_2021/loss_curve.png                  51,541  f5c660bbfd9245d1e4f06d293552c14c
  train_log/vit_2021/metrics.json                     1,382  46f5819867350bb355e258c7eabf62af
  train_log/vit_2021/model_card.md                    1,291  c6967430af6c4d17c464221dfa3471b5
  train_log/vit_2021/predictions.csv                  7,695  f6d5a201bb19f7d4fb78f60cb3cf77cf
  train_log/vit_2021/run_config.json                  1,104  75bbd07392b846342f84e2ba336b25ee
  train_log/vit_2021/speed.json                         271  6796eef78cb43e20a77e4cb82950941d
[给成员A_交付说明_v2.txt]
  给成员A_交付说明_v2.txt                                    5,504  d6cfb017572e649681d6d482d349be52

------------------------------------------------------------------------------------------------------------------
合计：63 个文件
校验方法：对包内每个文件计算 MD5，与上表逐一比对；
         本表登记的文件数必须等于包内实际文件数（不含本清单）。