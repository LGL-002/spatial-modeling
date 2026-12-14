"""N5 输入接收模块的 pytest 用例。

覆盖：
- 标签编码识别与统一；
- 混淆矩阵与 OA/Kappa/PA/UA/F1 的取值；
- 精度表、混淆矩阵、逐点预测的字段与边界检查；
- 成员B 的 N4 对比表字段检查。

运行：pytest tests/test_n5_intake.py -v
或：  python tests/test_n5_intake.py
"""

import sys
from pathlib import Path

import numpy as np
import pandas as pd
import pytest

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "src" / "n5"))

import n5_intake as intake  # noqa: E402


def make_accuracy_frame(period: int, model: str, **overrides) -> pd.DataFrame:
    """构造一行精度表。"""
    row = {
        "period": period,
        "model": model,
        "n_valid": 144,
        "OA": 1.0,
        "Kappa": 1.0,
        "F1_macro": 1.0,
    }
    for prefix in ("PA", "UA", "F1"):
        for code in (1, 2, 3, 4):
            row[f"{prefix}_{code}"] = 1.0
    row.update(overrides)
    return pd.DataFrame([row])


def make_confusion_frame(matrix: np.ndarray) -> pd.DataFrame:
    """由 4×4 矩阵构造 6×6 混淆矩阵表。"""
    labels = ["0", "1", "2", "3", "4"]
    frame = pd.DataFrame(0, index=labels + ["total"], columns=labels + ["total"])
    for row_index, label in enumerate(labels[1:]):
        for col_index, column in enumerate(labels[1:]):
            frame.loc[label, column] = int(matrix[row_index, col_index])
        frame.loc[label, "total"] = int(matrix[row_index].sum())
    for col_index, column in enumerate(labels[1:]):
        frame.loc["total", column] = int(matrix[:, col_index].sum())
    frame.loc["total", "total"] = int(matrix.sum())
    return frame


def make_predictions(base: int, shift: int = 0) -> pd.DataFrame:
    """构造 144 行、每类 36 点的逐点预测；shift 用于制造错分。"""
    y_true = np.repeat(np.arange(base, base + 4), 36)
    y_pred = y_true.copy()
    if shift:
        y_pred[:shift] = np.where(y_pred[:shift] == base, base + 1, y_pred[:shift])
    return pd.DataFrame({
        "point_id": [f"P{index:04d}" for index in range(144)],
        "y_true": y_true,
        "y_pred": y_pred,
    })


def test_normalize_labels_known_and_invalid():
    assert intake.normalize_labels([0, 1, 2, 3]).tolist() == [1, 2, 3, 4]
    assert intake.normalize_labels([1, 2, 3, 4]).tolist() == [1, 2, 3, 4]
    with pytest.raises(ValueError):
        intake.normalize_labels([-1, 0, 1, 2])
    with pytest.raises(ValueError):
        intake.normalize_labels([2, 3, 4, 5])


def test_confusion_matrix_rejects_bad_input():
    with pytest.raises(ValueError):
        intake.confusion_matrix([1, 2], [1])
    with pytest.raises(ValueError):
        intake.confusion_matrix([1, 5], [1, 2])


def test_metrics_perfect():
    matrix = np.eye(4, dtype=int) * 36
    metrics = intake.metrics_from_confusion(matrix)
    assert metrics["OA"] == pytest.approx(1.0)
    assert metrics["Kappa"] == pytest.approx(1.0)
    assert metrics["F1_macro"] == pytest.approx(1.0)
    for code in (1, 2, 3, 4):
        assert metrics[f"PA_{code}"] == pytest.approx(1.0)
        assert metrics[f"UA_{code}"] == pytest.approx(1.0)


def test_metrics_known_values():
    matrix = np.array([
        [30, 6, 0, 0],
        [0, 36, 0, 0],
        [0, 0, 36, 0],
        [0, 0, 0, 36],
    ])
    metrics = intake.metrics_from_confusion(matrix)
    assert metrics["OA"] == pytest.approx(138 / 144)
    assert metrics["PA_1"] == pytest.approx(30 / 36)
    assert metrics["UA_1"] == pytest.approx(1.0)
    assert metrics["F1_1"] == pytest.approx(2 * (30 / 36) / (1 + 30 / 36))
    assert metrics["F1_macro"] > 0.9


