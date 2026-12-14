"""A-S4 树模型训练、评估与重要性模块。

包含：
- RF / XGBoost 的小网格训练集 CV；
- Stacking（RF + XGBoost + SVM → 逻辑回归）；
- 验证集指标、混淆矩阵与三类重要性；
- joblib 模型保存与加载。

运行冒烟：python src/models/s4_models.py
"""

from __future__ import annotations

import warnings
from pathlib import Path

import joblib
import numpy as np
import pandas as pd
from sklearn.ensemble import RandomForestClassifier, StackingClassifier
from sklearn.inspection import permutation_importance
from sklearn.linear_model import LogisticRegression
from sklearn.metrics import (accuracy_score, cohen_kappa_score,
                             confusion_matrix, f1_score,
                             precision_recall_fscore_support)
from sklearn.model_selection import GridSearchCV, StratifiedKFold
from sklearn.pipeline import Pipeline
from sklearn.preprocessing import StandardScaler
from sklearn.svm import SVC
from xgboost import XGBClassifier

CLASS_CODES = (1, 2, 3, 4)
RANDOM_STATE = 42
CV_FOLDS = 5


def encode_labels(y: np.ndarray) -> np.ndarray:
    """把 class_code 1—4 编码为 0—3。"""
    y = np.asarray(y)
    if not np.isin(y, CLASS_CODES).all():
        raise ValueError("y 含非法类别编码")
    return (y - 1).astype(int)


def decode_labels(y: np.ndarray) -> np.ndarray:
    """把 0—3 解码回 class_code 1—4。"""
    y = np.asarray(y)
    if not np.isin(y, [0, 1, 2, 3]).all():
        raise ValueError("y 含非法编码")
    return (y + 1).astype(int)


def make_cv(n_splits: int = CV_FOLDS) -> StratifiedKFold:
    """固定随机种子的分层 K 折。"""
    return StratifiedKFold(n_splits=n_splits, shuffle=True, random_state=RANDOM_STATE)


def rf_param_grid() -> dict:
    """RF 预登记网格。"""
    return {
        "n_estimators": [300, 500],
        "max_depth": [None, 10, 20],
        "min_samples_leaf": [1, 2],
    }


def xgb_param_grid() -> dict:
    """XGBoost 预登记网格。"""
    return {
        "n_estimators": [300, 500],
        "learning_rate": [0.05, 0.1],
        "max_depth": [3, 6],
        "subsample": [0.8, 1.0],
    }


def make_rf(params: dict | None = None) -> RandomForestClassifier:
    """构造 RF，固定种子与单线程。"""
    return RandomForestClassifier(
        random_state=RANDOM_STATE, n_jobs=1, **(params or {})
    )


def make_xgb(params: dict | None = None, num_class: int = 4) -> XGBClassifier:
    """构造 XGBoost，固定 multi:softprob 与种子。"""
    return XGBClassifier(
        objective="multi:softprob",
        num_class=num_class,
        eval_metric="mlogloss",
        random_state=RANDOM_STATE,
        n_jobs=1,
        **(params or {}),
    )


def grid_search_rf(
    X_train: np.ndarray, y_train: np.ndarray,
    cv: StratifiedKFold | None = None, param_grid: dict | None = None,
) -> dict:
    """RF 训练集网格搜索，返回最优模型与 CV 结果。"""
    search = GridSearchCV(
        make_rf(), param_grid or rf_param_grid(), scoring="f1_macro",
        cv=cv or make_cv(), n_jobs=1, refit=True, return_train_score=False,
    )
    search.fit(X_train, encode_labels(y_train))
    return _search_result(search)


def grid_search_xgb(
    X_train: np.ndarray, y_train: np.ndarray,
    cv: StratifiedKFold | None = None, param_grid: dict | None = None,
) -> dict:
    """XGBoost 训练集网格搜索，返回最优模型与 CV 结果。"""
    search = GridSearchCV(
        make_xgb(num_class=4), param_grid or xgb_param_grid(), scoring="f1_macro",
        cv=cv or make_cv(), n_jobs=1, refit=True, return_train_score=False,
    )
    search.fit(X_train, encode_labels(y_train))
    return _search_result(search)


