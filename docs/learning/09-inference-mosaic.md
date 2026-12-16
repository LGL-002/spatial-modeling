# 09 · 推理与拼接：把模型变成一张分类图

> 模型只认 9×9 的小块，但你要的是一整幅龙泉驿区的分类图。
> 本篇讲正式链路：**逐像元滑窗推理 → 边界掩膜 → 特征 NoData 掩膜 → 写出 GeoTIFF**。
> 对应代码：[infer.py](../../src/dl/infer.py)。

---

## 1. 整体链路

```
特征堆栈 (14, H, W)
   ↓ 逐期 Min-Max 归一化（-9999/NaN 先填 vmin）
归一化堆栈 (14, H, W)
   ↓ 以每个像元为中心切 9×9，分批前向
每像元 4 个概率 → argmax → +1
预测图 (H, W)，取值 1/2/3/4
   ↓ 行政边界掩膜（边界外置 0）
   ↓ 特征 NoData 掩膜（任一波段无效则置 0）
GeoTIFF（EPSG:32648，uint8，nodata=0）
```

核心矛盾：模型要"块"，地图要"整幅"。滑窗就是连接两者的桥。

**正式入口**：[infer.py#L463-L532](../../src/dl/infer.py#L463-L532)（`predict_raster`）
负责把上面五步串起来，默认产物 `result/classify/classify_{period}_{model}_{version}.tif`。

---

## 2. 逐像元推理：`sliding_window_view` 而不是双层循环

**对应代码**：[infer.py#L274-L330](../../src/dl/infer.py#L274-L330)（`predict_array`）

```python
padded = np.pad(norm_stack, ((0, 0), (half, half), (half, half)),
                mode="constant", constant_values=0.0)
windows = sliding_window_view(padded, (patch_size, patch_size), axis=(1, 2))
...
batch = windows[:, rows, cols].transpose(1, 0, 2, 3)
preds = model(tensor).argmax(dim=1).cpu().numpy()
pred_map[rows, cols] = preds + 1
```

三个要点：

1. **先补边**（half=4），保证最边上的像元也能取到完整 9×9 窗口；
   归一化后 `vmin → 0`，所以补 0 等价于"无信息"。
2. `sliding_window_view` 只生成**视图**，不物化 `(H*W, 14, 9, 9)` 的巨大数组；
   每批再用 fancy indexing 取 `(C, n, p, p)` 并转置成 `(n, C, p, p)`。
3. `argmax(dim=1) + 1` 把 0~3 转回业务编码 1~4。**忘了 +1，整幅图会整体错一位。**

> 为什么不用双层循环逐块写回？早期骨架 `sliding_infer` 是"按块写回、后写覆盖"，
> 块边界处预测不一致。正式口径改为**每个像元独立取中心块**，不存在重叠覆盖问题。

---

## 3. 概率面与置信间隔（可选）

**对应代码**：[infer.py#L333-L384](../../src/dl/infer.py#L333-L384)（`predict_probability_array`）

```python
probs = F.softmax(model(tensor), dim=1)
pred_map = prob_map.argmax(axis=0) + 1
sorted_p = np.sort(prob_map, axis=0)
margin_map = sorted_p[-1] - sorted_p[-2]      # top1 - top2
```

`margin` 越小说明模型越犹豫，可用于挑"可疑图斑"做人工复核，也用于 A-S5 的抽样框
（`result/as5/`）。它与 `predict_array` 共用同一套滑窗与归一化，保证概率与硬分类同源。

---

## 4. 两层掩膜：边界与特征 NoData

### 4.1 行政边界掩膜

**对应代码**：[infer.py#L387-L416](../../src/dl/infer.py#L387-L416)（`apply_boundary_mask`）

```python
inside = rasterio.features.geometry_mask(
    gdf.geometry, out_shape=pred_map.shape,
    transform=transform, invert=True, all_touched=False)
out[~inside] = 0
```

边界外不是"别的地物"，而是"不研究"，所以置 0（未分类/NoData），不能当成某个类别统计。

### 4.2 特征 NoData 掩膜（v2 的关键修复）

**对应代码**：[infer.py#L419-L439](../../src/dl/infer.py#L419-L439)（`apply_feature_nodata_mask`）

```python
finite = np.isfinite(stack).all(axis=0)
below = (stack <= nodata_value).any(axis=0)     # 默认 -9000
out[below | ~finite] = 0
```

为什么必须加这一层：v1 中 2021 期边界内约 **10,794 个**特征堆栈 -9999 像元，
归一化时被填成 `vmin`（即 0），模型仍会给它们一个"看起来正常"的类别。
v2 在预测后把这些像元明确置 0，避免"无数据被当成有数据"。
1992 期没有这个问题。

> 顺序不能反：先边界、后特征，最后一起写盘。掩膜只改输出值，不重新推理。

---

## 5. 栅格对齐：从数组到 GeoTIFF

**对应代码**：[infer.py#L442-L460](../../src/dl/infer.py#L442-L460)（`write_prediction_raster`）

```python
with rasterio.open(reference_tif) as src:
    profile = src.profile.copy()
profile.update(driver="GTiff", count=1, dtype="uint8", nodata=0, compress="lzw")
with rasterio.open(out_path, "w", **profile) as dst:
    dst.write(pred_map.astype("uint8"), 1)
```

一个 numpy 数组只是数字，**不含任何地理信息**。要能和行政边界叠合，必须继承三样：

| 要素                      | 作用                                        | 从哪来            |
| ------------------------- | ------------------------------------------- | ----------------- |
| `transform`（仿射变换） | 定义第 (0,0) 像元左上角的地理坐标与像元大小 | 参考特征堆栈 TIFF |
| `crs`                   | 坐标系，本项目锁定 **EPSG:32648**     | 同上              |
| `nodata`                | 无效值，本项目输出约定 **0**          | 项目约定          |

**易错点**：数组第 0 行对应图像最上面（北），而地理 y 轴向上为正，所以 `transform.e` 是负数。

**两期分辨率不同**：1992 期 30 m、2021 期 15 m。做变化检测前必须先重采样到同一网格，
不能直接把两张不同分辨率的图逐像元相减。

---

## 6. 精度指标：拼完之后怎么评

拼接完成不等于可信，必须用官方 valid 的 144 个点算混淆矩阵：

| 指标    | 含义                             | 本项目线                  |
| ------- | -------------------------------- | ------------------------- |
| OA      | 总体精度 = 预测对的比例          | 达标 > 75%，目标 ≥ 80%   |
| Kappa   | 扣除"随机猜也能对"的部分后的精度 | 达标 > 0.70，目标 ≥ 0.75 |
| PA / UA | 每类的生产者/用户精度            | 分档看                    |
| F1      | PA 与 UA 的调和平均              | 分档看                    |

指标计算在 [metrics.py](../../src/dl/metrics.py)，五模型对比属于 N5；
本轮 N5 v1 复核已完成数值与 MD5 检查，签署状态以 `docs/handoff/N5/` 记录为准。

---

## 7. 怎么跑、怎么验

```powershell
# 冒烟：假图 60×80，验证形状、值域、全覆盖（不打印，只断言）
python -m src.dl.infer

# 正式单组推理（v2 权重）
python -m src.dl.infer --period 2021 --model vit --samples-version v2_B

# 用例：形状、取值、掩膜、GeoTIFF 往返
pytest tests/test_infer.py -v
```

写出后建议核对三件事：

1. `CRS = EPSG:32648`、与街道边界叠合无偏移；
2. 类别码只出现 1/2/3/4 与 0；
3. 2021 v2 有效像元比 v1 少约 10,794（`scripts/run_n4_v2.py::compare_effective_pixels` 会打印）。

---

## 8. 常见坑

| 坑                           | 症状                                                | 解法                                 |
| ---------------------------- | --------------------------------------------------- | ------------------------------------ |
| 忘 `pred + 1`              | 类别整体偏一位，城镇变植被                          | 写回时统一加 1                       |
| GPU 张量直接 `.numpy()`    | `Can't call numpy() on Tensor that requires grad` | 先 `.cpu()`（并在 `no_grad` 下） |
| 把 0 当类别统计              | 精度虚低                                            | 先识别空洞/NoData                    |
| 忘 `model.eval()`          | 结果带随机性                                        | 推理前切 eval 模式                   |
| 不叠特征 NoData 掩膜         | 2021 有效像元虚高约 1 万                            | 用 `mask_feature_nodata=True`      |
| 只输出数组不带 transform     | QGIS 打开位置错乱                                   | 继承参考 TIFF 的 profile             |
| 两期分辨率不一致就做变化检测 | 像元对不上                                          | 先重采样到同一网格                   |

---

## 全流程回顾

把 04—09 串起来就是完整链路：

```
04 Python 写法 → 05 邻域块 (C,H,W) → 06 CNN → 07 ViT
   → 08 训练/内层早停 → 09 推理/掩膜/出图
```

数据与模型都已就位，真正需要改的只有两类东西：

1. 换期次或换模型：改 `--period` / `--model`，不要改代码；
2. 换样本版本做对照实验：用 `--samples-version v2_B`（纹理采样对照），
   但**不能与官方 v1 样本混训**，二者点集不相交。

其余代码（模型、训练循环、推理与掩膜）不需要动——这就是"骨架先跑通、再逐步填实"的意义。
