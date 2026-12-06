# A-S4 步骤清单与完成记录

> 依据：`progress/guidance/A-S4-guidance.md`｜节点：N3｜负责人：成员A 贺靖洋
> 规则：每项完成后由本人确认再打勾。2026-12-06 成员A 依据《N3-签收_成员B_唐磊_2026-12-06.md》确认 S4-1 至 S4-9 完成，勾选按确认结果代填。
> 执行日期：2026-12-05

- [x] S4-1 参数与口径拍板
  证据：`progress/A-S4_params_v1_A.md`、`log/A-S4_params_v1_A.txt`；2026-12-05 成员A 采纳模型范围、5 折 CV、置换重要性三项建议，拍板 joblib 命名。

- [x] S4-2 数据装载与一致性校验
  证据：`src/models/s4_dataset.py`、`tests/test_s4_dataset.py`、`log/A-S4_load_v1_A.txt`；两期各 480 点、train 336/valid 144、每类 84/36，抽样点 NoData=0，像元中心与 x/y 最大偏差 0.000000 m；22 项用例通过。

- [x] S4-3 特征诊断与 1992 城镇专项
  证据：`src/models/s4_diagnose.py`、`tests/test_s4_diagnose.py`、`log/A-S4_diagnose_v1_A.txt`；1992 城镇 NDVI 中位 0.5082、NDBI>0 占比 0%，已触发预警；2021 训练集 JM 接近 √2。

- [x] S4-4 RF 两期训练与评估
  证据：`log/A-S4_train_rf_v1_A.txt`、`result/classify/model_rf_1992_v1_A.joblib`、`model_rf_2021_v1_A.joblib`；1992 OA=0.819444、Kappa=0.759259；2021 OA=Kappa=1.000000。

- [x] S4-5 XGBoost 2021 训练与评估
  证据：`log/A-S4_train_xgb_v1_A.txt`、`result/classify/model_xgb_2021_v1_A.joblib`；CV f1_macro=0.991174，验证集 OA=Kappa=1.000000。

- [x] S4-6 Stacking 2021 训练与评估
  证据：`log/A-S4_train_stack_v1_A.txt`、`result/classify/model_stack_2021_v1_A.joblib`；验证集 OA=Kappa=1.000000；置换重要性与基学习器重要性已落盘。

- [x] S4-7 模块化、测试与冒烟
  证据：`pytest tests -q` 64 passed；`s4_dataset.py`、`s4_diagnose.py`、`s4_models.py` 冒烟退出码 0；`src/models/s4_verify.py` 复核通过。

- [x] S4-8 结果汇总、ReadMe 与 MD5
  证据：`result/classify/readme_s4_v1_A.txt`、`log/A-S4_verify_v1_A.txt`；4 个模型、15 份精度/混淆/重要性表已登记 MD5 并设为只读。

- [x] S4-9 步骤清单与 history
  证据：本文件；`progress/history.md` 已追加 2026-12-05 与 2026-12-06 记录；2026-12-06 成员A 依据 B 的 N3 签收记录确认，勾选已代填。

## N3 签收结论（2026-12-06）

- 成员B 有条件接收，N3 按 A-S4 v1 签署；6 个复核文件 MD5 与 ReadMe 一致。
- 1992 城镇 UA=0.714286 属 30 m Landsat 5 村镇—农田过渡带类间光谱重叠，非批量标签错误；不补点、不发 samples v2。
- 1992 城镇 UA 作为已知限制写入精度报告与 N5 模型对比说明。
- `1992_0360`（AI 辅助标签、prob_margin=0.11）列入 A-S5 优先复核清单；该点在验证集，不改标签后复用同一验证集报精度。
- A-S5 独立核查：按类分层抽 50—100 点，与 N2 480 点保持 ≥100 m 间距，不复用原 144 验证点；单独抽城镇概率 0.4—0.7 或 margin<0.2 的过渡带像元，输出城镇 UA/PA 与 Wilson 95% 置信区间。
- samples v2 触发条件：独立核查后城镇 UA 的 95% 置信区间上限仍显著低于 75%，且误差集中于过渡带碎斑；v2 须在训练集侧补纯净点并重新独立划分验证集。
