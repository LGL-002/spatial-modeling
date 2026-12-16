# 08 · 训练、验证与早停

> 模型定义好只是"有了一台机器"，训练才是"教会它做事"。
> 正式训练的核心在 [runner.py](../../src/dl/runner.py)，划分防泄漏在 [inner_split.py](../../src/dl/inner_split.py)。
> 本篇按 **N4 v2 正式口径**讲：内层验证集早停、官方验证集只评价一次。

---

## 1. 先分清三个集合

样本一共 480 点/期，官方划分是 7:3：

| 集合  | 点数 | 来源                                             | 用途                             |
| ----- | ---: | ------------------------------------------------ | -------------------------------- |
| train |  336 | `samples_{period}_v1_B.csv` 的 `split=train` | 再切成 inner_train / inner_val   |
| valid |  144 | 同一份 CSV 的 `split=valid`                    | **只在训练结束后评价一次** |

v2 又把 train 按 `class_code` 分层 8:2 切成：

| 集合        | 点数 | 用途                        |
| ----------- | ---: | --------------------------- |
| inner_train |  268 | 真正用来更新参数 + 数据增强 |
| inner_val   |   68 | 早停、挑最佳 epoch          |

> 为什么不让官方 valid 参与早停？因为它同时被用来报精度。用它选 epoch，再拿它报精度，
> 等于"考前看过答案"，精度会虚高。这正是 v1 的口径缺陷，也是 v2 整改的核心。

