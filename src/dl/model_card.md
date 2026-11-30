# 模型卡模板 (model_card.md)

> 本文件用于记录每个深度学习模型的训练配置与结果。
> 遵循 **可复现** 原则：任何人拿到本卡 + 代码 + 数据，应能复现相同结果。

---

## 基本信息

| 字段 | CNN 模型（待填） | Transformer 模型（待填） |
|---|---|---|
| 模型名 | SimpleCNN | TinyViT |
| 负责人 | 成员B | 成员B |
| 创建日期 | 2026-11-05（骨架） | 2026-11-05（骨架） |
| 训练状态 | 🔲 未训练 / 🟡 假数据验证 / ✅ 真实数据已训 | 🔲 未训练 / 🟡 假数据验证 / ✅ 真实数据已训 |

---

## 模型结构

### SimpleCNN

| 层 | 输出尺寸 | 核 | 步长 | 填充 | 激活 |
|---|---|---|---|---|---|
| Input | (14, 9, 9) | - | - | - | - |
| Conv2d | (32, 9, 9) | 3×3 | 1 | 1 | ReLU |
| MaxPool2d | (32, 4, 4) | 2×2 | 2 | - | - |
| Conv2d | (64, 4, 4) | 3×3 | 1 | 1 | ReLU |
| MaxPool2d | (64, 2, 2) | 2×2 | 2 | - | - |
| Flatten | (256,) | - | - | - | - |
| Linear | (64,) | - | - | - | ReLU |
| Linear | (4,) | - | - | - | - |

- **参数量**: **39,268**（实测，`count_parameters`）
- **FLOPs**: 待计算
- **注**: 网络深度/层数/通道数以实际训练为准

### TinyViT

| 项 | 值 |
|---|---|
| Patch 大小 | 3×3 |
| Token 数 | (9/3)² = 9 |
| 嵌入维度 | 64 |
| Transformer 层数 | 4 |
| 注意力头数 | 4 |
| FFN 维度 | 128 (2×dim) |
| Dropout | 0.1 |
| 分类方式 | CLS token 输出 |

- **参数量**: **143,108**（实测，`count_parameters`）
- **注**: 网络深度/层数/窗口以实际训练为准

---

## 训练配置

| 参数 | 值 |
|---|---|
| 优化器 | Adam |
| 学习率 | 1e-3 |
| Batch size | 16 |
| 最大 Epoch | 待填 |
| 早停 Patience | 待填 |
| 损失函数 | CrossEntropyLoss |
| 学习率调度 | 待填 |
| Random Seed | **42** （固定，可复现） |

---

## 输入规范（详见 input_spec.md）

| 参数 | 值 |
|---|---|
| 邻域块大小 | 9 × 9 |
| 通道数 | 14 (6 反射率 + 4 指数 + 4 纹理) |
| 波段顺序 | 见 input_spec.md §2 |
| 归一化 | Min-Max → [0, 1] |
| 张量形状 | (B, 14, 9, 9) |

---

## 数据来源

| 期次 | 特征堆栈 | 样本集 | 状态 |
|---|---|---|---|
| 1992 | `data/feature/1992_featureStack_v1_A.tif` | `data/sample/samples/1992/samples_1992_v1_B.csv` | ✅ N1/N2 已交付 |
| 2021 | `data/feature/2021_featureStack_v1_A.tif` | `data/sample/samples/2021/samples_2021_v1_B.csv` | ✅ N1/N2 已交付 |

---

## 精度结果（待真实数据训练后填写）

| 指标 | CNN 1992 | CNN 2021 | ViT 1992 | ViT 2021 |
|---|---|---|---|---|
| OA (总体精度) | - | - | - | - |
| Kappa | - | - | - | - |
| PA (生产者精度) | - | - | - | - |
| UA (用户精度) | - | - | - | - |
| F1 | - | - | - | - |

**精度分档**：达标线 OA > 75% & Kappa > 0.70；目标线 OA ≥ 80% & Kappa ≥ 0.75

---

## 运行日志

| 日期 | 模型 | 数据集 | 备注 |
|---|---|---|---|
| 2026-11-05 | SimpleCNN | 假数据 | 骨架验证，forward/backward OK |
| 2026-11-05 | TinyViT | 假数据 | 骨架验证，forward OK |

---

## 模型文件

| 文件 | 路径 | 备注 |
|---|---|---|
| 骨架代码 | `src/dl/models/cnn.py` | SimpleCNN |
| 骨架代码 | `src/dl/models/transformer.py` | TinyViT |
| 训练代码 | `src/dl/train.py` | 含早停 |
| 推理代码 | `src/dl/infer.py` | 滑动窗口 + 拼接 |
| 输入规范 | `src/dl/input_spec.md` | 14 维波段顺序 |
| 常量 | `src/dl/constants.py` | PATCH_SIZE=9, EPSG=32648 |

> 训练完成后，模型权重保存到 `log/{model_name}/` 目录（约定路径）。

---

## 备注

- 本模型卡为骨架模板，真实数据训练后需补全精度结果
- 两期（1992/2021）分别独立训练，各自独立记录
- 与 A 的 RF 基线、Stacking（RF+XGBoost+SVM）同口径对比
