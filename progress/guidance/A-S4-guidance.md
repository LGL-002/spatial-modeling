# A-S4 指导文件：RF 基线、XGBoost 与 Stacking 训练

> 编写日期：2026-12-05　｜　执行人：成员A 贺靖洋　｜　节点：N3
> 上位依据：《数据与接口约定 v3》§4.3、§6、§7、§8；《总体设计方案 r3》§4.2；《双成员分工与执行指南 v6》§6.2；`AGENTS.md` v6 §5、§7
> 起草说明：本文件由 AI 执行者依据上述只读文件代拟，经成员A 确认后生效。

---

## 一、任务目标

使用 N2 交付的两期 480 点样本与 N1 交付的两期 14 维特征堆栈，在本地 `lqy_rs` 环境完成树模型训练，产出 N3 交接所需的模型文件、验证集指标与特征重要性，为 A-S5 两期分类和 N5 五模型对比提供可复现输入。

模型范围（2026-12-05 已拍板）：

- RF 基线：1992、2021 两期；
- XGBoost：2021 期；
- Stacking：2021 期。

交付物：

| 文件 | 说明 |
| --- | --- |
| `model_rf_1992_v1_A.joblib` | 1992 期 RF 基线 |
| `model_rf_2021_v1_A.joblib` | 2021 期 RF 基线 |
| `model_xgb_2021_v1_A.joblib` | 2021 期 XGBoost |
| `model_stack_2021_v1_A.joblib` | 2021 期 Stacking |
| `confusionMatrix_{期次}_{模型}_v1_A.csv` | 验证集混淆矩阵，行为真实、列为预测，行列 0—4，末行末列合计 |
| `accuracyReport_{期次}_{模型}_v1_A.csv` | 验证集 OA、Kappa、各类 PA/UA、F1 |
| `featureImportance_{期次}_{模型}_v1_A.csv` | 14 维特征重要性；要素词待 S4-1 核定 |
| `readme_s4_v1_A.txt` | 参数、种子、环境、指标、复现命令与已知限制 |

---

## 二、前置依赖

1. N2 样本已通过验收并打 tag：`data/sample/samples_1992_v1_B.csv`、`samples_2021_v1_B.csv` 与 ReadMe 只读。
2. N1 特征堆栈已交付：`data/feature/1992_featureStack_v1_A.tif`、`2021_featureStack_v1_A.tif`，14 维顺序与 `readme_s3_v1_A.txt` 一致。
3. `lqy_rs` 环境可用：scikit-learn 1.9.1、XGBoost 3.2.0、joblib、rasterio 1.4.4、pandas、numpy。
4. `tests/` 与 pytest 已建立，按 `AGENTS.md` §7 执行。
5. 运行方式统一用 `conda run -n lqy_rs`，规避直接调用解释器时的 numpy 崩溃。
6. N2 关注项已登记：1992 期城镇类光谱签名偏植被，A-S4 须专项核查。

---

## 三、资料清单

| 资料 | 路径 | 状态 |
| --- | --- | --- |
| 1992 期样本 | `data/sample/samples_1992_v1_B.csv` | 已具备（只读） |
| 2021 期样本 | `data/sample/samples_2021_v1_B.csv` | 已具备（只读） |
| 样本 ReadMe | `data/sample/readme_samples_v1_B.txt` | 已具备（只读） |
| 1992 期 14 维堆栈 | `data/feature/1992_featureStack_v1_A.tif` | 已具备（只读） |
| 2021 期 14 维堆栈 | `data/feature/2021_featureStack_v1_A.tif` | 已具备（只读） |
| 堆栈 ReadMe | `data/feature/readme_s3_v1_A.txt` | 已具备（只读） |
| 数据与接口约定 v3 | `docs/数据与接口约定_v3.docx` | 已具备 |
| 总体设计方案 r3 | `docs/01工程实践3总体设计方案_第10组_2026-11-04_r3.docx` | 已具备 |
| 双成员分工与执行指南 v6 | `docs/工程实践III-任务3-双成员分工与执行指南.docx` | 已具备 |
| N2 验收记录 | `docs/N2-验收_成员A_贺靖洋_2026-11-27.md` | 已具备 |
| 环境版本清单 | `docs/env_versions.txt` | 已具备 |
| 协作规则 | `AGENTS.md` | 已具备（v6） |

资料齐全，无“暂停等待”项。

---

## 四、步骤拆解

### 4.0 已拍板建议（2026-12-05）

| 事项 | 建议 | 依据与理由 |
| --- | --- | --- |
| 模型范围 | 确认“RF 两期、XGBoost/Stacking 仅 2021” | 约定 §4.3 的输出命名只列 RF 两期、XGBoost/Stacking 2021；B 的 CNN/ViT 也只列 2021；五模型对比需要同一期、同一划分，1992 期分类由 RF 覆盖。若后续报告要求两期三模型对比，按新版本扩展，不阻塞 N3。 |
| 调参协议 | 训练集分层 5 折 CV，验证集只评估一次 | 每期 480 点，train 336、valid 144，每类 84/36；5 折每折约 67 个训练点、每类 16—17 个，CV 可行但方差偏大。小型预登记网格 + 固定 seed 可复现，且符合“不得用验证集调参后重复报告”的约束。备选固定超参数，但难以支撑“XGBoost 与 Stacking 升级”的叙述。 |
| Stacking 重要性 | 置换重要性为主，基学习器重要性为辅 | `StackingClassifier` 没有原始 14 维的原生重要性；元学习器系数只对应基模型输出。置换重要性模型无关、可跨模型横向比较；验证集 144 点，重复 20 次并固定 seed，报告均值与标准差。该步骤只做解释，不参与调参。 |
| 模型文件格式 | joblib（成员A 已拍板） | 与 `model_{模型}_{期次}_{版本}_{负责人}` 命名一致；RF、XGBoost、Stacking 均可 joblib 序列化。 |

