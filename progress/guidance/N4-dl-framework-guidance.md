# N4 深度学习框架预研指导书（N4-dl-framework-guidance）

> **任务定位**：本任务是 N4（两期分类·深度学习进阶组）的**框架预研**。因成员A 的预处理影像尚未交付，本任务**不依赖真实数据**，先用合成（假）数据把整条深度学习 pipeline 的代码骨架搭通、跑通，待 A 数据到位后只需替换数据加载层即可接入。
> **读者说明**：本指导书面向**机器学习零基础**读者，采用「**边学边编码**」方式——每个实现步骤前先讲原理，再给最小可运行骨架。执行者（Trae）据此实现，用户（方向指导者使用者）可同步学习。
> **角色**：方向指导者只写本文件与验收标准，不替代执行者操作文件系统。所有代码/文件改动由执行者（Trae）完成。

---

## 1. 任务目标

1. 设计成员B 深度学习进阶组（CNN + 轻量 Transformer）的**输入规范**（邻域块大小、波段顺序、归一化、两期一致的数据组织规则）——对应方案 2.2.3 工作量第一条。
2. 搭建**邻域块导出骨架**、**CNN 网络骨架**、**轻量 Transformer 骨架**、**训练/验证/早停骨架**、**推理与拼接骨架**、**模型卡与日志骨架**。
3. 用**合成假数据**让整条 pipeline 跑通（forward / backward / 推理拼接均可执行），验证代码框架正确性，不依赖 A 的预处理影像。
4. 遵守项目固定约束：B 独立训练、ASCII 命名、EPSG:32648 对齐、未来与 A 共享特征堆栈与样本划分（仅接口，不复制模型）。

> 本任务**不产出真实分类结果**，只产出"可运行、待喂数据"的框架代码与规范文档。

---

## 2. 前置依赖

| #  | 依赖项                                                                  | 状态                             | 说明                                      |
| -- | ----------------------------------------------------------------------- | -------------------------------- | ----------------------------------------- |
| D1 | 环境就绪（Python 3.10 + uv + 核心地理栈）                               | ✅ 已具备                        | 见 `progress/env.md`（ENV-prep 已审结） |
| D2 | 总体设计方案（`docs/01工程实践3总体设计方案_第10组_2026-11-04.docx`） | ✅ 已具备                        | 2.2.2 / 2.2.3 节为任务依据                |
| D3 | 数据与接口约定 v1（r4）                                                 | ✅ 已具备                        | 类别编码、特征顺序、精度分档、命名规范    |
| D4 | 成员A 预处理影像与 14 维特征堆栈                                        | **待交付（不阻塞本任务）** | 本任务用假数据；数据到位后替换数据层      |
| D5 | 成员A 样本集（N2）                                                      | **待交付（不阻塞本任务）** | 框架先用随机采样点验证                    |
| D6 | 深度学习框架选型（PyTorch / TensorFlow）                                | **待用户裁决**             | 本指导书骨架默认用 PyTorch，需确认        |
| D7 | DL 依赖纳入 `requirements.txt`（如 torch）                            | 待走 uv 流程                     | 不得直接 pip，需 `uv pip compile` 重锁  |

### ⚠️ 冲突裁定提示（红牌，待用户裁决，不阻塞本任务）

- `AGENT.md` v2 写明："B 独立训练 Stacking（RF + XGBoost + SVM），A 的 RF 为基线组"。
- 本方案 docx（2026-11-04）写明："传统机器学习对比组由成员A 负责，包含 RF 基线、XGBoost 与 Stacking；**成员B 独立负责 CNN 与 Transformer**"。
- **冲突点**：XGBoost / Stacking 的归属两文档相反。CNN/Transformer 归属无争议（均归 B）。
- **处理**：本任务只涉及 CNN/Transformer，不受影响；但请在 N3/N4 传统模型部分开工前裁决归属，否则会阻塞。

---

## 3. 资料清单

