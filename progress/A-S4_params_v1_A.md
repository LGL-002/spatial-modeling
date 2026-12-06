# A-S4 参数与口径表 v1

> 日期：2026-12-05　｜　负责人：成员A 贺靖洋　｜　节点：N3
> 依据：`progress/guidance/A-S4-guidance.md`；《数据与接口约定 v3》§4.3、§6、§7、§8
> 状态：已按成员A 2026-12-05 指示生效，作为 S4-4 至 S4-6 的唯一参数口径；后续变更须发 v2 并记录原因。

---

## 一、模型范围

| 模型 | 期次 | 说明 |
| --- | --- | --- |
| RF 基线 | 1992、2021 | 两期分类的基础模型，1992 期分类由 RF 承担 |
| XGBoost | 2021 | 与 B 侧 CNN/ViT 同期的升级模型 |
| Stacking | 2021 | RF + XGBoost + SVM 基学习器，逻辑回归元学习器 |

依据：约定 §4.3 的输出命名只列 RF 两期、XGBoost/Stacking 2021；B 的 CNN/ViT 也只列 2021；五模型对比以 2021 期为统一年份。

## 二、样本与特征

| 项目 | 1992 | 2021 |
| --- | --- | --- |
| 样本文件 | `data/sample/samples_1992_v1_B.csv` | `data/sample/samples_2021_v1_B.csv` |
| 特征堆栈 | `data/feature/1992_featureStack_v1_A.tif` | `data/feature/2021_featureStack_v1_A.tif` |
| 点数 | 480 | 480 |
| train / valid | 336 / 144 | 336 / 144 |
| 每类 train / valid | 84 / 36 | 84 / 36 |
| 特征维数 | 14 | 14 |
| 分辨率 | 30 m | 15 m |
| NoData | -9999 | -9999 |
| 抽样点 NoData | 0 | 0 |
| 像元中心与 x/y 最大偏差 | 0.0 m | 0.0 m |

样本划分严格使用 CSV 的 `split` 字段，不重新划分；`random_state=42` 仅用于模型与 CV。

## 三、调参协议

| 项目 | 口径 |
| --- | --- |
| 交叉验证 | `StratifiedKFold(n_splits=5, shuffle=True, random_state=42)` |
| 评分 | `f1_macro` |
| 调参数据 | 仅训练集 336 点 |
| 验证集 | 只做最终一次评估，不参与调参、早停或特征选择 |
| 搜索方式 | 预登记小型网格，`GridSearchCV`，`n_jobs=1` |
| 最终模型 | 用最优参数在全训练集重训，再评估验证集 |

### RF 网格

| 参数 | 取值 |
| --- | --- |
| `n_estimators` | 300、500 |
| `max_depth` | None、10、20 |
| `min_samples_leaf` | 1、2 |

共 12 组；其余参数用 scikit-learn 1.9.1 默认值，`random_state=42`，`n_jobs=1`。

### XGBoost 网格

| 参数 | 取值 |
| --- | --- |
| `n_estimators` | 300、500 |
| `learning_rate` | 0.05、0.1 |
| `max_depth` | 3、6 |
| `subsample` | 0.8、1.0 |

共 16 组；`objective='multi:softprob'`、`num_class=4`、`eval_metric='mlogloss'`、`random_state=42`、`n_jobs=1`；不使用验证集早停。

### Stacking 组成

| 组件 | 口径 |
| --- | --- |
| 基学习器 1 | RF，使用 S4-4 在 2021 期选出的最优参数 |
| 基学习器 2 | XGBoost，使用 S4-5 在 2021 期选出的最优参数 |
| 基学习器 3 | `Pipeline(StandardScaler, SVC(kernel='rbf', probability=True, random_state=42))`，`C=1.0`、`gamma='scale'` |
| 元学习器 | `LogisticRegression(max_iter=2000, random_state=42)`，`C=1.0` |
| 元特征生成 | `StackingClassifier(cv=StratifiedKFold(5, shuffle=True, random_state=42), stack_method='predict_proba')` |
| 泄漏控制 | 元特征只在训练集内部生成，验证集不参与 |

## 四、特征重要性口径

| 模型 | 方法 |
| --- | --- |
| RF | 原生 impurity-based `feature_importances_` |
| XGBoost | 原生 gain-based `feature_importances_` |
| Stacking | 置换重要性为主：验证集、`scoring='f1_macro'`、`n_repeats=20`、`random_state=42`，报告均值与标准差 |
| Stacking 辅助 | 基学习器 RF 与 XGBoost 的原生重要性，单独列示 |
| 说明 | 置换重要性只做解释，不参与调参；验证集指标仍只报告一次 |

## 五、命名与格式

| 类别 | 命名 | 位置 |
| --- | --- | --- |
| RF 1992 模型 | `model_rf_1992_v1_A.joblib` | `result/classify/` |
| RF 2021 模型 | `model_rf_2021_v1_A.joblib` | `result/classify/` |
| XGBoost 2021 模型 | `model_xgb_2021_v1_A.joblib` | `result/classify/` |
| Stacking 2021 模型 | `model_stack_2021_v1_A.joblib` | `result/classify/` |
| 混淆矩阵 | `confusionMatrix_{期次}_{模型}_v1_A.csv` | `result/accuracy/` |
| 精度表 | `accuracyReport_{期次}_{模型}_v1_A.csv` | `result/accuracy/` |
| 精度汇总 | `accuracyReport_1992_2021_v1_A.csv` | `result/accuracy/` |
| 特征重要性 | `featureImportance_{期次}_{模型}_v1_A.csv` | `result/accuracy/` |
| 重要性汇总 | `featureImportance_1992_2021_v1_A.csv` | `result/accuracy/` |
| ReadMe | `readme_s4_v1_A.txt` | `result/classify/` |

说明：`featureImportance` 为新增 ASCII 要素词，沿用 B 侧 `jm_matrix` 的登记方式，在 ReadMe 与交接记录中注明；模型文件统一 joblib 序列化，类别编码 1—4 在 ReadMe 中说明。

## 六、环境与运行

| 项目 | 口径 |
| --- | --- |
| 环境 | `lqy_rs`（Python 3.11.18） |
| 运行方式 | `conda run -n lqy_rs python ...` |
| scikit-learn | 1.9.1 |
| XGBoost | 3.2.0 |
| 线程 | 单线程，`OMP_NUM_THREADS=1`、`OPENBLAS_NUM_THREADS=1`、`MKL_NUM_THREADS=1` |
| 日志 | `log/A-S4_*.txt` |

## 七、确认记录

1. 2026-12-05 成员A 采纳三项建议：RF 两期、XGBoost/Stacking 仅 2021；训练集 5 折 CV、验证集只评一次；Stacking 置换重要性为主、基学习器重要性为辅。
2. 2026-12-05 成员A 拍板模型文件采用 joblib：`model_rf_1992_v1_A.joblib` 一类。
3. `featureImportance` 要素词与 `confusionMatrix_{期次}_{模型}` 的模型段需在 N3 交接时由成员B 知悉。