### 4.1 步骤表

| 步 | 操作 | 责任 | 产出 |
| --- | --- | --- | --- |
| S4-1 | 拍板模型范围、超参数网格、CV 协议、Stacking 组成、重要性口径与命名 | **手动决策** | `progress/A-S4_params_v1_A.md`、`log/A-S4_params_v1_A.txt` |
| S4-2 | 读取两期样本与 14 维堆栈，按 `pixel_row/col` 抽特征；核点数、split、NoData、越界、波段顺序，x/y 反算复核 | 自动 | `log/A-S4_load_v1_A.txt` |
| S4-3 | 特征诊断：14 维统计、类间 JM/相关、异常值；专项核查 1992 城镇类 PA/UA 预警 | 自动 | `log/A-S4_diagnose_v1_A.txt` |
| S4-4 | RF 两期：训练集 5 折 CV 选参，全训练集重训，验证集一次评估，输出重要性 | 自动 | 两个 RF 模型、指标与重要性 |
| S4-5 | XGBoost 2021：`multi:softprob`，固定 seed，训练集 CV 选参，禁用验证集早停，评估一次 | 自动 | XGB 模型、指标与 gain 重要性 |
| S4-6 | Stacking 2021：RF+XGB+SVM→LR，SVM 管道内标准化，训练集内 5 折元特征，评估一次 | 自动 | Stacking 模型、指标、置换与基学习器重要性 |
| S4-7 | 模块化与测试：`src/models/` 与 `tests/test_s4_*.py`，三类用例、parametrize、seed 42、`__main__` 冒烟 | 自动 | 代码与 pytest 结果 |
| S4-8 | 汇总三模型验证指标与重要性，写 ReadMe，登记 MD5，完成 N3 交接包 | 自动起草 + **手动确认** | `readme_s4_v1_A.txt`、交接记录 |
| S4-9 | 建立 `progress/task-A-S4.md`，逐项打勾；`progress/history.md` 追加本轮记录 | 自动 + **本人确认** | 步骤清单与历史 |

---

## 五、验收标准

1. 模型文件可 `joblib.load`；`predict_proba` 输出形状为 `(n, 4)`，每行概率和与 1 的偏差不超过 1e-6；类别顺序与 `class_code` 1—4 一致。
2. 样本一致性：两期各 480 点，train 336、valid 144，每类 84/36；抽样点 14 维均非 -9999，行列不越界；`period`、`class_code`、`split` 合法。
3. 指标完整：验证集 OA、Kappa、各类 PA/UA、F1_macro；混淆矩阵按约定 §8，行为真实、列为预测，行列 0—4，末行末列合计。
4. 防泄漏：调参、早停、特征选择只用训练集；验证集只评估一次；Stacking 元特征只在训练集内生成。
5. 可复现：超参数、随机种子、CV 折数、样本版本、特征版本、依赖版本与运行命令写入 ReadMe。
6. 重要性：14 维顺序与 `readme_s3_v1_A.txt` 一致；RF/XGBoost 原生重要性 + Stacking 置换重要性；置换重复次数与 seed 落盘。
7. 1992 城镇类专项结论：给出 PA/UA 与混淆矩阵；若明显偏低，提出样本 v2 或补点建议，不改 N2 原件。
8. 命名符合约定 §7；`featureImportance` 等新增要素词由 S4-1 拍板并登记。
9. 测试：`pytest tests -v` 全通过；`src/` 无 print 验证；各模块 `__main__` 冒烟块退出码 0；`python tests/test_s4_*.py` 可直接运行。

---

## 六、执行约束

1. N1 特征与 N2 样本均为只读输入，不修改原件；需要变更时由原负责人发新版本。
2. 严格使用样本 `split` 字段，不重新划分；所有随机过程固定 `random_state=42`。
3. 验证集不得用于调参、早停或特征选择；Stacking 元特征只在训练集内生成。
4. 路径一律 `pathlib` 相对项目根，不出现 `D:\`、`E:\`；全部产物与中间文件写项目目录，不在 C 盘生成。
5. 本轮预期不新增依赖；如确需新增，先在 `requirements.in` 声明，再更新 `requirements.txt` 与版本清单。
6. 运行统一用 `conda run -n lqy_rs`；日志写入 `log/`。
7. `src/` 内验证用 `assert` 与 `logging`，不用 `print`；测试随代码同步生成。
8. 不执行 `git commit`、`git push`；不改动锁定数据与已签署文件。
9. 涉及 sklearn/XGBoost 版本差异的行为（如 `multi:softprob`、`StackingClassifier` 默认参数）需在日志记录实际版本与参数。

---

## 七、审核记录

| 角色 | 姓名 | 确认事项 | 签署日期 |
| --- | --- | --- | --- |
| 执行者 | 贺靖洋 | 任务目标、模型范围、调参协议、重要性口径、验收标准 | 2026-12-05（电子确认，指导文件生效） |
| 复核 | 唐磊 | 模型接口、同栈同划分口径、N3 交接格式 | 2026-12-06（电子签收，见 `docs/N3-签收_成员B_唐磊_2026-12-06.md`） |
