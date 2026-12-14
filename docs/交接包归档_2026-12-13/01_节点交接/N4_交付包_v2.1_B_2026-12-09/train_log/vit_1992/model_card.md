# Model card · vit · 1992 · v2_B

| 字段 | 值 |
|---|---|
| 模型 | vit |
| 期次 | 1992 |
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
| 最佳 Epoch（内层早停） | 27 |
| 最佳内层 val损失 | 0.555647 |
| 设备 | cuda |
| torch | 2.13.0+cu126 |
| 训练时间 | 10.35 s |

## 官方验证集精度（仅评价一次，未参与早停）

| 指标 | 值 |
|---|---|
| OA | 0.673611 |
| Kappa | 0.564815 |
| macro-F1 | 0.676685 |
| urban PA / UA / F1 | 0.583333 / 0.583333 / 0.583333 |
| vegetation PA / UA / F1 | 0.638889 / 0.766667 / 0.696970 |
| cropland PA / UA / F1 | 0.500000 / 0.439024 / 0.467532 |
| water PA / UA / F1 | 0.972222 / 0.945946 / 0.958904 |

## 数据

- 特征堆栈：`data/feature/1992_featureStack_v1_A.tif`
- 样本：`data/sample/samples/1992/samples_1992_v1_B.csv`
- 归一化统计：`result\experiment\texture_sampling\norm_stats_1992.json`
