# Model card · cnn · 1992 · v2_B

| 字段 | 值 |
|---|---|
| 模型 | cnn |
| 期次 | 1992 |
| 样本版本（加载） | v1_B |
| 产物标注版本 | v2_B |
| 参数量 | 39268 |
| 输入 | 14×9×9 patch，Min-Max [0,1] |
| 优化器 | Adam |
| 学习率 | 0.001 |
| Batch size | 16 |
| 最大 Epoch | 80 |
| 早停 patience | 10 |
| 损失函数 | CrossEntropyLoss(weighted) |
| 数据增强 | 翻转+90°旋转（仅训练集） |
| 类别加权 | [1.0, 1.0, 1.0, 1.0] |
| 随机种子 | 42 |
| 最佳 Epoch（内层早停） | 25 |
| 最佳内层 val损失 | 0.562312 |
| 设备 | cuda |
| torch | 2.13.0+cu126 |
| 训练时间 | 2.51 s |

## 官方验证集精度（仅评价一次，未参与早停）

| 指标 | 值 |
|---|---|
| OA | 0.666667 |
| Kappa | 0.555556 |
| macro-F1 | 0.648381 |
| urban PA / UA / F1 | 0.694444 / 0.500000 / 0.581395 |
| vegetation PA / UA / F1 | 0.750000 / 0.794118 / 0.771429 |
| cropland PA / UA / F1 | 0.222222 / 0.380952 / 0.280702 |
| water PA / UA / F1 | 1.000000 / 0.923077 / 0.960000 |

## 数据

- 特征堆栈：`data/feature/1992_featureStack_v1_A.tif`
- 样本：`data/sample/samples/1992/samples_1992_v1_B.csv`
- 归一化统计：`result\experiment\texture_sampling\norm_stats_1992.json`