| 类别   | 文件 / 产物                          | 状态         | 负责人       | 备注                                      |
| ------ | ------------------------------------ | ------------ | ------------ | ----------------------------------------- |
| 待创建 | `src/dl/input_spec.md`             | 待创建       | 执行者       | 输入规范文档（邻域块/波段/归一化）        |
| 待创建 | `src/dl/data_patch.py`             | 待创建       | 执行者       | 邻域块导出骨架（含假数据生成）            |
| 待创建 | `src/dl/models/cnn.py`             | 待创建       | 执行者       | CNN 网络骨架                              |
| 待创建 | `src/dl/models/transformer.py`     | 待创建       | 执行者       | 轻量 Transformer 骨架                     |
| 待创建 | `src/dl/train.py`                  | 待创建       | 执行者       | 训练/验证/早停骨架                        |
| 待创建 | `src/dl/infer.py`                  | 待创建       | 执行者       | 分块推理与拼接骨架                        |
| 待创建 | `src/dl/model_card.md` 模板        | 待创建       | 执行者       | 模型卡记录规范                            |
| 待创建 | `progress/task-N4-dl-framework.md` | 待创建       | 执行者       | 步骤打勾清单                              |
| 待升级 | `requirements.txt`                 | 待加 DL 依赖 | 执行者(走uv) | D6/D7 裁决后加 torch 等                   |
| 待交付 | A 的预处理影像 / 特征堆栈            | 待A交付      | A            | 不阻塞；未来替换 `data_patch.py` 数据源 |

---

## 4. 步骤拆解

> 全部由**执行者(Trae)**实现。每步含「💡原理讲解」（零基础向）+「代码骨架」+「类型标注」。

### A. 输入规范设计（B-DL-01）　类型：边学边编码（用户理解，Trae 落文档）

**💡 原理**：深度学习模型不像传统模型"只看一个像元"，而是看**样本点周围一小块邻域**（如 15×15 像元）的影像。为什么？因为建成区边缘、纹理破碎区的判别需要"上下文"——单点 14 维特征不够，要看周围结构。这正是 CNN/Transformer 的核心价值（方案 2.2.2）。规范必须两期一致，否则 1992 与 2021 无法公平比较。

- **A1.** 确定邻域块大小（建议 15×15 或 21×21，需记录理由）；确定**波段顺序**（按 r4 特征堆栈 14 维锁定顺序：6 反射率 + 4 指数 + 4 纹理）；确定**归一化方式**（建议标准化到 [0,1] 或 z-score，记录均值/标准差来源规则）。
- **A2.** 写出 `src/dl/input_spec.md`：块大小、波段顺序表、归一化公式、两期一致规则、张量形状约定 `(C, H, W)`。
- **A3.** 在 `src/dl/__init__.py` 或常量模块定义 `PATCH_SIZE`、`BAND_ORDER`、`N_CLASSES=4`、`CLASS_MAP={1:城镇,2:植被,3:耕地,4:水域}`（禁止中文文件名/变量）。

### B. 邻域块导出骨架（B-DL-02）　类型：AI 代做（Trae 实现，用户学习）

**💡 原理**：邻域块 = 以某个样本点为中心，截取周围 PATCH_SIZE×PATCH_SIZE 的多通道小块，形状 `(通道数, 高, 宽)`。真实场景从 A 的特征堆栈 TIFF 里读；本任务先用 `numpy` 随机生成假特征图，验证"给一个中心点坐标 → 返回一个张量"的逻辑正确。

```python
# src/dl/data_patch.py 骨架
import numpy as np
PATCH = 15
N_CH = 14  # 6波段+4指数+4纹理

def make_fake_feature_stack(h=200, w=200):
    """假数据：随机特征图，仅用于跑通 pipeline"""
    return np.random.rand(N_CH, h, w).astype("float32")

def extract_patch(stack, cy, cx, size=PATCH):
    """以 (cy,cx) 为中心截取邻域块，越界则 padding"""
    _, H, W = stack.shape
    half = size // 2
    patch = np.zeros((stack.shape[0], size, size), dtype="float32")
    for i, dy in enumerate(range(-half, half+1)):
        for j, dx in enumerate(range(-half, half+1)):
            y, x = cy+dy, cx+dx
            if 0 <= y < H and 0 <= x < W:
                patch[:, i, j] = stack[:, y, x]
    return patch  # (14, 15, 15)
```

