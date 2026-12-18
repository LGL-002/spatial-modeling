# Model card · vit · 2021 · v2_B

| 字段 | 值 |
|---|---|
| 模型 | vit |
| 期次 | 2021 |
| 样本版本（加载） | v1_B |
| 产物标注版本 | v2_B |
| 参数量 | 143108 |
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
| 最佳 Epoch（内层早停） | 36 |
| 最佳内层 val损失 | 0.008109 |
| 设备 | cuda |
| torch | 2.13.0+cu126 |
| 训练时间 | 9.29 s |

## 官方验证集精度（仅评价一次，未参与早停）

| 指标 | 值 |
|---|---|
| OA | 0.986111 |
| Kappa | 0.981481 |
| macro-F1 | 0.986100 |
| urban PA / UA / F1 | 1.000000 / 1.000000 / 1.000000 |
| vegetation PA / UA / F1 | 0.944444 / 1.000000 / 0.971429 |
| cropland PA / UA / F1 | 1.000000 / 0.947368 / 0.972973 |
| water PA / UA / F1 | 1.000000 / 1.000000 / 1.000000 |

## 数据

- 特征堆栈：`data/feature/2021_featureStack_v1_A.tif`
- 样本：`data/sample/samples/2021/samples_2021_v1_B.csv`
- 归一化统计：`result\experiment\texture_sampling\norm_stats_2021.json`
