# 05 · 训练、验证与早停

> 模型定义好只是"有了一台机器"，训练才是"教会它做事"。
> 对应代码：[train.py](file:///e:/develop/engineering_pratice/program/spatial-modeling/src/dl/train.py)

---

## 1. 训练的本质：五步循环

**对应代码**：[train.py#L115-L127](file:///e:/develop/engineering_pratice/program/spatial-modeling/src/dl/train.py#L115-L127)（`train_one_epoch` 内的五步循环；函数定义在 [L96](file:///e:/develop/engineering_pratice/program/spatial-modeling/src/dl/train.py#L96)）

```python
for x, y in loader:
    optimizer.zero_grad()      # ① 清空上一轮的梯度
    logits = model(x)          # ② 前向：算预测
    loss = loss_fn(logits, y)  # ③ 算损失：预测和真实差多少
    loss.backward()            # ④ 反向：自动算出每个参数的梯度
    optimizer.step()           # ⑤ 沿梯度方向微调参数
```

这五步是**所有**深度学习训练的固定骨架，换模型、换数据都不变。逐条理解：

| 步骤 | 不做的后果 |
|---|---|
| ① `zero_grad()` | PyTorch 默认**累加**梯度，不清零会把上一批的梯度混进来 |
| ② `model(x)` | 没有预测就没法算损失 |
| ③ `loss_fn` | 没有"错多少"就没有改进方向 |
| ④ `backward()` | 不反向传播就没有梯度，参数不会更新 |
| ⑤ `step()` | 只算梯度不更新，模型永远不变 |

**比喻**：① 擦掉黑板 → ② 做一遍题 → ③ 对答案扣分 → ④ 分析错在哪 → ⑤ 改进方法。每天（每个 epoch）重复。

---

## 2. Dataset：让 PyTorch 知道"怎么取一条数据"

**对应代码**：[train.py#L26-L49](file:///e:/develop/engineering_pratice/program/spatial-modeling/src/dl/train.py#L26-L49)

```python
class FakePatchDataset(Dataset):
    def __init__(self, n_samples=100, seed=RANDOM_STATE): ...   # 准备全部数据
    def __len__(self): return len(self.labels)                  # 一共多少条
    def __getitem__(self, idx): return x, y                     # 第 idx 条是什么
```

**必须实现这三件套**（`__init__` / `__len__` / `__getitem__`），PyTorch 才能：

- 用 `len(ds)` 知道样本数；
- 用 `ds[5]` 取第 6 条；
- 自动做打乱、分批。

真实数据到位后，只需把 `__init__` 改成"读 A 的特征堆栈 + 样本 CSV"，`__getitem__` 里调 `extract_patch`，训练代码**一行都不用改**。这就是为什么本任务要先搭骨架。

⚠️ 标签注意：`nn.CrossEntropyLoss` 要求标签是 **0-based**（0~3），而业务编码是 1~4。假数据直接生成 0-based；真实数据读进来后要 `labels - 1`。

---

## 3. 数据划分：7:3 分层

**对应代码**：[train.py#L206-L210](file:///e:/develop/engineering_pratice/program/spatial-modeling/src/dl/train.py#L206-L210)（`random_split` + 两个 `DataLoader`；种子在 [L206](file:///e:/develop/engineering_pratice/program/spatial-modeling/src/dl/train.py#L206)）

```python
n_val = int(n_samples * val_ratio)          # 80 * 0.3 = 24
generator = torch.Generator().manual_seed(random_state)
train_ds, val_ds = random_split(full_ds, [n_train, n_val], generator=generator)
train_loader = DataLoader(train_ds, batch_size=16, shuffle=True)
val_loader   = DataLoader(val_ds,   batch_size=16, shuffle=False)
```

| 概念 | 含义 | 为什么这样 |
|---|---|---|
| 训练集 | 模型用来学参数 | 占 70% |
| 验证集 | 只用来"考试"，不参与学参数 | 占 30%，监控过拟合 |
| `shuffle=True`（训练） | 每轮打乱顺序 | 防止模型记住"样本顺序" |
| `shuffle=False`（验证） | 不打乱 | 结果稳定、便于比较 |
| `manual_seed(42)` | 固定划分 | 可复现；A/B 对比必须同一划分 |

> **绝不能拿验证集调参后再用验证集报精度**。这是数据泄漏，精度会虚高。真正最终评估要用第三份"测试集"或独立年份数据。

**本项目规定的分层**：按 `class_code` 分层抽样（保证每类都有足够样本）。`random_split` 是随机划分，**真实数据到位后应换成 `sklearn.model_selection.train_test_split(..., stratify=labels)`**。这一点在骨架阶段先简化，交接时需补齐。

---

## 4. 损失函数：CrossEntropyLoss

**对应代码**：[train.py#L214](file:///e:/develop/engineering_pratice/program/spatial-modeling/src/dl/train.py#L214)（`loss_fn = nn.CrossEntropyLoss()`）

```python
loss_fn = nn.CrossEntropyLoss()
```

它做两件事（合并在一起所以叫"交叉熵"）：

1. `softmax`：把 4 个 logits 变成 4 个概率（和为 1）；
2. 取正确类别的概率，算 `-log(p)`：预测对且自信 → 接近 0；预测错 → 很大。

**数值感受**：4 类随机猜，正确率 25%，loss ≈ `-ln(0.25) ≈ 1.386`。自测里 train_loss 在 1.3947 → 1.3702 之间小幅波动，并没有持续下降——这符合预期，因为假数据的标签是随机的，本来就没有规律可学。**假数据上 loss 不降反而是对的**。

---

## 5. `train()` 与 `eval()`：两种模式

**对应代码**：[train.py#L115](file:///e:/develop/engineering_pratice/program/spatial-modeling/src/dl/train.py#L115)（`model.train()`）、[train.py#L150](file:///e:/develop/engineering_pratice/program/spatial-modeling/src/dl/train.py#L150)（`model.eval()`）、[train.py#L140](file:///e:/develop/engineering_pratice/program/spatial-modeling/src/dl/train.py#L140)（`@torch.no_grad()` 装饰器）

```python
model.train()   # 训练前
model.eval()    # 验证/推理前
```

它们不改层结构，只切换行为：

| 层 | train 模式 | eval 模式 |
|---|---|---|
| Dropout | 随机丢弃一部分神经元（防过拟合） | 全部启用，不再随机 |
| BatchNorm | 用当前批的均值方差，并更新统计 | 用训练期累计的统计 |

**漏写 `eval()` 的后果**：验证结果忽高忽低、无法复现。本项目里 TinyViT 有 `dropout=0.1`，这个坑一定会踩到。

另外验证/推理时用 `@torch.no_grad()`（[train.py#L140](file:///e:/develop/engineering_pratice/program/spatial-modeling/src/dl/train.py#L140)）：不记录计算图，省显存、加速。

---

## 6. 早停：小样本的救命绳

**对应代码**：[train.py#L55-L90](file:///e:/develop/engineering_pratice/program/spatial-modeling/src/dl/train.py#L55-L90)（`EarlyStopping` 类，`step` 方法在 [L71-L90](file:///e:/develop/engineering_pratice/program/spatial-modeling/src/dl/train.py#L71-L90)）

```python
class EarlyStopping:
    def __init__(self, patience=5, min_delta=1e-4):
        self.best_loss = None
        self.counter = 0

    def step(self, val_loss):
        if self.best_loss is None:            # 第一轮，先记下来
            self.best_loss = val_loss
            return False
        if val_loss < self.best_loss - self.min_delta:   # 真的变好了
            self.best_loss = val_loss
            self.counter = 0                              # 计数器清零
        else:
            self.counter += 1                             # 没变好，+1
            if self.counter >= self.patience:             # 连续 patience 轮没变好
                return True                               # 该停了
        return False
```

| 参数 | 含义 |
|---|---|
| `patience=3` | 连续 3 轮验证损失没改善就停（自测里用的 3） |
| `min_delta=1e-4` | 改善幅度小于 0.0001 不算"变好"，防止噪声抖动骗过判定 |
| `best_loss` | 记录历史最好成绩，是判断基准 |

**为什么需要**：样本少（本项目样本规模有限，方案难点五）时，训练轮数一多，模型就开始"背答案"——训练 loss 继续降，验证 loss 反而上升。早停就是发现这个拐点立刻停手。

**要分清两个 loss**：

| | 期望趋势 | 说明 |
|---|---|---|
| 训练 loss | 一直下降 | 在"见过的题"上越来越熟 |
| 验证 loss | 先降后升（U 形） | 拐点之后就是过拟合 |

以一次实测为例，`val_loss` 从 1.3819（第 2 轮最低）回升到 1.3878 → 1.4006 → 1.3962，第 2 轮后连续 3 轮没再创新低，第 5 轮触发早停（具体数值每次会略有浮动）。**这正是设计意图**：假数据没有可学规律，早停该早点响。

---

## 7. 设备与随机种子

**对应代码**：[train.py#L194-L207](file:///e:/develop/engineering_pratice/program/spatial-modeling/src/dl/train.py#L194-L207)（`torch.manual_seed` 在 L194、`device` 在 L195-L198、数据划分种子在 L206）

```python
device = torch.device("cuda" if torch.cuda.is_available() else "cpu")
model = model.to(device)
x = x.to(device); y = y.to(device)      # 数据也必须上同一设备
torch.manual_seed(random_state); np.random.seed(random_state)
```

**设备不一致是最常见的报错**：`Expected all tensors to be on the same device`。模型在 GPU、数据在 CPU，就必然报错。规则：**模型和数据必须 `.to(同一 device)`**。

可复现的完整做法（本项目已做）：

- `torch.manual_seed(42)`
- `np.random.seed(42)`
- `torch.Generator().manual_seed(42)`（划分用）
- 数据生成用 `RandomState(42)`

注意：GPU 上的某些运算仍可能有一点点非确定性，追求极致可复现可加 `torch.use_deterministic_algorithms(True)`（会变慢，本项目未开）。

---

## 8. 自测怎么写、怎么读

**对应代码**：[train.py#L259-L277](file:///e:/develop/engineering_pratice/program/spatial-modeling/src/dl/train.py#L259-L277)（`__main__` 冒烟块）

```powershell
python -m src.dl.train           # 进度走 logging，末尾用断言校验契约
pytest tests/test_train.py -v    # 完整用例：早停判定 / Dataset / 单轮训练 / 可复现
```

训练进度不再用 `print`，统一走 `logging`（`logger.info`）；冒烟块本身不打印、只断言：

```
训练设备: cpu
开始训练: 56 train / 24 val / 5 max epochs
Epoch   1/5  train_loss=1.3947  val_loss=1.3907
...
训练完成，总耗时 0.6s，实际训练 5 轮
```

断言校验三件事：① 损失有限且可算 ② 梯度能回传（参数确实被更新）③ 早停轮数落在 `1..epochs` 内。**不验精度**——假数据没有真实规律，精度数值没意义。

注意：每轮数值会随本机/随机状态略有浮动，所以用例断言的是"有限、范围合法、可复现"，而不是硬编码某个 loss 值。

---

## 9. 常见坑

| 坑 | 症状 | 解法 |
|---|---|---|
| 忘 `zero_grad()` | loss 不降或乱跳 | 每批第一步清梯度 |
| 标签 1-based 喂给 CrossEntropy | `Target 4 is out of bounds` | 标签减 1 |
| 忘 `model.eval()` | 验证结果不稳定 | 验证前切模式 |
| 验证集参与调参 | 精度虚高 | 验证集只用于早停/选型，最终用测试集 |
| `shuffle=True` 用在验证集 | 每次跑指标略有差异 | 验证集固定顺序 |
| 模型/数据设备不一致 | `Expected all tensors to be on the same device` | 统一 `.to(device)` |
| 每轮都重新 `model = SimpleCNN()` | 只学了最后一轮 | 模型要在循环外创建 |

---

## 动手练习

1. 跑自测，记录早停发生在第几轮；把 `patience` 改成 1 再跑，观察是否提前停。
2. 把 `lr` 从 `1e-3` 改成 `1e-1`，观察 loss 是否"炸掉"（发散）。这能让你直观理解"学习率太大"。
3. 验证过拟合现象（用小样本、多轮）：

```python
from src.dl.train import train_model
from src.dl.models.cnn import SimpleCNN
h = train_model(SimpleCNN(), n_samples=20, epochs=40, patience=99)
print(h["train_loss"][-1], h["val_loss"][-1])   # 训练远低于验证 = 过拟合
```

4. 回答：为什么 `optimizer.step()` 必须在 `loss.backward()` 之后？（提示：要先有梯度才能用它更新参数）