- **B1.** 实现 `extract_patch`，用假数据测试中心点在边界/中心两种情形，断言输出形状 `(14,15,15)`。
- **B2.** 预留真实数据源接口：`load_feature_stack(period)` 函数签名（暂不接 A 数据，留 TODO 注释与 r4 路径约定）。

### C. CNN 网络骨架（B-DL-03）　类型：AI 代做（Trae 实现，用户学习）

**💡 原理（卷积到底是什么）**：想象一个**小窗口（卷积核，如 3×3）**在图像上逐格滑动，每滑一格就计算窗口内像素的加权求和，得到一张"特征图"。不同的核能提取边缘、纹理、角点等不同特征。**多层卷积堆叠**后，浅层提取简单边缘、深层组合出复杂结构（如"建成区斑块"）。卷积之后常接**池化**（ downsample，保留主要特征、降计算）和**激活 ReLU**（让模型能学非线性）。最后展平接全连接层，输出 4 类的预测概率。

```python
# src/dl/models/cnn.py 骨架 (PyTorch 示例)
import torch.nn as nn
class SimpleCNN(nn.Module):
    def __init__(self, in_ch=14, n_cls=4):
        super().__init__()
        self.conv = nn.Sequential(
            nn.Conv2d(in_ch, 32, 3, padding=1), nn.ReLU(), nn.MaxPool2d(2),
            nn.Conv2d(32, 64, 3, padding=1), nn.ReLU(), nn.MaxPool2d(2),
        )
        self.head = nn.Sequential(nn.Flatten(), nn.Linear(64*3*3, 64), nn.ReLU(), nn.Linear(64, n_cls))
    def forward(self, x):  # x: (B,14,15,15)
        return self.head(self.conv(x))
```

- **C1.** 实现 `SimpleCNN`，用假张量 `(2,14,15,15)` 跑 `forward`，断言输出 `(2,4)`。
- **C2.** 记录参数量（`sum(p.numel())`），写进模型卡模板。

### D. 轻量 Transformer 骨架（B-DL-04）　类型：AI 代做（Trae 实现，用户学习）

**💡 原理（自注意力是什么）**：CNN 只看局部邻域，Transformer 通过**自注意力**让块内**每个像元都能直接"看"到块内所有其他像元**并学习相关性权重，擅长捕捉"长程依赖"（如条带状道路、大块建成区）。轻量做法：把邻域块切成若干小 patch，线性映射成 token 序列，再过几层注意力 + MLP；参数量与显存较高，需用轻量 ViT / Swin 控制规模（方案 2.2.2 难点四）。

```python
# src/dl/models/transformer.py 骨架 (PyTorch 示例，极简 ViT 思路)
import torch.nn as nn
class TinyViT(nn.Module):
    def __init__(self, in_ch=14, patch=3, n_cls=4, dim=64, depth=2):
        super().__init__()
        n_tokens = (15//patch)**2
        self.proj = nn.Conv2d(in_ch, dim, patch, stride=patch)  # 切块嵌入
        self.cls_token = nn.Parameter(torch.zeros(1,1,dim))
        self.blocks = nn.TransformerEncoder(
            nn.TransformerEncoderLayer(d_model=dim, nhead=4, batch_first=True), depth)
        self.head = nn.Linear(dim, n_cls)
    def forward(self, x):
        B = x.size(0)
        t = self.proj(x).flatten(2).transpose(1,2)          # (B, n_tokens, dim)
        t = torch.cat([self.cls_token.expand(B,-1,-1), t], 1)
        t = self.blocks(t)
        return self.head(t[:,0])                            # 用 cls token 分类
```

- **D1.** 实现 `TinyViT`，假张量 `(2,14,15,15)` 跑 `forward`，断言输出 `(2,4)`。
- **D2.** 注释标明"网络深度/层数/窗口以实际训练为准，本骨架仅验证可运行"。

