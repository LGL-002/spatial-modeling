# Model card · vit · 1992 · v1_B

| 字段 | 值 |
|---|---|
| 模型 | vit |
| 期次 | 1992 |
| 样本版本 | v1_B |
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
| 最佳 Epoch | 16 |
| 最佳验证损失 | 0.623341 |
| 设备 | cuda |
| torch | 2.13.0+cu126 |
| 训练时间 | 5.43 s |

## 验证集精度

| 指标 | 值 |
|---|---|
| OA | 0.729167 |
| Kappa | 0.638889 |
| macro-F1 | 0.724950 |
| urban PA / UA / F1 | 0.722222 / 0.634146 / 0.675325 |
| vegetation PA / UA / F1 | 0.750000 / 0.771429 / 0.760563 |
| cropland PA / UA / F1 | 0.444444 / 0.516129 / 0.477612 |
| water PA / UA / F1 | 1.000000 / 0.972973 / 0.986301 |

## 数据

- 特征堆栈：`data/feature/1992_featureStack_v1_A.tif`
- 样本：`data/sample/samples/1992/samples_1992_v1_B.csv`
- 归一化统计：`result\experiment\texture_sampling\norm_stats_1992.json`
