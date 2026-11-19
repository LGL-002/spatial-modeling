# A-S3 参数表 v1（S3-1 拍板记录）

> 任务：A-S3 十四维特征堆栈　｜　步骤：S3-1　｜　负责人：成员A 贺靖洋
> 日期：2026-11-19　｜　节点：N1　｜　状态：成员A 已拍板，成员B 已复核（2026-11-19 电子确认）
> 证据日志：[log/A-S3_params_v1_A.txt](../log/A-S3_params_v1_A.txt)

## 一、四项参数决定

| 序号 | 参数 | 拍板值 | 落选候选与原因 |
| --- | --- | --- | --- |
| 1 | NIR 线性拉伸上下界 | 下界 0.00，上界 0.50（反射率）；两期共用同一区间 | 0—0.6 与 0—0.8 的量化步长更粗，纹理层次减少；0—1.0 步长 0.0323，典型 NIR 仅占约 6 级；按分位数分期拉伸会破坏两期可比性 |
| 2 | GLCM 四项波段映射 | `GLCM_CON`←`NIR_contrast`、`GLCM_ENT`←`NIR_ent`、`GLCM_HOM`←`NIR_idm`、`GLCM_VAR`←`NIR_var`；调用 `glcmTexture({size: 1, average: true})` | 截图 S3-3 的 `glcmTexture(3)` 按“3×3 窗口”语义解释；GEE 中 `size=3` 实为 7×7（210 m），与约定 4.2 及两期 90 m 同窗口冲突，不采用 |
| 3 | NoData 表示 | `-9999`，float32，14 个波段统一；GeoTIFF 写 `nodata=-9999` | 0 会与有效零反射率、GLCM 方差/对比度真零混淆；NaN 不在约定 3.4 的可选值内，且 GEE 导出不写 nodata 标记 |
| 4 | 2021 期 GLCM 重采样 | 最近邻（nearest），30 m 计算后输出到 15 m；用 `reproject` 固定 30 m 计算网格，GEE `resample()` 不接受 nearest，按默认最近邻实现 | 双线性与三次卷积会产生原始 GLCM 不存在的中间值，削减纹理对比并使方差失真 |

## 二、实测依据

### 2.1 GEE 波段映射实测

2026-11-19 在 GEE 项目 `gee-rs-lqy`、earthengine-api 1.7.50 下，以单波段 `NIR` 整型影像调用 `glcmTexture`，实测结果如下。

| 调用 | 输出波段数 | 与 S3-1 相关的波段名 |
| --- | --- | --- |
| `glcmTexture({size: 1, average: true})` | 18 | `NIR_contrast`、`NIR_ent`、`NIR_idm`、`NIR_var` |
| `glcmTexture({size: 3, average: true})` | 18 | 波段名同上，但窗口为 7×7 |
| `glcmTexture({size: 1, average: false})` | 72 | 每个方向 18 个，方向后缀形如 `_−1_−1` |

补充实测：浮点输入触发 `EEException: Image.glcmTexture: Only 32-bit or smaller integer types are currently supported.`。因此 NIR 必须先量化为整型，再做纹理计算。

### 2.2 两期 30 m NIR 统计

统计对象为 `1992_L5_sr_v1_A.tif` 与 `2021_L8_sr_v1_A.tif` 的第 4 波段，按有限值统计。

| 期次 | 有效像元 | 最小 | p1 | p2 | 中位数 | p98 | p99 | 最大 |
| --- | ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: |
| 1992 | 624,673 | 0.0660 | 0.1372 | 0.1774 | 0.2861 | 0.3584 | 0.3695 | 0.4651 |
| 2021 | 624,515 | 0.0180 | 0.0615 | 0.1002 | 0.2210 | 0.2998 | 0.3134 | 0.7541 |

候选上界的饱和像元数：

| 上界 | 1992 超过上界 | 2021 超过上界 |
| --- | ---: | ---: |
| 0.4 | 869（0.1391%） | 470（0.0753%） |
| 0.5 | 0（0.0000%） | 19（0.0030%） |
| 0.6 | 0（0.0000%） | 4（0.0006%） |
| 0.8 | 0（0.0000%） | 0（0.0000%） |

选择 0—0.5 的依据：1992 期无饱和；2021 期仅 19 个像元饱和，占有效像元的 0.0030%，且这些像元位于 NIR 分布的最右尾。0.5 对应的量化步长为 0.5 ÷ 31 ≈ 0.0161，典型 NIR 区间（约 0.1—0.35）可占用约 15 级，优于 0—0.6、0—0.8 与 0—1.0。

## 三、执行口径

### 3.1 NIR 量化

对两期 30 m NIR 使用同一公式：

```text
q = clamp(round(NIR / 0.50 × 31), 0, 31)
```

GEE 表达式：

```javascript
var q = nir.clamp(0, 0.5).divide(0.5).multiply(31).round().toInt();
```

`q` 为 0—31 的整型，满足 `glcmTexture` 的整型输入要求。小于 0 的值截断到 0，大于 0.5 的值截断到 0.5 并量化为 31。

### 3.2 GLCM 计算与命名

```javascript
var tex = q.rename('NIR').glcmTexture({size: 1, average: true});
var four = tex.select(
  ['NIR_contrast', 'NIR_ent', 'NIR_idm', 'NIR_var'],
  ['GLCM_CON', 'GLCM_ENT', 'GLCM_HOM', 'GLCM_VAR']
);
```