### E. 训练 / 验证 / 早停骨架（B-DL-05）　类型：AI 代做（Trae 实现，用户学习）

**💡 原理（怎么"学"）**：模型初始乱猜，用**交叉熵损失**衡量预测与真实标签差距；**优化器**（如 Adam）沿"让损失下降"的方向微调参数，反复多轮（epoch）。**验证集**（占 30%，`random_state=42`）用来监控是否过拟合——深度学习小样本极易过拟合（方案难点五），故用**早停**（验证损失连续若干轮不降就停）。假数据无真标签，本步只验证"损失能下降、循环能跑、早停能触发"的代码逻辑。

```python
# src/dl/train.py 骨架
import torch, torch.nn as nn
def train_epoch(model, loader, opt, loss_fn):
    model.train(); tot=0
    for x,y in loader:
        opt.zero_grad(); loss=loss_fn(model(x), y); loss.backward(); opt.step(); tot+=loss.item()
    return tot/len(loader)
# 早停：记录 best_val，连续 patience 轮无改善则 break
```

- **E1.** 用假数据 + 随机标签跑 3~5 个 epoch，验证 `loss` 数值可计算、梯度可回传、`EarlyStopping` 逻辑可触发。
- **E2.** 固定 `random_state=42` 与日志口径（方案要求可复现）。

### F. 推理与拼接骨架（B-DL-06）　类型：AI 代做（Trae 实现，用户学习）

**💡 原理（怎么出整张图）**：深度学习按块预测，需用**滑动窗口**遍历全图，每块产出一小张预测，再**拼接**回原尺寸；相邻块重叠区需裁剪去重；最终栅格必须与行政边界、EPSG:32648、15m/30m 口径对齐（方案难点五）。本步用假全图验证拼接形状正确。

```python
# src/dl/infer.py 骨架
def sliding_infer(model, stack, size=15, stride=15):
    _, H, W = stack.shape
    out = np.zeros((H, W), dtype="int64")
    for y in range(0, H, stride):
        for x in range(0, W, stride):
            p = extract_patch(stack, y, x, size)
            out[y:y+size, x:x+size] = model(torch.from_numpy(p[None])).argmax(1).item()
    return out
```

- **F1.** 假全图 `(14,200,200)` 跑 `sliding_infer`，断言输出 `(200,200)`。
- **F2.** 预留与 EPSG:32648 对齐、按边界裁剪的接口（TODO + r4 约定）。

### G. 模型卡与日志骨架（B-DL-07）　类型：边学边编码

**💡 原理（为什么要模型卡）**：深度学习不可解释性强，必须用**模型卡**固定"结构、参数量、超参、随机种子、训练日志路径"，保证可复现与交接（方案 2.2.3 第三/六条）。

- **G1.** 建 `src/dl/model_card.md` 模板：模型名、结构、参数量、优化器/学习率/epoch、PATCH_SIZE、random_state=42、数据来源（待填）、精度（待填）。
- **G2.** 约定训练日志路径 `log/`（已在 AGENT.md 目录机制中），记录每个模型的运行参数。

### H. 进度归档

- **H1.** 生成 `progress/task-N4-dl-framework.md` 步骤打勾清单。
- **H2.** 在 `progress/history.md` 按时间倒序追加本任务记录。

---

## 5. 验收标准

### 必须满足（框架可运行即通过）

- **F-1** ✅ `src/dl/input_spec.md` 明确：邻域块大小、波段顺序（按 r4 14 维）、归一化、两期一致规则。
- **F-2** ✅ `data_patch.py` 的 `extract_patch` 对中心/边界情形输出形状 `(14, PATCH, PATCH)`。
- **F-3** ✅ `SimpleCNN` 与 `TinyViT` 假数据 `forward` 输出 `(B, 4)`。
- **F-4** ✅ `train.py` 假数据跑通：损失可计算、梯度可回传、早停逻辑可触发。
- **F-5** ✅ `infer.py` 假全图 `sliding_infer` 输出形状与输入空间尺寸一致。
- **F-6** ✅ 全部文件位于 `src/dl/`，变量/文件名为 ASCII，无中文要素词。
- **F-7** ✅ 未依赖 A 的真实预处理数据（假数据即可跑通）；真实数据接口以 TODO + r4 路径约定预留。

