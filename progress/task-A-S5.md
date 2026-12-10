# 任务清单 · A-S5 1992 过渡带独立核查抽样框生成

> 任务编号：A-S5
> 上位裁定：N3 已裁定 1992 精度不足属 30 m 分辨率下村镇—农田过渡带光谱重叠，不补点 / 不改 valid 标签 / 不用验证集调参；1992 城镇限制口径转 A-S5 独立核查。
> 创建日期：2026-12-07
> 状态：🟢 抽样框已生成并交付桌面，待成员 A 人工判读

---

## 一、背景与口径

- **问题**：1992 期（30 m Landsat 5）城镇—耕地过渡带混合像元导致 N3/N4 城镇 UA 偏低（N3 验证集 12 个错分点全为城镇↔耕地）；2021 期 15 m 融合近满分，印证是分辨率差异而非标签或代码错误。
- **方案 A**：不改动 N1/N2/N3/N4 任何锁定产物与标签，独立生成一个「过渡带抽样框」交成员 A 人工判读，用独立样本估计 1992 过渡带分类正确率，作为报告已知限制的量化证据。
- **概率面来源**：N4 已交付 CNN + ViT 权重，对 1992 特征堆栈本地推理 softmax（A 侧 RF 概率面未交付，故用 CNN/ViT 双模型取并集 + 分歧）。
- **抽样规模**（已与用户确认）：总 80 点 = 城镇过渡 30 + 耕地过渡 30 + 其他过渡 20。

---

## 二、步骤打勾清单

