"""N5 交叉复核模块的 pytest 用例。

覆盖：
- 指标逐项比较与容差边界；
- 混淆矩阵逐元素比较；
- 1992 RF 重推理与已交付逐点预测比较；
- modelCompare 八行表的字段、指标、分档与额外字段复核。

运行：pytest tests/test_n5_verify.py -v
或：  python tests/test_n5_verify.py
"""

import sys
from pathlib import Path

import numpy as np
import pandas as pd
import pytest

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "src" / "n5"))

import n5_compare  # noqa: E402
import n5_metrics  # noqa: E402
import n5_verify  # noqa: E402


def make_metrics(oa: float, kappa: float) -> dict:
    """构造指定 OA/Kappa 的满分类指标。"""
    values = {"n_valid": 144, "OA": oa, "Kappa": kappa, "F1_macro": oa}
    for code in (1, 2, 3, 4):
        values[f"PA_{code}"] = oa
        values[f"UA_{code}"] = oa
        values[f"F1_{code}"] = oa
    return values


def make_results() -> dict:
    """构造八模型合成结果。"""
    values = {
        (1992, "rf"): (0.819444, 0.759259),
        (1992, "cnn"): (0.666667, 0.555556),
        (1992, "vit"): (0.673611, 0.564815),
        (2021, "rf"): (1.0, 1.0),
        (2021, "xgb"): (1.0, 1.0),
        (2021, "stack"): (1.0, 1.0),
        (2021, "cnn"): (0.951389, 0.935185),
        (2021, "vit"): (0.986111, 0.981481),
    }
    results = {}
    for period, model in n5_metrics.MODEL_ORDER:
        source = "A" if model in n5_metrics.A_MODELS[period] else "B"
        results[(period, model)] = {
            "period": period,
            "model": model,
            "source": source,
            "metrics": make_metrics(*values[(period, model)]),
        }
    return results


def make_params(results: dict) -> dict:
    """构造八模型额外字段。"""
    params = {}
    for key, result in results.items():
        if result["source"] == "A":
            params[key] = {
                "best_epoch": "NA",
                "n_params": 100,
                "train_time_sec": "NA",
            }
        else:
            params[key] = {
                "best_epoch": 25,
                "n_params": 39268,
                "train_time_sec": "2.512070",
            }
    return params


def test_compare_metrics_normal_and_tolerance():
    computed = make_metrics(1.0, 1.0)
    report = make_metrics(1.0, 1.0)
    assert n5_verify.compare_metrics(computed, report) == pytest.approx(0.0)

    report["OA"] = 1.0 - 1e-7
    assert n5_verify.compare_metrics(computed, report) == pytest.approx(1e-7)

    report["OA"] = 0.99
    with pytest.raises(ValueError):
        n5_verify.compare_metrics(computed, report)


def test_compare_confusion_normal_and_error():
    matrix = np.eye(4, dtype=int) * 36
    assert n5_verify.compare_confusion(matrix, matrix) == 0

    bad = matrix.copy()
    bad[0, 1] += 1
    with pytest.raises(ValueError):
        n5_verify.compare_confusion(bad, matrix)


def test_check_a_saved_1992(tmp_path):
    y = np.repeat(np.array([1, 2, 3, 4]), 36)
    point_ids = [f"P{index:04d}" for index in range(144)]
    results = {
        (1992, "rf"): {
            "point_ids": point_ids,
            "y_true": y,
            "y_pred": y.copy(),
        }
    }
    saved = pd.DataFrame({
        "point_id": point_ids,
        "class_code": y,
        "pred_code": y.copy(),
        "split": "valid",
    })
    path = tmp_path / "validationPredictions_1992_rf_v1_A.csv"
    saved.to_csv(path, index=False)
    assert n5_verify.check_a_saved_1992(results, path=path) == 0

    saved.loc[0, "pred_code"] = 2 if y[0] == 1 else 1
    saved.to_csv(path, index=False)
    with pytest.raises(ValueError):
        n5_verify.check_a_saved_1992(results, path=path)


def test_check_model_compare_table(tmp_path):
    results = make_results()
    params = make_params(results)
    table = n5_compare.build_compare_table(results, params)
    path = tmp_path / "modelCompare_1992_2021_v1_A.csv"
    table.to_csv(path, index=False)
    info = n5_verify.check_model_compare_table(path, results, params)
    assert info == {"rows": 8, "columns": 22}

    bad = table.copy()
    bad.loc[0, "OA"] = "0.800000"
    bad_path = tmp_path / "bad_oa.csv"
    bad.to_csv(bad_path, index=False)
    with pytest.raises(ValueError):
        n5_verify.check_model_compare_table(bad_path, results, params)

    bad_standard = table.copy()
    bad_standard.loc[0, "standard"] = "fail"
    bad_standard_path = tmp_path / "bad_standard.csv"
    bad_standard.to_csv(bad_standard_path, index=False)
    with pytest.raises(ValueError):
        n5_verify.check_model_compare_table(bad_standard_path, results, params)

    bad_n = table.copy()
    bad_n.loc[0, "n_params"] = 999
    bad_n_path = tmp_path / "bad_n.csv"
    bad_n.to_csv(bad_n_path, index=False)
    with pytest.raises(ValueError):
        n5_verify.check_model_compare_table(bad_n_path, results, params)

    bad_epoch = table.copy()
    bad_epoch.loc[1, "best_epoch"] = "NA"
    bad_epoch_path = tmp_path / "bad_epoch.csv"
    bad_epoch.to_csv(bad_epoch_path, index=False)
    with pytest.raises(ValueError):
        n5_verify.check_model_compare_table(bad_epoch_path, results, params)


if __name__ == "__main__":
    sys.exit(pytest.main([__file__, "-v"]))
