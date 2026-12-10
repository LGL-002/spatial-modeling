# 模型卡 (model_card.md)

> 本文件记录 CNN / ViT 的冻结结构、训练口径与正式精度，作为 N4 v2 的文档索引。
> 逐次训练的完整记录（含 run_config / predictions / metrics）在 `log/N4_v2/{model}_{period}/`，
> 交付包内对应 `train_log/{model}_{period}/`。可复现原则：本卡 + 代码 + 数据 + 固定 seed。
>
> 口径说明：本卡只列 **v2** 结果。v1 采用「官方验证集早停选最佳 epoch」，已被 v2
> 「inner_val 早停、官方 valid 只评价一次」正式取代，v1 仅作历史记录。

---

## 基本信息

| 字段 | CNN | ViT |
|---|---|---|
| 模型名（交付规范名） | cnn | vit（代码内模块名 transformer，仅为别名） |
| 负责人 | 成员B | 成员B |
| 版本 | v2_B（2026-12-09） | v2_B（2026-12-09） |
| 训练状态 | ✅ 两期已训（v2 整改重跑） | ✅ 两期已训（v2 整改重跑） |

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

- **参数量**：39,268（`count_parameters` 实测）
- 代码：`src/dl/models/cnn.py`

### TinyViT

| 项 | 值 |
|---|---|
| Patch 大小 | 3×3 |
| Token 数 | (9/3)² = 9（另有 1 个 CLS） |
| 嵌入维度 | 64 |
| Transformer 层数 | 4 |
| 注意力头数 | 4 |
| FFN 维度 | 128 (2×dim) |
| Dropout | 0.1 |
| 分类方式 | 取 CLS token 输出 |

- **参数量**：143,108（`count_parameters` 实测）
- 代码：`src/dl/models/transformer.py`

---

## 训练配置（v1 / v2 共用超参）

| 参数 | 值 |
|---|---|
| 优化器 | Adam |
| 学习率 | 1e-3（固定，无调度） |
| Batch size | 16 |
| 最大 Epoch | 80 |
| 早停 patience / min_delta | 10 / 1e-4 |
| 损失函数 | CrossEntropyLoss（类别加权，逆频率） |
| 数据增强 | 仅 inner_train：随机水平/垂直翻转 + 随机 90° 旋转（seed 固定） |
| 随机种子 | 42（Python / NumPy / PyTorch / CUDA 全固定，cudnn deterministic） |

### v2 划分与早停口径（关键变更）

| 集合 | 点数 | 用途 |
|---|---|---|
| 官方 train | 336 | 再按 class_code 分层 8:2 切分 |
| inner_train | 268 | 训练 + 数据增强 |
| inner_val | 68 | 早停与选最佳 epoch |
| 官方 valid | 144 | 训练结束后**仅评价一次**，不参与早停/调参 |

- 内层划分落盘：`result/n4_v2/inner_split_{period}_v1_B.csv`
- 已断言 inner_split 与官方 valid 零交集（`src/dl/inner_split.py::assert_no_overlap_with_official`）
- 样本加载为官方 `samples_{period}_v1_B`；`v2_B` 是**产物标注版本**，不是样本版本

---

## 输入规范（详见 input_spec.md）

| 参数 | 值 |
|---|---|
| 邻域块大小 | 9 × 9 |
| 通道数 | 14（6 反射率 + 4 指数 + 4 纹理） |
| 波段顺序 | blue, green, red, nir, swir1, swir2, ndvi, ndwi, ndbi, mndwi, glcm_contrast, glcm_entropy, glcm_homogeneity, glcm_variance |
| 归一化 | 逐期逐波段 Min-Max → [0,1]，统计冻结于 `result/experiment/texture_sampling/norm_stats_{period}.json` |
| 张量形状 | (B, 14, 9, 9) |

---

## 数据来源

| 期次 | 特征堆栈 | 样本集 |
|---|---|---|
| 1992 | `data/feature/1992_featureStack_v1_A.tif`（14 波段，30 m） | `data/sample/samples/1992/samples_1992_v1_B.csv` |
| 2021 | `data/feature/2021_featureStack_v1_A.tif`（14 波段，15 m） | `data/sample/samples/2021/samples_2021_v1_B.csv` |