def _search_result(search: GridSearchCV) -> dict:
    cv_table = pd.DataFrame(search.cv_results_)[
        ["params", "mean_test_score", "std_test_score", "rank_test_score"]
    ].sort_values("rank_test_score", ignore_index=True)
    return {
        "best_estimator": search.best_estimator_,
        "best_params": search.best_params_,
        "best_score": float(search.best_score_),
        "cv_table": cv_table,
    }


def build_stacking(
    rf_params: dict,
    xgb_params: dict,
    num_class: int = 4,
    cv_splits: int = CV_FOLDS,
) -> StackingClassifier:
    """构造 RF + XGBoost + SVM → 逻辑回归的 Stacking。"""
    estimators = [
        ("rf", make_rf(rf_params)),
        ("xgb", make_xgb(xgb_params, num_class=num_class)),
        (
            "svm",
            Pipeline([
                ("scaler", StandardScaler()),
                ("svc", SVC(
                    kernel="rbf", C=1.0, gamma="scale",
                    probability=True, random_state=RANDOM_STATE,
                )),
            ]),
        ),
    ]
    return StackingClassifier(
        estimators=estimators,
        final_estimator=LogisticRegression(
            max_iter=2000, C=1.0, random_state=RANDOM_STATE
        ),
        cv=make_cv(cv_splits),
        stack_method="predict_proba",
        n_jobs=1,
        passthrough=False,
    )


def validate_model(model, X: np.ndarray, n_classes: int = 4) -> np.ndarray:
    """校验 predict_proba 的形状、有限值与概率和。"""
    proba = np.asarray(model.predict_proba(X))
    if proba.shape != (len(X), n_classes):
        raise ValueError(f"predict_proba 形状异常: {proba.shape}")
    if not np.isfinite(proba).all():
        raise ValueError("predict_proba 含 NaN 或 Inf")
    if not np.allclose(proba.sum(axis=1), 1.0, atol=1e-6):
        raise ValueError("predict_proba 概率和不为 1")
    return proba


def evaluate_model(
    model, X: np.ndarray, y_true_codes: np.ndarray, period: int, model_name: str
) -> dict:
    """验证集评估，返回 OA、Kappa、PA/UA、F1。"""
    proba = validate_model(model, X)
    pred = decode_labels(np.argmax(proba, axis=1))
    y_true_codes = np.asarray(y_true_codes)
    if len(pred) != len(y_true_codes):
        raise ValueError("预测与真值长度不一致")

    precision, recall, f1, support = precision_recall_fscore_support(
        y_true_codes, pred, labels=list(CLASS_CODES), zero_division=0
    )
    result = {
        "period": int(period),
        "model": model_name,
        "n_valid": int(len(y_true_codes)),
        "OA": float(accuracy_score(y_true_codes, pred)),
        "Kappa": float(cohen_kappa_score(y_true_codes, pred, labels=list(CLASS_CODES))),
        "F1_macro": float(f1_score(
            y_true_codes, pred, labels=list(CLASS_CODES),
            average="macro", zero_division=0,
        )),
        "predictions": pred,
    }
    for i, code in enumerate(CLASS_CODES):
        result[f"PA_{code}"] = float(recall[i])
        result[f"UA_{code}"] = float(precision[i])
        result[f"F1_{code}"] = float(f1[i])
        result[f"support_{code}"] = int(support[i])
    return result


def confusion_frame(y_true_codes: np.ndarray, pred_codes: np.ndarray) -> pd.DataFrame:
    """返回 0—4 行列、末行末列合计的混淆矩阵。"""
    labels = [0, 1, 2, 3, 4]
    mat = confusion_matrix(y_true_codes, pred_codes, labels=labels)
    frame = pd.DataFrame(mat, index=labels, columns=labels)
    frame["total"] = frame.sum(axis=1)
    frame.loc["total"] = frame.sum(axis=0)
    frame.index.name = "true\\pred"
    return frame


def rf_importance(model, band_names: tuple[str, ...]) -> pd.DataFrame:
    """RF 原生 impurity 重要性。"""
    values = np.asarray(model.feature_importances_)
    if len(values) != len(band_names):
        raise ValueError("重要性长度与波段数不一致")
    return pd.DataFrame({
        "feature": list(band_names),
        "importance": values,
        "method": "impurity",
    })


