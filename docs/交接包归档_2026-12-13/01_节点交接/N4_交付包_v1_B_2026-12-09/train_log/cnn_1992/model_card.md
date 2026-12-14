# Model card · cnn · 1992 · v1_B

| 字段 | 值 |
|---|---|
| 模型 | cnn |
| 期次 | 1992 |
| 样本版本 | v1_B |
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
| 最佳 Epoch | 10 |
| 最佳验证损失 | 0.716856 |
| 设备 | cuda |
| torch | 2.13.0+cu126 |
| 训练时间 | 1.20 s |

## 验证集精度

| 指标 | 值 |
|---|---|
| OA | 0.701389 |
| Kappa | 0.601852 |
| macro-F1 | 0.694747 |
| urban PA / UA / F1 | 0.611111 / 0.564103 / 0.586667 |
| vegetation PA / UA / F1 | 0.777778 / 0.777778 / 0.777778 |
| cropland PA / UA / F1 | 0.416667 / 0.500000 / 0.454545 |
| water PA / UA / F1 | 1.000000 / 0.923077 / 0.960000 |

## 数据

- 特征堆栈：`data/feature/1992_featureStack_v1_A.tif`
- 样本：`data/sample/samples/1992/samples_1992_v1_B.csv`
- 归一化统计：`result\experiment\texture_sampling\norm_stats_1992.json`
