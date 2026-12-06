"""A-S4 模型训练与评估模块的 pytest 用例。

覆盖：
- 正常场景：标签编解码、CV、RF/XGBoost 小网格、Stacking、指标与重要性；
- 边界条件：混淆矩阵合计、概率和校验；
- 异常输入：非法标签、长度不一致、波段数不一致、未拟合基学习器。

运行：pytest tests/test_s4_models.py -v
或：  python tests/test_s4_models.py
"""

import sys
from pathlib import Path

import numpy as np
import pytest

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "src" / "models"))

from s4_models import (build_stacking, confusion_frame, decode_labels,  # noqa: E402
                       encode_labels, evaluate_model, grid_search_rf,
                       grid_search_xgb, load_model, make_cv, make_rf,
                       rf_importance, save_model, stacking_base_importance,
                       stacking_permutation_importance, validate_model,
                       xgb_importance)

BAND_NAMES = tuple(f"F{i}" for i in range(14))


def make_data(n_per_class=30, seed=42):
    rng = np.random.default_rng(seed)
    X = rng.normal(size=(n_per_class * 4, 14))
    y = np.repeat(np.array([1, 2, 3, 4]), n_per_class)
    X[y == 1, 6] += 0.8
    X[y == 2, 6] -= 0.8
    X[y == 3, 7] += 0.6
    return X, y


def test_encode_decode_roundtrip():
    """正常场景：1—4 与 0—3 可逆。"""
    y = np.array([1, 2, 3, 4, 1])
    assert encode_labels(y).tolist() == [0, 1, 2, 3, 0]
    assert decode_labels(encode_labels(y)).tolist() == y.tolist()


@pytest.mark.parametrize("bad", [[0, 1], [1, 5], [-1, 2]])
def test_encode_invalid(bad):
    """异常输入：非法类别编码应报错。"""
    with pytest.raises(ValueError, match="非法类别"):
        encode_labels(np.array(bad))


@pytest.mark.parametrize("bad", [[-1, 0], [0, 4], [0.5, 1]])
def test_decode_invalid(bad):
    """异常输入：非法编码应报错。"""
    with pytest.raises(ValueError, match="非法编码"):
        decode_labels(np.array(bad))


def test_make_cv_reproducible():
    """正常场景：同一随机种子的折划分一致。"""
    X, y = make_data(n_per_class=10)
    first = list(make_cv(3).split(X, y))
    second = list(make_cv(3).split(X, y))
    assert all(np.array_equal(a[0], b[0]) for a, b in zip(first, second))
    assert len(first) == 3


def test_grid_search_rf_small():
    """正常场景：RF 小网格返回最优模型与 CV 表。"""
    X, y = make_data()
    result = grid_search_rf(
        X, y, cv=make_cv(3),
        param_grid={"n_estimators": [10, 20], "max_depth": [3]},
    )
    assert result["best_estimator"] is not None
    assert set(result["best_params"]) == {"n_estimators", "max_depth"}
    assert len(result["cv_table"]) == 2
    assert 0.0 <= result["best_score"] <= 1.0


def test_grid_search_xgb_small():
    """正常场景：XGBoost 小网格返回最优模型与 CV 表。"""
    X, y = make_data()
    result = grid_search_xgb(
        X, y, cv=make_cv(3),
        param_grid={"n_estimators": [10], "max_depth": [3]},
    )
    assert result["best_estimator"] is not None
    assert result["best_params"]["n_estimators"] == 10
    assert len(result["cv_table"]) == 1


def test_evaluate_model_and_confusion():
    """正常场景：RF 评估返回完整指标，混淆矩阵合计等于样本数。"""
    X, y = make_data()
    rf = make_rf({"n_estimators": 20, "max_depth": 5})
    rf.fit(X, encode_labels(y))
    result = evaluate_model(rf, X, y, 1992, "rf")
    for key in ("OA", "Kappa", "F1_macro", "PA_1", "UA_4", "F1_3"):
        assert key in result
    assert len(result["predictions"]) == len(y)
    cm = confusion_frame(y, result["predictions"])
    assert cm.shape == (6, 6)
    assert cm.loc["total", "total"] == len(y)
    assert cm.loc[0].sum() == 0
    assert cm[0].sum() == 0


def test_evaluate_length_mismatch():
    """异常输入：预测与真值长度不一致应报错。"""
    X, y = make_data()
    rf = make_rf({"n_estimators": 10, "max_depth": 3})
    rf.fit(X, encode_labels(y))
    with pytest.raises(ValueError, match="长度不一致"):
        evaluate_model(rf, X[:10], y[:5], 1992, "rf")


def test_validate_model_bad_shape():
    """异常输入：概率矩阵列数错误应报错。"""
    class Dummy:
        def predict_proba(self, X):
            return np.zeros((len(X), 3))

    with pytest.raises(ValueError, match="形状异常"):
        validate_model(Dummy(), np.zeros((5, 14)))


def test_validate_model_bad_sum():
    """异常输入：概率和不为 1 应报错。"""
    class Dummy:
        def predict_proba(self, X):
            return np.full((len(X), 4), 0.2)

    with pytest.raises(ValueError, match="概率和"):
        validate_model(Dummy(), np.zeros((5, 14)))


def test_save_load_model(tmp_path):
    """正常场景：joblib 保存与加载，元数据属性保留。"""
    X, y = make_data()
    rf = make_rf({"n_estimators": 10, "max_depth": 3})
    rf.fit(X, encode_labels(y))
    path = save_model(
        rf, tmp_path / "model_rf_1992_v1_A.joblib",
        {"class_codes": [1, 2, 3, 4], "band_names": BAND_NAMES, "period": 1992},
    )
    loaded = load_model(path)
    assert loaded.class_codes_ == [1, 2, 3, 4]
    assert loaded.period_ == 1992
    assert validate_model(loaded, X).shape == (len(X), 4)


def test_rf_importance_wrong_bands():
    """异常输入：波段名数量与重要性长度不一致应报错。"""
    X, y = make_data()
    rf = make_rf({"n_estimators": 10, "max_depth": 3})
    rf.fit(X, encode_labels(y))
    with pytest.raises(ValueError, match="长度与波段数"):
        rf_importance(rf, BAND_NAMES[:-1])


def test_stacking_pipeline():
    """正常场景：Stacking 训练、评估、置换与基学习器重要性。"""
    X, y = make_data()
    stack = build_stacking(
        {"n_estimators": 10, "max_depth": 3},
        {"n_estimators": 10, "max_depth": 3},
        cv_splits=3,
    )
    stack.fit(X, encode_labels(y))
    assert validate_model(stack, X).shape == (len(X), 4)
    result = evaluate_model(stack, X, y, 2021, "stack")
    assert 0.0 <= result["OA"] <= 1.0
    perm = stacking_permutation_importance(stack, X, y, BAND_NAMES, n_repeats=2)
    assert perm.shape == (14, 4)
    assert (perm["importance_std"] >= 0).all()
    base = stacking_base_importance(stack, BAND_NAMES)
    assert base.shape == (28, 4)
    assert set(base["base_model"]) == {"rf", "xgb"}


def test_stacking_base_importance_unfitted():
    """异常输入：未拟合 Stacking 应报错。"""
    stack = build_stacking(
        {"n_estimators": 10}, {"n_estimators": 10}, cv_splits=3
    )
    with pytest.raises(ValueError, match="缺少已拟合"):
        stacking_base_importance(stack, BAND_NAMES)


if __name__ == "__main__":
    sys.exit(pytest.main([__file__, "-v"]))