---

## 精度结果（v2_B，官方 valid n=144，仅评价一次）

| 指标 | CNN 1992 | ViT 1992 | CNN 2021 | ViT 2021 |
|---|---|---|---|---|
| OA | 0.666667 | 0.673611 | 0.951389 | 0.986111 |
| Kappa | 0.555556 | 0.564815 | 0.935185 | 0.981481 |
| macro-F1 | 0.648381 | 0.676685 | 0.951174 | 0.986100 |
| best epoch（内层早停） | 25 | 27 | 25 | 36 |

- 各类 PA / UA / F1 见 `result/accuracy/accuracyReport_{period}_{model}_v2_B.csv`
- 混淆矩阵见 `result/accuracy/confusionMatrix_{period}_{model}_v2_B.csv`
- 四模型汇总见 `result/accuracy/modelCompare_N4_v2_B.csv`
- **分档**：达标线 OA > 75% 且 Kappa > 0.70；目标线 OA ≥ 80% 且 Kappa ≥ 0.75。
- **结论**：2021 两模型均达目标线；1992 两模型未达达标线，如实报告，主因是 30 m 分辨率下
  城镇—耕地混合像元，误差集中在该类对，留待 N5 与 A 侧 RF / XGBoost / Stacking 并列对比。

### 2021 NoData 修复

v1 中 2021 边界内约 10,794 个特征堆栈 -9999 像元被错误填充分类；v2 在推理阶段叠加
特征 NoData 掩膜（任一波段 ≤ -9000 或非有限 → 输出置 0）予以修复。1992 无此问题。
复现验证：`scripts/run_n4_v2.py::compare_effective_pixels`。

---

## 运行日志

| 日期 | 模型 | 数据集 | 备注 |
|---|---|---|---|
| 2026-11-05 | SimpleCNN / TinyViT | 假数据 | 骨架验证，forward/backward OK |
| 2026-12-06 | SimpleCNN / TinyViT | 1992/2021 v1_B | N4 首次训练（无增强、无加权） |
| 2026-12-07 | SimpleCNN / TinyViT | 1992/2021 v1_B | v1 重跑：加增强 + 类别加权，valid 兼作早停（已被取代） |
| 2026-12-09 | SimpleCNN / TinyViT | 1992/2021 v1_B | v2 整改重跑：内层早停 + 官方 valid 单次评价 + 2021 NoData 修复 |

---

## 模型文件

| 文件 | 路径 | 备注 |
|---|---|---|
| CNN 结构 | `src/dl/models/cnn.py` | SimpleCNN |
| ViT 结构 | `src/dl/models/transformer.py` | TinyViT |
| 训练核心 | `src/dl/runner.py` | `_run_core` / `run_n4_v2`，含早停与落盘 |
| 内层划分 | `src/dl/inner_split.py` | 8:2 分层 + 无交集断言 |
| 推理 | `src/dl/infer.py` | 逐像元滑窗 + 边界/NoData 掩膜 + GeoTIFF |
| 输入规范 | `src/dl/input_spec.md` | 14 维波段顺序 |
| 常量 | `src/dl/constants.py` | PATCH_SIZE=9，EPSG=32648 |
| 编排入口 | `scripts/run_n4_v2.py` | 4 组训练 + 4 幅栅格 + 汇总 + 复算断言 |

> 权重 `result/classify/model_{model}_{period}_v2_B.pt`（不进 Git）；
> 分类栅格 `result/classify/classify_{period}_{model}_v2_B.tif`（EPSG:32648，nodata=0）。
> 每次训练的完整记录另存 `log/N4_v2/{model}_{period}/model_card.md`。

---

## 备注

- 两期独立训练、独立记录，互不共享模型参数
- `scripts/run_n4_models.py` 为 v1 历史入口，仅用于历史复现，不再作为正式口径
- 与 A 侧 RF 基线、XGBoost、Stacking 同栈、同划分、同种子、同精度脚本对比
