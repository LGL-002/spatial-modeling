"""N5 八行对比表模块的 pytest 用例。

覆盖：
- 达标线/目标线分档边界；
- RF、XGBoost、Stacking 规模计算；
- 八行对比表的字段、顺序与 6 位小数格式；
- 成员B metrics.json 读取与异常；
- 对比表与日志写出。

运行：pytest tests/test_n5_compare.py -v
或：  python tests/test_n5_compare.py
"""

import json
import sys
from pathlib import Path

import numpy as np
import pandas as pd
import pytest
from sklearn.ensemble import RandomForestClassifier, StackingClassifier
from sklearn.linear_model import LogisticRegression
from sklearn.pipeline import Pipeline
from sklearn.preprocessing import StandardScaler
from sklearn.svm import SVC
from xgboost import XGBClassifier

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "src" / "n5"))

import n5_compare as compare  # noqa: E402
import n5_metrics as metrics  # noqa: E402


def make_metrics(oa: float, kappa: float) -> dict:
    """构造指定 OA/Kappa 的满分类指标。"""
    values = {"n_valid": 144, "OA": oa, "Kappa": kappa, "F1_macro": oa}
    for code in (1, 2, 3, 4):
        values[f"PA_{code}"] = oa
        values[f"UA_{code}"] = oa
        values[f"F1_{code}"] = oa
    return values


def make_results() -> dict:
    """构造八模型合成结果，覆盖 target/threshold/fail。"""
    values = {
        (1992, "rf"): (0.819444, 0.759259),
        (1992, "cnn"): (0.666667, 0.555556),
        (1992, "vit"): (0.673611, 0.564815),
        (2021, "rf"): (1.0, 1.0),
        (2021, "xgb"): (1.0, 1.0),
        (2021, "stack"): (0.79, 0.76),
        (2021, "cnn"): (0.951389, 0.935185),
        (2021, "vit"): (0.986111, 0.981481),
    }
    results = {}
    for period, model in metrics.MODEL_ORDER:
        source = "A" if model in metrics.A_MODELS[period] else "B"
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


def test_standard_level_boundaries():
    assert compare.standard_level(0.80, 0.75) == "target"
    assert compare.standard_level(0.81, 0.76) == "target"
    assert compare.standard_level(0.79, 0.76) == "threshold"
    assert compare.standard_level(0.76, 0.74) == "threshold"
    assert compare.standard_level(0.75, 0.76) == "fail"
    assert compare.standard_level(0.80, 0.749) == "threshold"
    assert compare.standard_level(0.70, 0.80) == "fail"


def test_count_tree_nodes_rf():
    rng = np.random.default_rng(42)
    x = rng.normal(size=(40, 4))
    y = np.tile(np.arange(4), 10)
    model = RandomForestClassifier(n_estimators=3, max_depth=2, random_state=42)
    model.fit(x, y)
    expected = sum(tree.tree_.node_count for tree in model.estimators_)
    assert compare.count_tree_nodes(model) == expected
    assert compare.count_model_params(model) == expected


def test_count_tree_nodes_xgb():
    rng = np.random.default_rng(42)
    x = rng.normal(size=(40, 4))
    y = np.tile(np.arange(4), 10)
    model = XGBClassifier(n_estimators=2, max_depth=2, random_state=42, n_jobs=1)
    model.fit(x, y)
    expected = len(model.get_booster().trees_to_dataframe())
    assert compare.count_model_params(model) == expected


def test_count_model_params_stacking():
    rng = np.random.default_rng(42)
    x = rng.normal(size=(40, 4))
    y = np.tile(np.arange(4), 10)
    model = StackingClassifier(
        estimators=[
            ("rf", RandomForestClassifier(n_estimators=2, max_depth=2, random_state=42)),
            ("xgb", XGBClassifier(n_estimators=2, max_depth=2, random_state=42, n_jobs=1)),
            ("svm", Pipeline([
                ("scaler", StandardScaler()),
                ("svc", SVC(kernel="rbf", probability=True, random_state=42)),
            ])),
        ],
        final_estimator=LogisticRegression(max_iter=1000, random_state=42),
        cv=2,
        n_jobs=1,
    )
    model.fit(x, y)
    rf_nodes = sum(tree.tree_.node_count for tree in model.estimators_[0].estimators_)
    xgb_nodes = len(model.estimators_[1].get_booster().trees_to_dataframe())
    svc = model.estimators_[2].named_steps["svc"]
    meta = model.final_estimator_
    expected = (rf_nodes + xgb_nodes + svc.support_vectors_.shape[0]
                + meta.coef_.size + meta.intercept_.size)
    assert compare.count_model_params(model) == expected


def test_build_compare_table():
    results = make_results()
    table = compare.build_compare_table(results, make_params(results))
    assert len(table) == 8
    assert list(table.columns) == compare.REQUIRED_FIELDS + ["standard"]
    assert table.loc[0, "OA"] == "0.819444"
    assert table.loc[0, "standard"] == "target"
    assert table.loc[1, "standard"] == "fail"
    assert table.loc[5, "standard"] == "threshold"
    assert table.loc[0, "best_epoch"] == "NA"
    assert table.loc[1, "best_epoch"] == 25
    assert table.loc[0, "n_params"] == 100
    assert table.loc[1, "train_time_sec"] == "2.512070"


def test_load_b_params_normal_and_missing(tmp_path):
    path = tmp_path / "metrics.json"
    path.write_text(json.dumps({
        "best_epoch": 25,
        "n_params": 39268,
        "train_time_sec": 2.512069702,
    }), encoding="utf-8")
    params = compare.load_b_params(1992, "cnn", path=path)
    assert params == {
        "best_epoch": 25,
        "n_params": 39268,
        "train_time_sec": "2.512070",
    }
    path.write_text(json.dumps({"best_epoch": 25}), encoding="utf-8")
    with pytest.raises(ValueError):
        compare.load_b_params(1992, "cnn", path=path)


def test_write_table(tmp_path):
    results = make_results()
    table = compare.build_compare_table(results, make_params(results))
    csv_path = tmp_path / "modelCompare_1992_2021_v1_A.csv"
    log_path = tmp_path / "A-N5_compare_v1_A.txt"
    written = compare.write_table(table, path=csv_path, log_path=log_path)
    assert written == csv_path
    assert csv_path.exists()
    text = log_path.read_text(encoding="utf-8")
    assert "结论：PASS" in text
    assert "8 行" in text
    assert "target" in text
    assert "fail" in text


if __name__ == "__main__":
    sys.exit(pytest.main([__file__, "-v"]))
