# N2-texsample 实验配置（冻结，执行期间不得改）

> 生成时间：2026-12-03 10:30 CST
> 冻结含义：4 次训练、v1/v2 两套样本共用同一份配置；任何改动必须新开实验组并重新签字。

---

## 唯一变量

仅采样规则：
- baseline_random：现有 v1，分层随机 + 2 像元间距
- texture_stratified：纹理分层，GLCM_HOM 类内三分位，最大余数法配额 120，层内 seed=42

---

## 冻结项

### 数据
| 项 | 值 |
|---|---|
| 特征堆栈 | data/feature/{1992,2021}_featureStack_v1_A.tif（只读） |
| 判读台账 | data/sample/review_{1992,2021}_v1_B.csv |
| 样本划分 | 每期独立、按 class_code 分层 7:3、random_state=42 |
| v1 基线样本 | data/sample/samples/{period}/samples_{period}_v1_B.csv（只读） |

### 归一化（冻结后不得调）
| 项 | 值 |
|---|---|
| 方式 | 逐期、逐波段 Min-Max |
| 统计来源 | 特征堆栈全图有效值（排除 -9999 / NaN） |
| 无效值填充 | patch 邻域内的 -9999 / NaN / 越界像元统一替换为 vmin，归一化后为 0 |
| 缓存 | result/experiment/texture_sampling/norm_stats_{period}.json |
| 两套样本 | 共用同一份缓存；v2 生成后不复算归一化统计 |

> 2026-12-03 修订：初版未处理 patch 邻域内的 -9999，导致归一化后出现 -7 万量级极端值、loss 爆炸（实测 epoch mean 37.9）。修复为“无效值先填 vmin 再归一化”，属实现 bug 修复，不改变唯一变量与超参。

### 模型 & 训练（冻结后不得调）
| 项 | 值 |
|---|---|
| 模型 | SimpleCNN（src/dl/models/cnn.py） |
| 输入 | 14×9×9 patch，中心像元对齐 pixel_row/pixel_col |
| 优化器 | Adam |
| lr | 1e-3 |
| 损失 | nn.CrossEntropyLoss()（自带 softmax） |
| batch_size | 16 |
| max_epoch | 80 |
| patience | 10 |
| min_delta | 1e-4 |
| best 选择 | 验证损失最小 |
| label 编码 | class_code 1..4 → 减 1 转 0-based |

### 可复现性
| 项 | 值 |
|---|---|
| 随机种子 | 42 |
| CUDNN | deterministic=True（benchmark=False） |
| Python/NumPy | 全局 seed(42) |
| torch | manual_seed(42) + cuda.manual_seed_all(42) |
| DataLoader | worker_init_fn 统一调用 set_seed |

### 设备
| 项 | 值 |
|---|---|
| GPU | RTX 4060 Laptop 8 GB |
| PyTorch | CUDA 已装 |
| 一次训练显存峰值估算 | ~2 GB（84 训练点、16 batch、SimpleCNN 约 70 K 参数） |

### 指标（必须落盘到 JSON/CSV）
训练历史：train_loss / val_loss（逐 epoch）→ history.csv
精度：OA、Kappa、每类 P/R/F1、macro-F1、混淆矩阵 → metrics.json + confusion_matrix.csv
速度：patch/s（warmup 10 batch + 3 次中位数）、ms/patch → speed.json
显存：torch.cuda.max_memory_allocated / reserved → speed.json
训练：最佳 epoch、总耗时、参数量 → run_config.json

### 置信区间
验证集分层 bootstrap 1000 次，OA/Kappa 给出 95% CI。
公共点 McNemar：仅当"v1 和 v2 的 valid 交集每类 ≥ 10"时执行；否则只报描述性统计。

---

## 实验矩阵（4 次训练）

| 期次 | 组 | 样本文件 | 归一化缓存 |
|---|---|---|---|
| 1992 | baseline_random | v1 | 首次跑时生成并缓存 |
| 1992 | texture_stratified | v2 | 复用同一缓存 |
| 2021 | baseline_random | v1 | 首次跑时生成并缓存 |
| 2021 | texture_stratified | v2 | 复用同一缓存 |

seed 全固定 42；不得中途改模型结构或 lr。

---

## 变更记录

| 轮次 | 日期 | 变更 | 审核 |
|---|---|---|---|
| 1 | 2026-12-03 | 初版冻结 | 成员B 唐磊 |