- 输入波段必须先重命名为 `NIR`，否则输出前缀随输入波段名变化。
- `size: 1` 对应 3×3 窗口；`size: 3` 对应 7×7，不使用。
- `average: true` 对四个方向求平均，显式写出，不依赖默认值。
- 四项语义：`contrast` 为对比度，`ent` 为熵，`idm` 为逆差矩（同质性），`var` 为方差。
- 计算网格必须用 `reproject` 固定 30 m。实测 `setDefaultProjection` 只改元数据，`reduceRegion(scale=90)` 会在 90 m 网格重算 GLCM：同一小试验区对比度均值在 30 m 网格为 3.4832、90 m 网格为 5.4647；`reproject` 后 90 m 统计为 3.5383，与 30 m 网格一致。

### 3.3 2021 期重采样

- GLCM 输入取 `2021_L8_sr_v1_A.tif` 的 30 m NIR，不取 15 m 融合影像；理由：约定 4.2 要求在 30 m 网格计算，融合产品为 15 m 且已截断到 [0, 1]，再降采样会引入二次重采样误差。
- 计算完成后用 `reproject` 固定 30 m 计算网格，保持 GEE 默认最近邻重采样，导出到 15 m：

```javascript
var tex30 = four.reproject(ee.Projection('EPSG:32648').atScale(30));
// GEE 的 resample() 只接受 bilinear/bicubic；最近邻是默认行为，故不调用 resample。
```

- `reproject` 是锁定计算网格的必要步骤；只写 `setDefaultProjection` 会让 15 m 导出在 15 m 网格重算纹理，3×3 窗口退化为 45 m。

- 实测确认：`Image.resample('nearest')` 报 `Invalid interpolation mode: nearest`，因此最近邻只能通过默认行为实现，不能显式传参。
- 3×3 窗口在 30 m 网格上对应 90 m 地面距离；最近邻把每个 30 m 纹理像元复制为 2×2 个 15 m 像元，不生成中间值。
- 1992 期保持 30 m，不做重采样。

### 3.4 NoData 写入

- 在十四维堆栈组装完成后统一执行 `unmask(-9999, sameFootprint: false)`，导出时设 `formatOptions: {noData: -9999}`。
- 不在 GLCM 计算前写入 -9999，避免无效值进入纹理统计。
- 无效范围包括边界外与云掩膜残留；有效比例以 S3-8 校验值为准，S2 实测约 65%。
- 下游读取须用 `masked=True` 或 `arr != -9999` 判断有效像元；不能再只用 `np.isfinite`，因为 -9999 是有限值。

## 四、对后续步骤的约束

| 步骤 | 约束 |
| --- | --- |
| S3-2 | 四个指数按约定 4.1 计算，不参与 NIR 拉伸；指数保留 float32 |
| S3-3 | 使用本文 3.1、3.2 的量化与调用参数；四项纹理在 30 m 网格计算 |
| S3-4 | 仅对 2021 期四项纹理使用默认最近邻，导出网格为 15 m |
| S3-5 | 按 1—14 顺序组装；第 11—14 列名称固定为 `GLCM_CON`、`GLCM_ENT`、`GLCM_HOM`、`GLCM_VAR` |
| S3-6 | 1992 期导出 30 m，2021 期导出 15 m；两期均 14 波段 |
| S3-8 | 校验 14 波段顺序、CRS、分辨率、值域与 `nodata=-9999` |
| S3-9 | ReadMe 逐列写明本文四项参数与量化公式 |

## 五、事实与判断

可验证事实：GEE 波段名、波段数与浮点输入报错来自 2026-11-19 本机实测，日志见 `log/A-S3_params_v1_A.txt`；`size=1` 对应 3×3、`size=3` 对应 7×7 来自 GEE 官方 API 文档；`resample('nearest')` 报 `Invalid interpolation mode: nearest`，最近邻须依赖默认行为；`setDefaultProjection` 不锁定计算网格，90 m 统计会把 GLCM 重算为 90 m 窗口，`reproject` 后恢复 30 m 口径；两期 NIR 分位数与饱和像元数由 `data/processed/` 两份 30 m 栅格直接统计；NoData 可选值与 14 维顺序来自《数据与接口约定 v1》3.4、4.2。

个人判断：选择 0—0.5、-9999、最近邻、`size=1` 与 `average=true` 属本项目工程决策；把截图中的 `glcmTexture(3)` 解释为“3×3 窗口”而非字面 `size=3`，也是本项目对约定 4.2 的口径选择，不是 GEE 的强制规定。

## 六、依据

第10组. 《数据与接口约定 v1》. 2026. DOCX.

第10组. 《工程实践3总体设计方案》. 2026. DOCX.

Google. "ee.Image.glcmTexture." *Google Earth Engine API Documentation*, Google, 13 Oct. 2026, https://developers.google.com/earth-engine/apidocs/ee-image-glcmtexture. Accessed 19 Nov. 2026.

Google. "Export.image.toDrive." *Google Earth Engine API Documentation*, Google, 10 June 2026, https://developers.google.com/earth-engine/apidocs/export-image-todrive. Accessed 19 Nov. 2026.

## 七、签署

| 角色 | 姓名 | 确认事项 | 签署日期 |
| --- | --- | --- | --- |
| 执行者 | 贺靖洋 | 四项参数拍板、证据与执行口径 | 2026-11-19 |
| 复核 | 唐磊 | 参数口径与接口一致性 | 2026-11-19（电子确认） |