| 子步骤 | 内容 | 状态 | 备注 |
|---|---|---|---|
| 1 | `infer.py` 新增 `predict_probability_array`：返回 softmax prob_map / margin_map / pred_map，与硬分类同源 | ✅ | 与 `predict_array` 共用滑窗与归一化口径 |
| 2 | 新建纯函数模块 `src/dl/as5_frame.py` | ✅ | numpy only，不依赖 rasterio/torch/geopandas；含 transition / disagreement / 候选池 / 分层 / 排除 / 最小间距抽样 |
| 3 | `tests/test_as5_frame.py` 覆盖正常/边界/异常三类 | ✅ | 28 用例，`random_state=42`，全部通过 |
| 4 | 新建编排脚本 `scripts/build_as5_sampling_frame.py` | ✅ | 概率推理 → 候选池 → 排除 → 分层抽样 → 写栅格/CSV/图/ReadMe → 复制桌面 |
| 5 | 运行脚本生成产物 | ✅ | 候选池 272,740 → 排除后 264,264 → 选中 80 |
| 6 | 桌面打包并校验与工作区一致 | ✅ | `C:\Users\MR\Desktop\A-S5_sampling_frame_v1_B\` 10 个文件齐全且一致 |
| 7 | 全量测试不破坏既有 | ✅ | `pytest tests -q` → 267 passed / 4 skipped |

---

## 三、方法参数（全部落盘于 summary JSON）

| 参数 | 值 |
|---|---|
| 期次 / 样本版本 / 种子 | 1992 / v1_B / 42 |
| 过渡带定义 | CNN 或 ViT 各自 `prob_urban ∈ [0.4, 0.7]` 且 `margin < 0.2`，**或** 两模型硬预测分歧 |
| 高置信水域排除 | 两模型 water prob ≥ 0.9 的像元不进候选池 |
| 距已有样本排除 | 距 480 个样本点 < 100 m 的候选剔除（cKDTree + cdist 双校验，不一致即抛错不落盘） |
| 层内最小间距 | 200 m（首档即满足，未降级到 150/100） |
| 跨层全局最小间距 | 100 m 下限（实际选中点全局最近邻 268.3 m） |
| 分层目标 | urban 30 / cropland 30 / other 20 |

---

## 四、已发生（脚本真实产物，可核验）

- 候选池像元：272,740（cnn_trans=245,978 / vit_trans=185,314 / disagree=79,145，排除高置信水域后）
- 排除 <100 m 后保留：264,264（cKDTree 与 cdist 结果一致）
- 抽样框：80 点 = urban 30 + cropland 30 + other 20
- 全局最近邻：268.3 m（无任何两点 < 200 m）
- 选中点距 480 样本点最近：127.3 m（均 ≥ 100 m）
- 栅格 CRS：WKT 含 UTM zone 48N，分辨率 30 m，nodata=0（`to_epsg()` 因本机 PROJ 版本不匹配返回 None，属已知环境假象，WKT 与 transform 正确）

---

## 五、产物清单

**工作区**：`result/as5/A-S5_sampling_frame_v1_B/`
**桌面副本（交付 A）**：`C:\Users\MR\Desktop\A-S5_sampling_frame_v1_B\`（内容与工作区逐文件一致）

| 文件 | 说明 |
|---|---|
| `as5_sampling_frame_1992_v1_B.csv` | **主交付物**，80 点，含 sample_id / stratum / pixel_row / pixel_col / x_32648 / y_32648 / cnn_pred / vit_pred / cnn_prob_urban / vit_prob_urban / cnn_margin / vit_margin |
| `as5_candidate_pool_1992_v1_B.csv` | 候选池全量 264,264 行，供 A 二次抽样或扩样 |
| `as5_summary_1992_v1_B.json` | 全部参数与数量汇总（含 global_min_spacing_m） |
| `prob_urban_cnn_1992.tif` / `prob_urban_vit_1992.tif` | 城镇 softmax 概率面，float32，nodata=0 |
| `prob_margin_cnn_1992.tif` / `prob_margin_vit_1992.tif` | top1−top2 间隔面，float32 |
| `transition_mask_1992.tif` | 3 波段 uint8：[CNN过渡, ViT过渡, 分歧]，nodata=0 |
| `quicklook_1992.png` | 速览图：过渡带背景 + 80 抽样点 + 480 排除点 |
| `README.txt` | 方法、字段说明、A 侧使用说明 |

---

## 六、验收对照

| 编号 | 标准 | 状态 | 说明 |
|---|---|---|---|
| V-1 | 抽样框总数 80（30/30/20） | ✅ | summary + CSV 核对一致 |
| V-2 | 无选中点与 480 样本距离 < 100 m | ✅ | 最近 127.3 m |
| V-3 | cKDTree 与 cdist 排除结果一致 | ✅ | 不一致即抛错，未触发 |
| V-4 | 栅格 CRS/分辨率/nodata 正确 | ✅ | UTM 48N / 30 m / nodata=0 |
| V-5 | 桌面副本与工作区一致 | ✅ | 10 文件逐名一致 |
| V-6 | 新增测试通过且不破坏既有 | ✅ | 267 passed / 4 skipped |

---

## 七、修复记录（本轮遇到的 bug）

| 问题 | 根因 | 修复 |
|---|---|---|
| 首跑候选池排除后保留 0 | `cKDTree.query(distance_upper_bound=100)` 无邻居时返回 `inf`，`keep` 误写为 `~np.isinf`（保留了 <100 m 的点），与 `exclude_near_points`（正确保留 ≥100 m）正好互补，交集为空 | 改为 `keep = np.isinf(...)`；并加硬校验：两法不一致即 `raise RuntimeError` 不落盘 |
| 跨层两点相距 94.87 m | 分层独立抽样未约束跨层间距 | 抽样循环累计已选坐标，后续层剔除距已选点 < 100 m 的候选；实际全局最近邻升至 268.3 m |

---

## 八、待成员 A 执行（人工，非本脚本范围）

- [ ] 对 `as5_sampling_frame_1992_v1_B.csv` 的 80 点逐点判读真值（建议用 1992 原始影像 + Google Earth 历史影像），回写 `true_label` 列（1/2/3/4）。
- [ ] 按 stratum 分层统计 A 的判读正确率，计算 95% 置信区间，作为 1992 过渡带分类可靠性的独立证据。
- [ ] 如某层样本不足，可从 `as5_candidate_pool_1992_v1_B.csv` 同口径补抽（仍需遵守 ≥100 m 排除与间距）。
- [ ] `1992_0360`（AI 辅助标签点）已列入复核清单，A 判读时一并确认。

---

## 九、未做 / 禁做（遵守裁定）

- 未改动 N1/N2/N3/N4 任何锁定数据、标签与权重。
- 未用验证集调参；未补发 samples v2；未混入 `samples_v2_B` 纹理样本。
- 未执行 git commit / push / tag（需用户许可）。
- 未编造 A 的判读结果与精度结论——判读与置信区间由 A 人工完成后回填。
