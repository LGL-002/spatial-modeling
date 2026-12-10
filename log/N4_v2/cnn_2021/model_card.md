# Model card · cnn · 2021 · v2_B

| 字段 | 值 |
|---|---|
| 模型 | cnn |
| 期次 | 2021 |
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
| 最佳内层 val损失 | 0.042983 |
| 设备 | cuda |
| torch | 2.13.0+cu126 |
| 训练时间 | 1.80 s |

## 官方验证集精度（仅评价一次，未参与早停）

| 指标 | 值 |
|---|---|
| OA | 0.951389 |
| Kappa | 0.935185 |
| macro-F1 | 0.951174 |
| urban PA / UA / F1 | 1.000000 / 0.972973 / 0.986301 |
| vegetation PA / UA / F1 | 0.888889 / 0.941176 / 0.914286 |
| cropland PA / UA / F1 | 0.916667 / 0.891892 / 0.904110 |
| water PA / UA / F1 | 1.000000 / 1.000000 / 1.000000 |

## 数据

- 特征堆栈：`data/feature/2021_featureStack_v1_A.tif`
- 样本：`data/sample/samples/2021/samples_2021_v1_B.csv`
- 归一化统计：`result\experiment\texture_sampling\norm_stats_2021.json`
