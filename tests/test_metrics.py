# tests/test_metrics.py
# 精度指标单元测试：已知混淆矩阵、手算值、异常输入
import numpy as np
import pytest

from src.dl.metrics import (
    confusion_matrix, overall_accuracy, kappa,
    per_class_prf, macro_f1, compute_all_metrics,
)


def test_confusion_matrix_known():
    y_t = np.array([0, 0, 0, 1, 1, 1, 2, 2, 2])
    y_p = np.array([0, 0, 1, 1, 1, 2, 0, 2, 2])
    cm = confusion_matrix(y_t, y_p, 3)
    assert np.array_equal(cm, np.array([[2, 1, 0], [0, 2, 1], [1, 0, 2]]))


def test_oa_and_kappa_hand_calc():
    cm = np.array([[2, 1, 0], [0, 2, 1], [1, 0, 2]])
    assert abs(overall_accuracy(cm) - 6 / 9) < 1e-9
    po = 6 / 9
    pe = 3 * (3 / 9) * (3 / 9)
    assert abs(kappa(cm) - (po - pe) / (1 - pe)) < 1e-9


def test_per_class_prf_values():
    cm = np.array([[2, 1, 0], [0, 2, 1], [1, 0, 2]])
    prec, rec, f1 = per_class_prf(cm)
    # 类 0：TP=2, FP=1, FN=1 → P=2/3, R=2/3, F1=2/3
    assert abs(prec[0] - 2 / 3) < 1e-9
    assert abs(rec[0] - 2 / 3) < 1e-9
    assert abs(f1[0] - 2 / 3) < 1e-9


def test_perfect_prediction():
    y = np.array([0, 1, 2, 3] * 10)
    res = compute_all_metrics(y, y, 4)
    assert res["oa"] == 1.0
    assert res["kappa"] == 1.0
    assert res["macro_f1"] == 1.0


def test_single_class_missing_no_nan():
    # 只预测了 0/1，类 2/3 的 P/R/F1 应为 0 而不是 NaN
    y_t = np.array([0, 0, 1, 1])
    y_p = np.array([0, 1, 1, 1])
    res = compute_all_metrics(y_t, y_p, 4)
    assert np.isfinite(res["per_class_f1"]).all()
    assert res["per_class_f1"][2] == 0.0


def test_length_mismatch_raises():
    with pytest.raises(ValueError):
        confusion_matrix(np.array([0, 1]), np.array([0]), 3)


def test_empty_raises():
    with pytest.raises(ValueError):
        confusion_matrix(np.array([], dtype=int), np.array([], dtype=int), 3)


def test_out_of_range_raises():
    with pytest.raises(ValueError):
        confusion_matrix(np.array([0, 5]), np.array([0, 1]), 3)


def test_non_integer_float_raises():
    with pytest.raises(ValueError):
        confusion_matrix(np.array([0.5, 1.0]), np.array([0, 1]), 3)


if __name__ == "__main__":
    import sys
    sys.exit(pytest.main([__file__, "-v"]))
