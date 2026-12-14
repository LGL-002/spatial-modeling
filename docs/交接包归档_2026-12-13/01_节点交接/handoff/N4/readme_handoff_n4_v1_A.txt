N4 → N5 交接归档清单（ReadMe）
================================================
版本：v1　　负责人：成员A 贺靖洋　　日期：2026-12-09
用途：N4 交付包 n4_v1_B 的接收、三项检查、精度复核与归档说明
依据：`AGENTS.md` v7 §五/§六/§七；《数据与接口约定 v3》§4.3/§6/§7；
      `readme_handoff_n3_v1_A.txt` §三.5/§三.8；`docs/A-S5-回执_成员A_贺靖洋_2026-12-07.md` §三.2

一、归档目录内容（docs/handoff/N4/）
------------------------------------------------
文件名                                     字节数   MD5
readme_n4_v1_B.txt                          7,970   5BC8753C9769CACFEAFFC1BB57B60185
交付清单_MD5.txt                            5,125   DC089439CA397D8D54AB4AE7925D061B
给成员A_交付说明.txt                        3,320   D6E52AEE29F56237F99D8795593CED10
N4-验收_成员A_贺靖洋_2026-12-09.md         10,194   398C303294D8099487A93B3166C31F6E
readme_handoff_n4_v1_A.txt（本文件）            —   以实际文件为准

说明：归档目录保存交付说明、MD5 清单与验收记录；模型、栅格、精度表与训练记录
按第二节规范路径存放，原件仍保留在 docs/N4_交付包_v1_B_2026-12-09/。

二、规范路径与数量
------------------------------------------------
1. 模型权重（result/classify/，4 个）
   model_cnn_1992_v1_B.pt        161,141  BE85F1A2541D6C5DA36167E15C8E8FA1
   model_cnn_2021_v1_B.pt        161,141  068AEE6C9B1E9E90BCE8B2704F4E49F3
   model_vit_1992_v1_B.pt        593,507  3B918405FBBA68AB3F5CDC6ABBF44D2F
   model_vit_2021_v1_B.pt        593,507  B19676DD62A240CACE3104F8E39F4DE7

2. 分类栅格（result/classify/，4 幅）
   classify_1992_cnn_v1_B.tif     53,046  860DCF3CCC8277145BEC17F1A384E019
   classify_1992_vit_v1_B.tif     58,899  DB0F1D5C885058B8481C4834203F650C
   classify_2021_cnn_v1_B.tif    159,916  D56D39421F5643BDA0404C1733790411
   classify_2021_vit_v1_B.tif    220,084  54BAAA4420BF60306AC56CB6F47CFA6A

3. 精度表（result/accuracy/，9 个）
   accuracyReport_{1992,2021}_{cnn,vit}_v1_B.csv
   confusionMatrix_{1992,2021}_{cnn,vit}_v1_B.csv
   modelCompare_N4_v1_B.csv         792    01BFB6DEEBA6698209301DE568894010

4. 训练记录（log/N4/，36 个）
   log/N4/cnn_1992/、cnn_2021/、vit_1992/、vit_2021/
   每个目录 9 个文件：history.csv / loss_curve.png / predictions.csv /
   metrics.json / confusion_matrix.csv / confusion_matrix.png /
   speed.json / run_config.json / model_card.md

5. ReadMe
   result/classify/readme_n4_v1_B.txt     7,970   5BC8753C9769CACFEAFFC1BB57B60185

三、完整性校验
------------------------------------------------
- 交付包 55 个文件（不含交付清单本身）逐项实算 MD5 与字节数，55/55 一致。
- 17 个关键文件（9 精度表 + 4 栅格 + 4 权重）在清单中标注 [OK]，实算一致。
- 53 个规范路径副本（4 权重 + 4 栅格 + 9 精度表 + 36 训练记录）与包内原件 MD5 一致。
  另 2 个 ReadMe 副本（result/classify、docs/handoff/N4）MD5 一致。

四、三项检查与复核结果
------------------------------------------------
1. 坐标系：4 幅栅格均 EPSG:32648；transform、行列数与两期特征堆栈完全一致
   （1992：1005×955 @30 m；2021：2010×1909 @15 m）。
2. 字段/波段：14 维输入、patch=9；单波段 uint8；类别码 1/2/3/4，0 为边界外/NoData；
   精度表与逐点预测字段完整；144 个验证点全部来自 split=valid，无训练点。
3. 数值范围：类别计数与 ReadMe 完全一致；1992 有效像元 621,849、2021 有效像元 2,487,385。
   1992 分类有效像元全部落在特征有效掩膜内；2021 有 10,794 个边界内但特征 NoData 的像元
   被赋类（约 0.43%），N5/N6 统计前须按特征有效掩膜剔除。
4. 精度复算：由 predictions.csv 重算 OA/Kappa/PA/UA/F1，与 accuracyReport、metrics.json
   逐项一致（4 组全部一致）。4 组模型在 144 个验证点上的栅格取值与逐点预测 576/576 一致。
5. 结果：1992 CNN OA=0.701389、Kappa=0.601852；ViT OA=0.729167、Kappa=0.638889，
   均未达达标线。2021 CNN OA=0.958333、Kappa=0.944444；ViT OA=0.979167、Kappa=0.972222，
   均达目标线。

五、验收结论与条件
------------------------------------------------
结论：N4 n4_v1_B **有条件接收**。
1. 2021 CNN/ViT 进入 N5 五模型对比。
2. 1992 CNN/ViT 仅作对比实验，不作为 1992 主分类；1992 主结果仍用 RF
   （OA=0.819444、Kappa=0.759259）并引用 A-S5 限制。
3. 早停使用官方 144 点验证集的 val_loss 选最佳 epoch，与“验证集只评一次”
   及 AGENTS §六.7 存在冲突；N5 必须注明该偏差，或 B 改用训练集内部验证早停后重报。
4. 2021 分类栅格的 10,794 个 NoData 填充像元在 N5/N6 统计时剔除，或由 B 重出带 NoData 版本。
5. B 补交 4 份运行日志、norm_stats_{period}.json、docs/handoff/N4/readme_n4_v1_B.txt；
   将 MD5 清单文件总数 54 更正为 55；统一 ReadMe 与交付说明的签署状态。

六、使用方式
------------------------------------------------
1. N5 直接读取 result/accuracy/ 的 4 份 accuracyReport、4 份 confusionMatrix 与
   modelCompare_N4_v1_B.csv，与 A 侧 RF/XGBoost/Stacking 合并。
2. 需要逐点核对时读取 log/N4/{model}_{period}/predictions.csv；
   需要全图统计时读取 result/classify/classify_{period}_{model}_v1_B.tif。
3. 权重加载需 B 侧 PyTorch 环境；A 侧 lqy_rs 未安装 torch，不做权重前向。

七、签署
------------------------------------------------
成员A  贺靖洋  2026-12-09  验收并编制（待电子签署确认）
成员B  唐磊    待确认条件 1—5

八、依据
------------------------------------------------
第10组. 《数据与接口约定 v3》. 2026. DOCX.

第10组. 《N3 → N4 交接归档清单（ReadMe）》. 2026. TXT.

唐磊. 《N4 深度学习模型交付说明（CNN / ViT）n4_v1_B》. 2026. TXT.

贺靖洋. 《N4 验收记录（成员A → 成员B）》. 2026. MD.
