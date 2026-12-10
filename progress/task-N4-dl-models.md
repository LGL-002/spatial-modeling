# 任务清单 · N4 CNN / ViT 正式训练与推理

> 任务编号：N4-dl-models
> 指导文件：`progress/guidance/N4-dl-framework-guidance.md`（框架预研）+ `docs/项目复现演示步骤.md`（N4 交付口径）
> 创建日期：2026-12-06
> 状态：🟢 执行完成，待 N5 联合对比

---

## 步骤打勾清单

### A. 代码准备

| 子步骤 | 内容 | 状态 | 备注 |
|---|---|---|---|
| A1 | `runner.py` 支持 `cnn` / `vit` 模型选择（`transformer` 为 vit 别名，交付名统一归一化为 vit） | ✅ | `build_model` 统一训练与推理结构；`normalize_model_name` 保证命名一致 |
| A2 | `run_n4` 按约定落盘权重、精度与训练记录 | ✅ | 权重 → `result/classify/`，精度 → `result/accuracy/`，记录 → `log/N4/` |
| A3 | `infer.py` 增加整图逐像元推理、边界裁剪与 GeoTIFF 写出 | ✅ | `predict_array` / `apply_boundary_mask` / `write_prediction_raster` |
| A4 | 新增训练与推理驱动脚本 | ✅ | `scripts/run_n4_models.py`、`python -m src.dl.infer` |

### B. 训练（v1_B，冻结超参）

| 子步骤 | 内容 | 状态 | 备注 |
|---|---|---|---|
| B1 | CNN 1992 | ✅ | OA=0.701389 / Kappa=0.601852 / best_epoch=10 |
| B2 | CNN 2021 | ✅ | OA=0.958333 / Kappa=0.944444 / best_epoch=26 |
| B3 | ViT 1992 | ✅ | OA=0.729167 / Kappa=0.638889 / best_epoch=16 |
| B4 | ViT 2021 | ✅ | OA=0.979167 / Kappa=0.972222 / best_epoch=39 |

### C. 推理栅格

| 子步骤 | 内容 | 状态 | 备注 |
|---|---|---|---|
| C1 | `classify_1992_cnn_v1_B.tif` | ✅ | EPSG:32648，30 m，nodata=0，有效 621,849 |
| C2 | `classify_2021_cnn_v1_B.tif` | ✅ | EPSG:32648，15 m，nodata=0，有效 2,487,385 |
| C3 | `classify_1992_vit_v1_B.tif` | ✅ | EPSG:32648，30 m，nodata=0，有效 621,849 |
| C4 | `classify_2021_vit_v1_B.tif` | ✅ | EPSG:32648，15 m，nodata=0，有效 2,487,385 |

### D. 质量与留痕

| 子步骤 | 内容 | 状态 | 备注 |
|---|---|---|---|
| D1 | 混淆矩阵 CSV 按 A 侧 0—4 + 合计口径 | ✅ | 已修正 class 0 行列错位并加回归用例 |
| D2 | 模型卡与训练记录 | ✅ | `log/N4/{model}_{period}/model_card.md` |
| D3 | 全量测试 | ✅ | `pytest tests -q` → 239 passed / 4 skipped |
| D4 | 交接 ReadMe | ✅ | `docs/handoff/N4/readme_n4_v1_B.txt` |

---

## 验收标准对照

| 编号 | 标准 | 状态 | 说明 |
|---|---|---|---|
| F-1 | CNN 与 ViT 两期均完成训练 | ✅ | 4 组权重与训练记录齐全（含增强+类别加权，落盘 run_config） |
| F-2 | 精度按同一验证集（v1_B valid n=144）评价 | ✅ | 分层 7:3、seed=42，与 N2/N3 同口径 |
| F-3 | 推理栅格 CRS=EPSG:32648、与特征堆栈同网格 | ✅ | transform/尺寸与参考 TIFF 完全一致 |
| F-4 | 类别码 1/2/3/4，边界外 nodata=0 | ✅ | 有效像元数与行政边界面积一致 |
| F-5 | 可复现：超参、seed、数据、环境落盘 | ✅ | `run_config.json` + `model_card.md` |
| F-6 | 测试覆盖新增训练/推理入口 | ✅ | `test_runner.py` / `test_infer.py` |

---

## 结果摘要（v1_B 验证集）

| 期次 | 模型 | OA | Kappa | macro-F1 | best epoch | 达标情况 |
|---|---|---|---|---|---|---|
| 1992 | CNN | 0.701389 | 0.601852 | 0.694747 | 10 | 未达达标线 |
| 1992 | ViT | 0.729167 | 0.638889 | 0.724950 | 16 | 未达达标线 |
| 2021 | CNN | 0.958333 | 0.944444 | 0.958301 | 26 | 达目标线 |
| 2021 | ViT | 0.979167 | 0.972222 | 0.979163 | 39 | 达目标线 |

1992 主要误差：城镇—耕地混淆（耕地 F1 CNN≈0.45 / ViT≈0.48），受 30 m 较粗分辨率限制；与 N3 RF 的 1992 城镇 UA 偏低属同一类难点，1992 城镇限制口径由 A-S5 承接。本结果如实报告，留待 N5 与 A 侧模型并列对比。

---

## 待办

- [ ] N5 与 A 的 RF/XGBoost/Stacking 合并，产出五模型 `modelCompare` 表
- [ ] N4 交接由成员A 按三项检查签收（CRS / 字段与波段 / 数值范围与 NoData）
- [ ] 权重 `.pt` 不进 Git，交接时按 ReadMe 提供副本或网盘链接
