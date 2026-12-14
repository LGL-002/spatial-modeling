A-S5 独立核查 · 1992 过渡带抽样框 v1_B
========================================================
生成方：成员B（唐磊）  日期：2026-12-07  随机种子：42

一、目的
  为 1992 城镇—耕地过渡带的精度争议提供独立核查样本，交成员A 判读后
  计算城镇 UA/PA 及 Wilson 95% 置信区间，与现有结果并列报告。

二、抽样框构建口径（全部可复现）
  - 概率面来源：N4 已交付的 CNN / ViT 权重对 1992 14 维特征堆栈做
    softmax 推理（与 N4 分类同源、同归一化统计、同边界裁剪）。
  - 过渡带候选 = CNN 过渡 ∪ ViT 过渡 ∪ 两模型硬分类分歧；其中“过渡”定义为
    城镇概率 ∈ [0.4, 0.7]
    或 top1−top2 置信间隔 < 0.2。
  - 排除：边界外像元；高置信水域（任一模型 P(water) > 0.9）；
    与 480 个样本点（含 144 valid）距离 < 100.0 m 的像元
    （不复用原验证点）。
  - 分层：urban（任一模型预测城镇）/ cropland（任一预测耕地且无城镇）/ other。
  - 抽样：点间最小间距 [200.0, 150.0, 100.0] m（逐级降级），目标
    {'urban': 30, 'cropland': 30, 'other': 20}，random_state=42。

三、产物清单
  as5_sampling_frame_1992_v1_B.csv   — 80 个待判读点（主交付物）
  as5_candidate_pool_1992_v1_B.csv   — 过渡带候选全集（A 可二次抽样）
  as5_summary_1992_v1_B.json         — 数量与参数汇总
  prob_urban_cnn_1992.tif            — CNN 城镇概率面（float32）
  prob_urban_vit_1992.tif            — ViT 城镇概率面（float32）
  prob_margin_cnn_1992.tif           — CNN 置信间隔（越小越不确定）
  prob_margin_vit_1992.tif           — ViT 置信间隔
  transition_mask_1992.tif           — 3 波段：[CNN过渡, ViT过渡, 分歧]
  quicklook_1992.png                 — 抽样框速览图

四、抽样框 CSV 字段说明
  sample_id       唯一编号 as5_1992_NNN
  stratum         urban / cropland / other
  pixel_row/col   像元行列（对应特征堆栈）
  x_32648/y_32648 投影坐标（EPSG:32648，米）
  cnn_pred/vit_pred        两模型 1-based 预测（1城镇 2植被 3耕地 4水域）
  cnn_prob_urban/vit_prob_urban  城镇 softmax 概率
  cnn_margin/vit_margin    置信间隔 top1−top2

五、数量汇总
  有效像元: 621849
  候选池: 272740 → 排除 <100.0m 后 264264
  抽样框总数: 80
  urban:    目标 30 / 池 147173 / 选中 30（间距 200.0 m）
  cropland: 目标 30 / 池 96211 / 选中 30（间距 200.0 m）
  other:    目标 20 / 池 20638 / 选中 20（间距 200.0 m）

六、成员A 使用说明
  1. 仅对 as5_sampling_frame_1992_v1_B.csv 的 80 点做独立人工判读
     （建议结合 Google Earth 历史影像 / 1992 原始影像）；
  2. 不要参考 cnn_pred / vit_pred / 概率列做判读（避免偏倚），判读完成后再比对；
  3. 输出城镇 UA/PA 与 Wilson 95% CI，与现有 71.4%（N3 RF）并列；
  4. 若 A 需调整样本量，可用 as5_candidate_pool_1992_v1_B.csv 同口径二次抽样。

七、约束与边界（已遵守）
  - 未改动 N1 特征堆栈、N2 样本 v1_B 等锁定数据；
  - 未用验证集调参；概率面仅用于定位过渡带，不参与模型训练；
  - samples_v2_B 纹理样本未混入；
  - 桌面数据包与工作区 result/as5/ 内容一致。