**对应代码**：[inner_split.py#L29-L110](../../src/dl/inner_split.py#L29-L110)

```python
def stratify_inner_split(train_df, val_frac=0.2, seed=RANDOM_STATE):
    out = train_df.copy()
    rng = np.random.default_rng(seed)
    split = np.empty(len(out), dtype=object)
    positions = np.arange(len(out))
    classes = out["class_code"].to_numpy()
    for cls in np.unique(classes):
        idx = positions[classes == cls]
        rng.shuffle(idx)                 # 同类内打乱，受同一 rng 控制
        n_val = int(round(len(idx) * val_frac))
        split[idx[:n_val]] = INNER_VAL
        split[idx[n_val:]] = INNER_TRAIN
    out["inner_split"] = split
    return out
```

两个设计点：

1. **按类分层**，保证四个类别在 inner_train / inner_val 里都按 8:2 出现，不会出现某类全落一边；
2. **`assert_no_overlap_with_official`** 断言 inner_split 与官方 valid 的点号零交集，
   把"泄漏"变成一条会失败的测试，而不是口头承诺。

---

## 2. 训练的本质：五步循环

**对应代码**：[runner.py#L432-L471](../../src/dl/runner.py#L432-L471)（`_run_core` 里的 epoch 循环）

```python
for xb, yb in train_loader:
    xb, yb = xb.to(device), yb.to(device)
    if augment:
        xb = augment_batch(xb)
    optimizer.zero_grad()      # ① 清空上一轮的梯度
    loss = loss_fn(model(xb), yb)   # ② 前向 + 算损失
    loss.backward()            # ③ 反向：自动算梯度
    optimizer.step()           # ④ 沿梯度方向微调参数
    total += loss.item()
```

这四行是所有深度学习训练的固定骨架，换模型、换数据都不变。逐条理解：

| 步骤               | 不做的后果                                                   |
| ------------------ | ------------------------------------------------------------ |
| ① `zero_grad()` | PyTorch 默认**累加**梯度，不清零会把上一批的梯度混进来 |
| ② `model(xb)`   | 没有预测就没法算损失                                         |
| ③ `backward()`  | 不反向传播就没有梯度，参数不会更新                           |
| ④ `step()`      | 只算梯度不更新，模型永远不变                                 |

**比喻**：① 擦掉黑板 → ② 做一遍题 → ③ 对答案扣分 → ④ 改进方法。每个 epoch 重复。

---

## 3. 损失函数：类别加权交叉熵

**对应代码**：[runner.py#L86-L93](../../src/dl/runner.py#L86-L93)（`compute_class_weights`）、[runner.py#L403-L413](../../src/dl/runner.py#L403-L413)

```python
counts = np.bincount(y_train.numpy().astype(int), minlength=n_classes)
weights = counts.sum() / (n_classes * np.maximum(counts, 1))
loss_fn = nn.CrossEntropyLoss(weight=class_weights.to(device))
```

- 逆频率加权：样本少的类权重更大，避免模型偏向多数类；
- 四类均衡时权重退化为全 1，仍会落盘到 `run_config.json` 的 `class_weights`，保证口径可核查；
- `CrossEntropyLoss` 内部已含 softmax，所以模型 `forward` 只输出 logits，不要自己再加 softmax。

**数值感受**：4 类随机猜，正确率 25%，loss ≈ `-ln(0.25) ≈ 1.386`。

---

## 4. 数据增强：只碰 inner_train

**对应代码**：[runner.py#L70-L83](../../src/dl/runner.py#L70-L83)（`augment_batch`）

```python
if torch.rand(1).item() < 0.5:
    x = torch.flip(x, dims=[-1])          # 水平翻转
if torch.rand(1).item() < 0.5:
    x = torch.flip(x, dims=[-2])          # 垂直翻转
k = int(torch.randint(0, 4, (1,)).item())
if k:
    x = torch.rot90(x, k=k, dims=[-2, -1])  # 随机 90° 旋转
```

三个要点：

1. **只对训练批生效**，`inner_val` 与官方 valid 一律不增强，否则评估不稳定；
2. 随机决策走**已由 `set_seed` 固定的全局 torch RNG**，同种子可复现；
3. 翻转与 90° 旋转不改变地物语义，适合遥感邻域块；不要加会改变光谱含义的变换。

---

## 5. `train()` 与 `eval()`：两种模式

**对应代码**：[runner.py#L434](../../src/dl/runner.py#L434)（`model.train()`）、[runner.py#L447-L453](../../src/dl/runner.py#L447-L453)（`model.eval()` + `no_grad`）

```python
model.train()   # 训练前
model.eval()    # 验证/推理前
```

它们不改层结构，只切换行为：

| 层        | train 模式                       | eval 模式          |
| --------- | -------------------------------- | ------------------ |
| Dropout   | 随机丢弃一部分神经元（防过拟合） | 全部启用，不再随机 |
| BatchNorm | 用当前批的均值方差，并更新统计   | 用训练期累计的统计 |

**漏写 `eval()` 的后果**：验证结果忽高忽低、无法复现。TinyViT 有 `dropout=0.1`，这个坑一定会踩到。
验证/推理还包在 `torch.no_grad()` 里：不建计算图，省显存、加速。

---

## 6. 早停：小样本的救命绳

**对应代码**：[train.py#L72-L111](../../src/dl/train.py#L72-L111)（`EarlyStopping` 类，`step` 方法在 L88）

```python
if val_loss < self.best_loss - self.min_delta:   # 真的变好了
    self.best_loss = val_loss
    self.counter = 0
else:
    self.counter += 1
    if self.counter >= self.patience:            # 连续 patience 轮没变好
        return True
```

| 参数          | 正式训练取值 | 含义                                       |
| ------------- | ------------ | ------------------------------------------ |
| `patience`  | **10** | 连续 10 轮 inner_val 损失没改善就停        |
| `min_delta` | 1e-4         | 改善幅度小于 0.0001 不算"变好"，防噪声抖动 |

> `src/dl/train.py` 的 `train_model` 默认 `patience=3`，那是**假数据冒烟**用的；
> 正式两期训练走 `run_n4_v2`，取 `patience=10`。两个数字不要混。

**要分清两个 loss**：

|                  | 期望趋势         | 说明                   |
| ---------------- | ---------------- | ---------------------- |
| inner_train loss | 一直下降         | 在"见过的题"上越来越熟 |
| inner_val loss   | 先降后升（U 形） | 拐点之后就是过拟合     |

早停就是发现拐点立刻停手，并把**最佳 epoch 的权重快照**留下来：

```python
if val_loss < best_val - min_delta:
    best_val, best_epoch = val_loss, epoch
    best_state = {k: v.detach().cpu().clone() for k, v in model.state_dict().items()}
...
model.load_state_dict(best_state)   # 训练结束后回到最佳权重
```

---

## 7. 官方 valid 只评价一次

**对应代码**：[runner.py#L475-L490](../../src/dl/runner.py#L475-L490)

```python
model.load_state_dict(best_state)
model.eval()
for xb, _ in official_loader:          # 官方 valid 144 点，固定顺序
    logits = model(xb.to(device))
    preds_all.append(logits.argmax(dim=1).cpu().numpy())
metrics = compute_all_metrics(y_true, preds, len(CLASS_MAP))
```

这段只执行一次，`metrics.json` 里会同时写两套字段，避免混淆：

- `inner_best_epoch` / `inner_best_loss`：内层早停依据；
- `official_valid_OA` / `official_valid_Kappa` / `official_valid_F1`：对外报告的唯一精度。

`run_n4_v2.py` 还会用 `predictions.csv` 复算一遍 OA/Kappa/macro-F1，断言与 `metrics.json` 完全一致。

---

## 8. 随机种子与设备

**对应代码**：[runner.py#L96-L105](../../src/dl/runner.py#L96-L105)（`set_seed`）

```python
random.seed(seed); np.random.seed(seed); torch.manual_seed(seed)
if torch.cuda.is_available():
    torch.cuda.manual_seed_all(seed)
torch.backends.cudnn.deterministic = True
torch.backends.cudnn.benchmark = False
```

**设备不一致是最常见的报错**：`Expected all tensors to be on the same device`。
规则：模型和数据必须 `.to(同一 device)`，本项目的 `device` 也会落盘到 `run_config.json`。

可复现的完整做法（本项目已做）：

- `set_seed(42)` 覆盖 Python / NumPy / PyTorch / CUDA；
- `DataLoader` 用 `torch.Generator().manual_seed(42)` 固定打乱顺序；
- 内层划分用 `np.random.default_rng(42)`；
- 数据增强用同一个固定 RNG。

注意：GPU 上个别算子仍可能有极小非确定性；本项目用 cudnn deterministic 压到最低。

---

## 9. 落到磁盘：为什么训练记录也要看

**对应代码**：[runner.py#L505-L606](../../src/dl/runner.py#L505-L606)

| 文件                | 内容                                   | 为什么重要                 |
| ------------------- | -------------------------------------- | -------------------------- |
| `history.csv`     | 每轮 train / val 损失                  | 画曲线、判断早停是否合理   |
| `metrics.json`    | 两套指标 + 混淆矩阵                    | N5 对比的唯一数值来源      |
| `predictions.csv` | 144 行逐点 `y_true/y_pred/prob_*`    | 可独立复算，复核不依赖作者 |
| `run_config.json` | lr / batch / epoch / seed / git commit | 复现契约                   |
| `model_card.md`   | 人读版摘要                             | 交接与答辩引用             |

> 规范要求：训练轮次、批量大小、学习率、随机种子必须落盘（AGENTS §六.7），
> 所以 `run_n4_v2` 不是"跑完给个数字"，而是"跑完能被人从文件里重新算出来"。

---

## 10. 怎么跑、怎么读

```powershell
# 冒烟：假数据，只验证训练循环能跑通（patience=3）
python -m src.dl.train

# 正式：4 组 = cnn/vit × 1992/2021，含内层划分、栅格、汇总与复算断言
python scripts/run_n4_v2.py

# 用例：早停判定、增强可复现、类别权重、交付契约
pytest tests/test_train.py tests/test_runner.py tests/test_inner_split.py -v
```

读日志时看三行即可判断一次训练是否正常：

1. `inner_train=268 / inner_val=68（早停），官方 valid=144 仅最终评价` —— 划分正确；
2. `epoch ... train=... val=...` —— 两条损失是否同时下降；
3. `早停于 epoch N` 与 `完成：OA=... Kappa=...` —— 早停与最终精度。

---

## 常见坑

| 坑                                         | 症状                          | 解法                                    |
| ------------------------------------------ | ----------------------------- | --------------------------------------- |
| 用官方 valid 早停后又用它报精度            | 精度虚高                      | v2 口径：inner_val 早停，valid 只评一次 |
| 忘 `zero_grad()`                         | loss 不降或乱跳               | 每批第一步清梯度                        |
| 标签 1-based 喂给 CrossEntropy             | `Target 4 is out of bounds` | 读入后减 1（`dataset.py` 已做）       |
| 忘 `model.eval()`                        | 验证结果不稳定                | 验证前切模式                            |
| 验证集做增强                               | 指标每次不同                  | 只增强 inner_train                      |
| 模型/数据设备不一致                        | `Expected all tensors ...`  | 统一 `.to(device)`                    |
| 每轮重新建模型                             | 只学了最后一轮                | 模型在循环外创建                        |
| 拿 `train.py` 的 `patience=3` 当正式值 | 早停过早                      | 正式用 `run_n4_v2` 的 10              |

---

## 动手练习

1. 跑 `python -m src.dl.train`，记录早停发生在第几轮；把 `patience` 改成 1 再跑，观察是否提前停。
2. 跑 `pytest tests/test_inner_split.py -v`，找到"无交集"那条用例，说清它防的是什么。
3. 打开 `log/N4_v2/cnn_1992/metrics.json`，指出 `inner_best_epoch` 与 `official_valid_OA` 分别来自哪里。
4. 回答：为什么 `optimizer.step()` 必须在 `loss.backward()` 之后？
