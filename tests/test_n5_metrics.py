"""N5 统一精度引擎的 pytest 用例。

覆盖：
- 标签编码识别与统一；
- 混淆矩阵与 OA/Kappa/PA/UA/F1 的取值；
- 逐点预测读取、指标表顺序与来源精度表复核；
- 八模型日志的端到端合成数据测试。

运行：pytest tests/test_n5_metrics.py -v
或：  python tests/test_n5_metrics.py
"""

import sys
from pathlib import Path

import numpy as np
import pandas as pd
import pytest

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "src" / "n5"))

import n5_metrics as metrics  # noqa: E402


def make_metrics(**overrides) -> dict:
    """构造一份满分类指标。"""
    values = {"n_valid": 144, "OA": 1.0, "Kappa": 1.0, "F1_macro": 1.0}
    for code in (1, 2, 3, 4):
        values[f"PA_{code}"] = 1.0
        values[f"UA_{code}"] = 1.0
        values[f"F1_{code}"] = 1.0
    values.update(overrides)
    return values


def make_predictions(base: int, shift: int = 0) -> pd.DataFrame:
    """构造 144 行、每类 36 点的逐点预测。"""
    y_true = np.repeat(np.arange(base, base + 4), 36)
    y_pred = y_true.copy()
    if shift:
        y_pred[:shift] = np.where(y_pred[:shift] == base, base + 1, y_pred[:shift])
    return pd.DataFrame({
        "point_id": [f"P{index:04d}" for index in range(144)],
        "y_true": y_true,
        "y_pred": y_pred,
    })


def make_results() -> dict:
    """构造八模型合成结果。"""
    results = {}
    for period, model in metrics.MODEL_ORDER:
        source = "A" if model in metrics.A_MODELS[period] else "B"
        results[(period, model)] = {
            "period": period,
            "model": model,
            "source": source,
            "metrics": make_metrics(),
            "confusion": np.eye(4, dtype=int) * 36,
            "point_ids": [f"P{index:04d}" for index in range(144)],
        }
    return results


def test_detect_and_normalize():
    assert metrics.detect_base([0, 1, 2, 3]) == 0
    assert metrics.detect_base([1, 2, 3, 4]) == 1
    assert metrics.normalize_labels([0, 1, 2, 3]).tolist() == [1, 2, 3, 4]
    assert metrics.normalize_labels([1, 2, 3, 4]).tolist() == [1, 2, 3, 4]
    with pytest.raises(ValueError):
        metrics.detect_base([2, 3, 4, 5])


def test_confusion_and_metrics_perfect():
    matrix = metrics.confusion_matrix([1, 2, 3, 4], [1, 2, 3, 4])
    assert matrix.tolist() == np.eye(4, dtype=int).tolist()
    values = metrics.metrics_from_confusion(np.eye(4, dtype=int) * 36)
    assert values["OA"] == pytest.approx(1.0)
    assert values["Kappa"] == pytest.approx(1.0)
    assert values["F1_macro"] == pytest.approx(1.0)


def test_confusion_and_metrics_known_values():
    matrix = np.array([
        [30, 6, 0, 0],
        [0, 36, 0, 0],
        [0, 0, 36, 0],
        [0, 0, 0, 36],
    ])
    values = metrics.metrics_from_confusion(matrix)
    assert values["OA"] == pytest.approx(138 / 144)
    assert values["PA_1"] == pytest.approx(30 / 36)
    assert values["UA_1"] == pytest.approx(1.0)
    assert values["F1_1"] == pytest.approx(2 * (30 / 36) / (1 + 30 / 36))


def test_metrics_rejects_bad_input():
    with pytest.raises(ValueError):
        metrics.confusion_matrix([1, 2], [1])
    with pytest.raises(ValueError):
        metrics.confusion_matrix([1, 5], [1, 2])
    with pytest.raises(ValueError):
        metrics.metrics_from_confusion(np.zeros((3, 3), dtype=int))
    with pytest.raises(ValueError):
        metrics.metrics_from_confusion(np.zeros((4, 4), dtype=int))


@pytest.mark.parametrize("base", [0, 1])
def test_metrics_from_predictions(tmp_path, base):
    frame = make_predictions(base)
    values, matrix = metrics.metrics_from_predictions(
        frame["y_true"], frame["y_pred"], base_true=base, base_pred=base
    )
    assert values["OA"] == pytest.approx(1.0)
    assert int(matrix.sum()) == 144

    mixed = make_predictions(base)
    mixed["y_pred"] = mixed["y_pred"] + (1 if base == 0 else -1)
    with pytest.raises(ValueError):
        metrics.metrics_from_predictions(
            mixed["y_true"], mixed["y_pred"], base_true=base, base_pred=base
        )


@pytest.mark.parametrize("base", [0, 1])
def test_read_predictions_normal_and_errors(tmp_path, base):
    frame = make_predictions(base)
    path = tmp_path / f"predictions_{base}.csv"
    frame.to_csv(path, index=False)
    result = metrics.read_predictions(path, 2021, "cnn")
    assert result["metrics"]["OA"] == pytest.approx(1.0)
    assert len(result["point_ids"]) == 144

    short_path = tmp_path / "short.csv"
    frame.iloc[:143].to_csv(short_path, index=False)
    with pytest.raises(ValueError):
        metrics.read_predictions(short_path, 2021, "cnn")

    duplicate = pd.concat([frame, frame.iloc[[0]]], ignore_index=True)
    duplicate_path = tmp_path / "duplicate.csv"
    duplicate.to_csv(duplicate_path, index=False)
    with pytest.raises(ValueError):
        metrics.read_predictions(duplicate_path, 2021, "cnn")


def test_metrics_table_order_and_columns():
    table = metrics.metrics_table(make_results())
    assert len(table) == 8
    assert list(zip(table["period"].astype(int), table["model"])) == list(metrics.MODEL_ORDER)
    for column in ["n_valid", "OA", "Kappa", "F1_macro", "PA_1", "UA_4", "F1_4", "source"]:
        assert column in table.columns


def test_assert_report_agreement(tmp_path):
    results = make_results()
    for (period, model), result in results.items():
        version = "v1_A" if result["source"] == "A" else "v2_B"
        row = {"period": period, "model": model, **result["metrics"]}
        pd.DataFrame([row]).to_csv(
            tmp_path / f"accuracyReport_{period}_{model}_{version}.csv", index=False
        )
    metrics.assert_report_agreement(results, report_dir=tmp_path)

    bad = make_results()
    bad[(2021, "cnn")]["metrics"]["OA"] = 0.5
    with pytest.raises(ValueError):
        metrics.assert_report_agreement(bad, report_dir=tmp_path)


def test_write_metrics_log_end_to_end(tmp_path):
    results = make_results()
    reports = tmp_path / "reports"
    reports.mkdir()
    for (period, model), result in results.items():
        version = "v1_A" if result["source"] == "A" else "v2_B"
        row = {"period": period, "model": model, **result["metrics"]}
        pd.DataFrame([row]).to_csv(
            reports / f"accuracyReport_{period}_{model}_{version}.csv", index=False
        )
    log_path = tmp_path / "A-N5_metrics_v1_A.txt"
    written = metrics.write_metrics_log(results, path=log_path, report_dir=reports)
    assert written == log_path
    text = log_path.read_text(encoding="utf-8")
    assert "结论：PASS" in text
    assert "1992 rf" in text
    assert "2021 vit" in text


if __name__ == "__main__":
    sys.exit(pytest.main([__file__, "-v"]))