def xgb_importance(model, band_names: tuple[str, ...]) -> pd.DataFrame:
    """XGBoost 原生 gain 重要性。"""
    values = np.asarray(model.feature_importances_)
    if len(values) != len(band_names):
        raise ValueError("重要性长度与波段数不一致")
    return pd.DataFrame({
        "feature": list(band_names),
        "importance": values,
        "method": "gain",
    })


def stacking_permutation_importance(
    model, X_valid: np.ndarray, y_valid_codes: np.ndarray,
    band_names: tuple[str, ...], n_repeats: int = 20,
) -> pd.DataFrame:
    """验证集置换重要性，返回均值与标准差。"""
    result = permutation_importance(
        model, X_valid, encode_labels(y_valid_codes),
        scoring="f1_macro", n_repeats=n_repeats,
        random_state=RANDOM_STATE, n_jobs=1,
    )
    return pd.DataFrame({
        "feature": list(band_names),
        "importance_mean": result.importances_mean,
        "importance_std": result.importances_std,
        "method": "permutation",
    })


def stacking_base_importance(model, band_names: tuple[str, ...]) -> pd.DataFrame:
    """Stacking 基学习器 RF 与 XGBoost 的原生重要性。"""
    rows = []
    fitted = getattr(model, "named_estimators_", {})
    for name, method in (("rf", "impurity"), ("xgb", "gain")):
        estimator = fitted.get(name)
        if estimator is None:
            continue
        values = np.asarray(estimator.feature_importances_)
        for feature, value in zip(band_names, values):
            rows.append({
                "base_model": name,
                "feature": feature,
                "importance": float(value),
                "method": method,
            })
    if not rows:
        raise ValueError("Stacking 模型缺少已拟合的基学习器")
    return pd.DataFrame(rows)


def save_model(model, path: str | Path, metadata: dict) -> Path:
    """保存 joblib 模型并写入元数据属性。"""
    path = Path(path)
    path.parent.mkdir(parents=True, exist_ok=True)
    for key, value in metadata.items():
        setattr(model, f"{key}_", value)
    joblib.dump(model, path)
    return path


def load_model(path: str | Path):
    """加载 joblib 模型。"""
    return joblib.load(Path(path))


def _smoke() -> None:
    """纯断言冒烟：4 类 × 30 样本、14 维。"""
    warnings.filterwarnings("ignore", category=FutureWarning)
    rng = np.random.default_rng(42)
    X = rng.normal(size=(120, 14))
    y = np.repeat(np.array(CLASS_CODES), 30)
    X[y == 1, 6] += 0.8
    X[y == 2, 6] -= 0.8
    band_names = tuple(f"F{i}" for i in range(14))

    rf = make_rf({"n_estimators": 20, "max_depth": 5})
    rf.fit(X, encode_labels(y))
    result = evaluate_model(rf, X, y, 1992, "rf")
    assert result["OA"] >= 0.0
    assert result["Kappa"] >= -1.0
    cm = confusion_frame(y, result["predictions"])
    assert cm.shape == (6, 6)
    assert cm.loc["total", "total"] == len(y)
    imp = rf_importance(rf, band_names)
    assert imp.shape == (14, 3)

    xgb = make_xgb({"n_estimators": 20, "max_depth": 3}, num_class=4)
    xgb.fit(X, encode_labels(y))
    assert xgb_importance(xgb, band_names).shape == (14, 3)

    stack = build_stacking(
        {"n_estimators": 20, "max_depth": 5},
        {"n_estimators": 20, "max_depth": 3},
        cv_splits=3,
    )
    stack.fit(X, encode_labels(y))
    assert validate_model(stack, X).shape == (120, 4)
    perm = stacking_permutation_importance(stack, X, y, band_names, n_repeats=2)
    assert perm.shape == (14, 4)
    base = stacking_base_importance(stack, band_names)
    assert set(base["base_model"]) == {"rf", "xgb"}


if __name__ == "__main__":
    _smoke()
