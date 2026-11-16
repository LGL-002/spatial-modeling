# 06 · 推理与拼接：把一块块预测拼回一张图

> 模型只认 9×9 的小块（约定 r5），但你要的是一整幅龙泉驿区的分类图。
> 本篇讲**滑窗推理 → 拼接 → 栅格对齐**这条链路。
> 对应代码：[infer.py](file:///e:/develop/engineering_pratice/program/spatial-modeling/src/dl/infer.py)

---

## 1. 整体思路

```
特征堆栈 (14, H, W)
   ↓ 以每个位置为中心切 9×9 块
一批批喂给模型 → 每块得到 1 个类别
   ↓ 写回对应位置
预测图 (H, W)，取值 1/2/3/4
   ↓ 加坐标系、裁剪到行政边界（待 A 数据）
GeoTIFF（EPSG:32648）
```

核心矛盾：模型要"块"，地图要"整幅"。滑窗就是连接两者的桥。

---

## 2. 滑窗：`stride` 决定重叠

**对应代码**：[infer.py#L21-L89](file:///e:/develop/engineering_pratice/program/spatial-modeling/src/dl/infer.py#L21-L89)（`sliding_infer`，滑窗循环在 [L55-L57](file:///e:/develop/engineering_pratice/program/spatial-modeling/src/dl/infer.py#L55-L57)）

```python
for y in range(0, H, stride):
    for x in range(0, W, stride):
        patch_corners.append((y, x))
```

| 参数 | 含义 | 例子（H=W=100，patch=9） |
|---|---|---|
| `patch_size` | 每块多大 | 9 |
| `stride` | 每次移动多远 | 9 → 不重叠，约 12×12=144 块 |
| | | 4 → 重叠 5 个像元，块数变 4 倍多 |

**为什么可以重叠**：重叠区的像元会被多个块预测，取"后写覆盖"（或投票）。重叠能减少"块边界处的割裂感"——因为块边缘的预测往往不如中心可靠（中心像元有完整邻域，边缘像元有一半是 padding）。

**为什么默认不重叠**：速度快、实现简单，骨架阶段够用。真实出图时建议改成 `stride = patch_size // 2`（本项目已提供 `sliding_infer_center` 支持这种模式）。

---

## 3. 批量推理：为什么要凑一批

**对应代码**：[infer.py#L59-L78](file:///e:/develop/engineering_pratice/program/spatial-modeling/src/dl/infer.py#L59-L78)（批量循环，`np.stack` 在 L74、`argmax` 在 L78）

```python
batch_size = 32
for start in range(0, n_total, batch_size):
    corners = patch_corners[start:start + batch_size]
    batch_patches = [extract_patch(stack, cy, cx, patch_size) for cy, cx in corners]
    batch_tensor = torch.from_numpy(np.stack(batch_patches)).to(device)
    logits = model(batch_tensor)                       # (n, 4)
    preds = logits.argmax(dim=1).cpu().numpy()         # (n,) 0-based
```

三个细节：

1. **`np.stack`** 把 32 个 `(14,9,9)` 叠成 `(32,14,9,9)`，一次前向算 32 块，GPU 利用率高。
2. **`.cpu().numpy()`**：GPU 上的张量不能直接转 numpy，必须先搬回 CPU。
3. **`argmax(dim=1)`**：在"类别"这一维取最大值的下标，得到 0~3。

整幅 200×200 大约 23×23=529 块，只需 17 个批次（batch=32）。

---

## 4. 写回：`pred + 1` 与边界裁剪

**对应代码**：[infer.py#L82-L87](file:///e:/develop/engineering_pratice/program/spatial-modeling/src/dl/infer.py#L82-L87)

```python
class_code = pred + 1                     # 0-based → 业务编码 1~4
y_end = min(cy + patch_size, H)           # 防止写越界
x_end = min(cx + patch_size, W)
pred_map[cy:y_end, cx:x_end] = class_code
```

- **`pred + 1`** 是最容易漏的一步。模型输出 `0,1,2,3`，而项目约定 `1 城镇 / 2 植被 / 3 耕地 / 4 水域`。忘了加 1，整幅图会整体错一位。
- **`min(..., H)`**：最后一块可能超出图边界（比如 H=60，从 54 开始切 9 会到 63，已经越界）。裁剪后只写图内 6 行，其余在推理时由 padding 补 0 参与计算。

---

## 5. 中心点模式与"空洞填充"

**对应代码**：[infer.py#L92-L162](file:///e:/develop/engineering_pratice/program/spatial-modeling/src/dl/infer.py#L92-L162)（`sliding_infer_center`；空洞填充 `distance_transform_edt` 在 [L155-L160](file:///e:/develop/engineering_pratice/program/spatial-modeling/src/dl/infer.py#L155-L160)）

以中心点为单位时，只往 `pred_map[cy, cx]` 写一个像元，于是**大部分像元没被写过（值为 0）**。解决办法：

```python
uncovered = pred_map == 0
distance, indices = distance_transform_edt(uncovered, return_indices=True)
pred_map[uncovered] = pred_map[tuple(indices[:, uncovered])]
```

`distance_transform_edt` 计算"每个空洞到最近的有值像元的距离和下标"，然后把最近的值复制过来（最近邻插值）。效果：图上不会出现大片 0，视觉和统计上都合理。

> 注意：`0` 在本项目语义里是"未分类/NoData"，所以"填充前先判断哪些是空洞"是必要的，不能直接把 0 当类别。

---

## 6. 栅格对齐：从数组到 GeoTIFF

**对应代码**：[infer.py#L168-L202](file:///e:/develop/engineering_pratice/program/spatial-modeling/src/dl/infer.py#L168-L202)（当前是 TODO 骨架）

一个 numpy 数组 `(H, W)` 只是数字，**不含任何地理信息**。要变成能和行政边界叠合的图，必须补三样：

| 要素 | 作用 | 从哪来 |
|---|---|---|
| `transform`（仿射变换） | 定义"第 (0,0) 个像元的左上角在地球上的坐标"和像元大小 | A 交付的特征堆栈 TIFF |
| `crs` | 坐标系，本项目锁定 **EPSG:32648**（UTM 48N） | 同上 |
| `nodata` | 无效值，本项目约定 0 | 项目约定 |

标准写法（待数据到位后启用）：

```python
with rasterio.open(ref_tif) as src:
    profile = src.profile.copy()
    profile.update(dtype="uint8", count=1, compress="lzw")
    with rasterio.open(out_tif, "w", **profile) as dst:
        dst.write(pred_map.astype("uint8"), 1)
```

然后按行政边界裁剪：

```python
boundary = gpd.read_file("data/raw/longquanyi_boundary_v1.shp")
with rasterio.open(out_tif) as src:
    clipped, clipped_transform = rasterio.mask.mask(src, boundary.geometry, crop=True)
```

**为什么必须对齐**：GIS 里两张图能不能叠合，取决于坐标原点和像元大小是否一致。1992 期 30m、2021 期 15m，两期**分辨率不同**，做变化检测前必须先重采样到同一网格。

**易错点**：数组的第 0 行对应**图像最上面**（北），而地理坐标 y 轴向上为正。`transform` 里的 `e`（y 方向像元大小）通常是**负数**，就是这个原因。

---

## 7. 精度指标：拼完之后怎么评

拼接完成后，用 A 的样本标签和预测值算混淆矩阵：

| 指标 | 含义 | 本项目线 |
|---|---|---|
| OA | 总体精度 = 预测对的比例 | 达标 > 75%，目标 ≥ 80% |
| Kappa | 扣除"随机猜也能对"的部分后的精度 | 达标 > 0.70，目标 ≥ 0.75 |
| PA / UA | 每类的生产者/用户精度 | 分档看 |
| F1 | PA 与 UA 的调和平均 | 分档看 |

这一步属于 N5 任务，本篇只交代"预测图出来后要干什么"。

---

## 8. 常见坑

| 坑 | 症状 | 解法 |
|---|---|---|
| 忘 `pred + 1` | 类别整体偏一位，城镇变植被 | 写回时统一加 1 |
| GPU 张量直接 `.numpy()` | `Can't call numpy() on Tensor that requires grad` | 先 `.cpu()` 再 `.detach().numpy()` |
| 写回越界 | `IndexError` 或尾部被覆盖 | `min(y+size, H)` 裁剪 |
| 把 0 当类别统计 | 精度虚低 | 先识别空洞/NoData |
| 忘 `model.eval()` | 结果带随机性 | 推理前切 eval 模式 |
| 直接输出数组不带 transform | QGIS 打开位置错乱 | 必须写 GeoTIFF 并继承参考 transform |
| 两期分辨率不一致就做变化检测 | 像元对不上 | 先重采样到同一网格 |

---

## 动手练习

1. 跑冒烟块与用例：

```powershell
python -m src.dl.infer         # 纯断言、无输出
pytest tests/test_infer.py -v  # 覆盖形状、取值范围、全图无空洞、非法输入
```

预期：`(14, 60, 80)` → 预测图 `(60, 80)`，全部像元都有类别（1..4），两种滑窗模式都通过。

2. 观察重叠带来的差异：把 `sliding_infer` 的 `stride` 从 9 改成 4，看块数变化（打印 `n_total` 即可）。

3. 验证 `argmax` 与 `+1`：

```python
import torch
logits = torch.tensor([[0.1, 0.2, 0.7, 0.0]])   # 第 2 号（0-based）分数最高
print(logits.argmax(1).item() + 1)              # 3 → 耕地
```

4. 思考题：如果 `H=12`、`patch=9`，从 `y=9` 开始的那一块只有 3 行在图内，模型看到的是"3 行真实 + 6 行补 0"。这样预测可靠吗？可以怎么改？（提示：滑窗起点不要超过 `H - patch_size`，或改用中心点模式）

---

## 全流程回顾

至此六篇串起来就是完整链路：

```
01 Python 写法 → 02 邻域块 (C,H,W) → 03 CNN / 04 ViT → 05 训练早停 → 06 推理拼接
```

数据到位后你只需改两处：

1. [data_patch.py#L130](file:///e:/develop/engineering_pratice/program/spatial-modeling/src/dl/data_patch.py#L130) 的 `load_feature_stack` 与 [data_patch.py#L170](file:///e:/develop/engineering_pratice/program/spatial-modeling/src/dl/data_patch.py#L170) 的 `load_samples`（替换假数据源）；
2. 训练时的数据划分换成 `stratify` 分层。

其余代码（模型、训练循环、推理拼接）**不需要改动**——这就是"骨架先跑通"的意义。