def test_check_accuracy_table_normal_and_errors(tmp_path):
    path = tmp_path / "accuracyReport_1992_rf_v2_B.csv"
    make_accuracy_frame(1992, "rf").to_csv(path, index=False)
    row = intake.check_accuracy_table(path, 1992, "rf")
    assert int(row["n_valid"]) == 144

    bad = make_accuracy_frame(1992, "rf", n_valid=120)
    bad_path = tmp_path / "bad_n.csv"
    bad.to_csv(bad_path, index=False)
    with pytest.raises(ValueError):
        intake.check_accuracy_table(bad_path, 1992, "rf")

    bad = make_accuracy_frame(1992, "rf", OA=1.2)
    bad_path = tmp_path / "bad_oa.csv"
    bad.to_csv(bad_path, index=False)
    with pytest.raises(ValueError):
        intake.check_accuracy_table(bad_path, 1992, "rf")

    missing = make_accuracy_frame(1992, "rf").drop(columns=["Kappa"])
    missing_path = tmp_path / "missing.csv"
    missing.to_csv(missing_path, index=False)
    with pytest.raises(ValueError):
        intake.check_accuracy_table(missing_path, 1992, "rf")


def test_check_confusion_table_normal_and_errors(tmp_path):
    matrix = np.eye(4, dtype=int) * 36
    frame = make_confusion_frame(matrix)
    path = tmp_path / "confusionMatrix_1992_rf_v2_B.csv"
    frame.to_csv(path, index_label="true\\pred")
    parsed = intake.check_confusion_table(path)
    assert parsed.tolist() == matrix.tolist()

    bad = frame.copy()
    bad.loc["total", "total"] = 143
    bad_path = tmp_path / "bad_total.csv"
    bad.to_csv(bad_path, index_label="true\\pred")
    with pytest.raises(ValueError):
        intake.check_confusion_table(bad_path)


@pytest.mark.parametrize("base", [0, 1])
def test_check_predictions_normal_and_errors(tmp_path, base):
    frame = make_predictions(base)
    path = tmp_path / f"predictions_{base}.csv"
    frame.to_csv(path, index=False)
    y_true = intake.normalize_labels(frame["y_true"], base=base)
    y_pred = intake.normalize_labels(frame["y_pred"], base=base)
    metrics = intake.metrics_from_confusion(intake.confusion_matrix(y_true, y_pred))
    report = make_accuracy_frame(2021, "cnn", **metrics)
    report_path = tmp_path / "report.csv"
    report.to_csv(report_path, index=False)

    checked = intake.check_predictions(path, 2021, "cnn", report_path=report_path)
    assert checked["OA"] == pytest.approx(1.0)
    assert len(checked["point_ids"]) == 144

    bad_report = make_accuracy_frame(2021, "cnn", OA=0.5)
    bad_report_path = tmp_path / "bad_report.csv"
    bad_report.to_csv(bad_report_path, index=False)
    with pytest.raises(ValueError):
        intake.check_predictions(path, 2021, "cnn", report_path=bad_report_path)

    duplicate = pd.concat([frame, frame.iloc[[0]]], ignore_index=True)
    duplicate_path = tmp_path / "duplicate.csv"
    duplicate.to_csv(duplicate_path, index=False)
    with pytest.raises(ValueError):
        intake.check_predictions(duplicate_path, 2021, "cnn", report_path=report_path)

    short = frame.iloc[:143]
    short_path = tmp_path / "short.csv"
    short.to_csv(short_path, index=False)
    with pytest.raises(ValueError):
        intake.check_predictions(short_path, 2021, "cnn", report_path=report_path)


def test_check_predictions_rejects_mixed_encoding(tmp_path):
    frame = make_predictions(0)
    frame["y_pred"] = frame["y_pred"] + 1
    path = tmp_path / "mixed.csv"
    frame.to_csv(path, index=False)
    report = make_accuracy_frame(2021, "cnn")
    report_path = tmp_path / "report.csv"
    report.to_csv(report_path, index=False)
    with pytest.raises(ValueError):
        intake.check_predictions(path, 2021, "cnn", report_path=report_path)


def test_check_model_compare_normal_and_errors(tmp_path):
    rows = []
    for period, model in [(1992, "cnn"), (1992, "vit"), (2021, "cnn"), (2021, "vit")]:
        rows.append({field: 0 for field in intake.MODEL_COMPARE_FIELDS})
        rows[-1]["period"] = period
        rows[-1]["model"] = model
    frame = pd.DataFrame(rows)
    path = tmp_path / "modelCompare.csv"
    frame.to_csv(path, index=False)
    checked = intake.check_model_compare(path)
    assert len(checked) == 4

    missing = frame.drop(columns=["best_epoch"])
    missing_path = tmp_path / "missing.csv"
    missing.to_csv(missing_path, index=False)
    with pytest.raises(ValueError):
        intake.check_model_compare(missing_path)

    short_path = tmp_path / "short.csv"
    frame.iloc[:3].to_csv(short_path, index=False)
    with pytest.raises(ValueError):
        intake.check_model_compare(short_path)


if __name__ == "__main__":
    sys.exit(pytest.main([__file__, "-v"]))