### 力争达到（数据到位前可补，不阻塞）

- **G-1** ⏳ DL 框架选型确认（PyTorch/TF）；`requirements.txt` 经 `uv pip compile` 加入 torch 等依赖。
- **G-2** ⏳ 模型卡模板填好结构/参数量示例。
- **G-3** ⏳ 预留的 A 数据接口与 EPSG:32648 对齐逻辑有注释说明。

---

## 6. 执行约束

- **B 独立训练**：CNN/Transformer 由成员B 独立实现与训练，**不复制/复用成员A 的模型对象**；未来仅共享特征堆栈与样本划分（接口层），不共享模型（r4 + 方案 2.2.2）。
- **ASCII 命名**：文件、变量、要素词一律 ASCII（AGENT.md 二）；本任务新建 `src/dl/` 全英文。
- **EPSG:32648 对齐**：推理拼接输出栅格必须与该坐标系、15m/30m 口径一致（方案难点五）；本任务先留接口。
- **可复现**：固定 `random_state=42`，训练日志口径统一（方案 2.2.2）。
- **依赖管理**：新增 DL 依赖（如 torch）走 `requirements.txt` + `uv pip compile/sync`，**严禁直接 pip install**（AGENT.md 三.2）。
- **不擅自 git**：未经明确要求不 `git commit/push`（AGENT.md 六.7）。
- **需人工核对**：涉及 GEE 数据集标识、波段名、投影参数时标注"需人工核对"（AGENT.md 六.6）。
- **冲突未决**：XGBoost/Stacking 归属冲突（见 §2）待用户裁决；本任务仅 CNN/Transformer，不受影响。

---

## 7. 审核记录（执行者完成后由方向指导者追加）

> 待 Trae 贴回执行反馈与 `history.md` 记录后，在此追加：日期、通过项、未通过项、原因、下一步建议。
> 格式：`✅通过 / ❌未通过 + 违反的具体约定条款 + 下一步建议`。

---

## 附录：机器学习与深度学习零基础讲解（边学边编码配套）

**1. 监督分类是什么**：给你一堆"已贴标签"的样本（如这张像元是城镇/植被/耕地/水域），让模型学出"特征→类别"的规律，再去预测没标签的像元。本项目 4 类，编码 1/2/3/4。

**2. 特征（14 维）是什么**：每个像元/邻域用一组数字描述——6 个反射率波段（地物对不同光的反射）、4 个光谱指数（NDVI 植被、NDWI/MNDWI 水体、NDBI 建设用地）、4 个 GLCM 纹理（对比度/熵/同质性/方差，刻画斑块结构）。

**3. 传统 vs 深度学习输入差异**：传统模型（RF/XGBoost/Stacking）输入"单个像元的 14 维向量"，不利用邻域；深度学习（CNN/Transformer）输入"样本点周围一块邻域图"，同时拿到光谱+纹理+空间上下文。这就是深度模型被用来"检验传统模型性能上限"的原因（方案 2.2.2）。

**4. 卷积核 = 滑动放大镜**：3×3 小窗口扫过影像，提取局部模式（边缘/纹理），多层堆叠提取更复杂结构。

**5. Transformer 自注意力 = 全局关系网**：块内每个像元都能关注所有其他像元，捕捉长程依赖（道路、大斑块）。

**6. 训练三件套**：损失函数（衡量错多少）、优化器（沿降损方向调参）、epoch（反复多轮）。验证集 30% 监控过拟合；早停防止小样本过拟合。

**7. 精度怎么评**：混淆矩阵（预测vs真实）算 总体精度 OA、Kappa（扣随机一致）、各类 PA/UA、F1。达标线 OA>75% & Kappa>0.70；目标线 OA≥80% & Kappa≥0.75（两档并列表述）。
