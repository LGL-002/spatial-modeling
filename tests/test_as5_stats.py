"""A-S5 统计模块的 pytest 用例。

覆盖：
- Wilson 95% CI 的已知取值与零分母、非法输入；
- 混淆矩阵、OA/UA/PA 的取值；
- 分层权重与加权混淆矩阵；
- 分层 bootstrap 的种子可复现性。

运行：pytest tests/test_as5_stats.py -v
或：  python tests/test_as5_stats.py
"""

import math
import sys
from pathlib import Path

import numpy as np
import pandas as pd
import pytest

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "src" / "as5"))

import as5_stats as stats  # noqa: E402


def test_wilson_known_values():
    low, high = stats.wilson_interval(5, 10)
    assert low == pytest.approx(0.2366, abs=1e-3)
    assert high == pytest.approx(0.7634, abs=1e-3)
    low, high = stats.wilson_interval(0, 10)
    assert low == pytest.approx(0.0)
    assert high == pytest.approx(0.2775, abs=1e-3)
    low, high = stats.wilson_interval(10, 10)
    assert low == pytest.approx(0.7225, abs=1e-3)
    assert high == pytest.approx(1.0)


def test_wilson_zero_total_returns_nan():
    low, high = stats.wilson_interval(0, 0)
    assert math.isnan(low) and math.isnan(high)


@pytest.mark.parametrize("successes,total", [(-1, 10), (11, 10), (1, -1)])
def test_wilson_invalid_raises(successes, total):
    with pytest.raises(ValueError):
        stats.wilson_interval(successes, total)


def test_confusion_and_metrics():
    frame = pd.DataFrame(
        {
            "true_label": [1, 1, 2, 3, 3, 3],
            "pred": [1, 3, 2, 3, 1, 3],
        }
    )
    matrix = stats.confusion_counts(frame, "pred")
    assert matrix.sum() == 6
    assert matrix[0, 0] == 1
    assert matrix[0, 2] == 1
    assert matrix[2, 0] == 1
    assert matrix[2, 2] == 2
    assert stats.overall_accuracy(matrix) == pytest.approx(4 / 6)
    assert stats.user_accuracy(matrix, 1) == pytest.approx(0.5)
    assert stats.producer_accuracy(matrix, 3) == pytest.approx(2 / 3)
    assert math.isnan(stats.user_accuracy(matrix, 4))
    assert math.isnan(stats.producer_accuracy(matrix, 4))


def test_confusion_rejects_invalid_prediction():
    frame = pd.DataFrame({"true_label": [1], "pred": [0]})
    with pytest.raises(ValueError):
        stats.confusion_counts(frame, "pred")


def test_weighted_confusion_values():
    frame = pd.DataFrame(
        {
            "stratum": ["urban", "urban", "cropland", "cropland"],
            "true_label": [1, 3, 3, 3],
            "pred": [1, 1, 3, 1],
        }
    )
    weights = {"urban": 10.0, "cropland": 5.0, "other": 1.0}
    matrix = stats.weighted_confusion(frame, "pred", weights)
    assert matrix[0, 0] == pytest.approx(10.0)
    assert matrix[2, 0] == pytest.approx(15.0)
    assert matrix[2, 2] == pytest.approx(5.0)
    assert matrix.sum() == pytest.approx(30.0)


def test_design_weights_normal():
    summary = {
        "per_stratum": {
            "urban": {"pool": 60, "selected": 30},
            "cropland": {"pool": 30, "selected": 15},
            "other": {"pool": 10, "selected": 5},
        }
    }
    area, sample = stats.design_weights(summary)
    assert sum(area.values()) == pytest.approx(1.0)
    assert area["urban"] == pytest.approx(0.6)
    assert sample["urban"] == pytest.approx(2.0)
    assert sample["other"] == pytest.approx(2.0)


def test_design_weights_invalid():
    bad = {
        "per_stratum": {
            "urban": {"pool": 0, "selected": 0},
            "cropland": {"pool": 0, "selected": 0},
            "other": {"pool": 0, "selected": 0},
        }
    }
    with pytest.raises(ValueError):
        stats.design_weights(bad)


def test_stratified_bootstrap_deterministic_and_brackets_mean():
    frame = pd.DataFrame({"stratum": ["urban"] * 10, "value": np.arange(10.0)})
    statistic = lambda sample: float(sample["value"].mean())
    first = stats.stratified_bootstrap(frame, statistic, n_boot=300, seed=42)
    second = stats.stratified_bootstrap(frame, statistic, n_boot=300, seed=42)
    assert first == second
    assert first[0] <= frame["value"].mean() <= first[1]
    assert first[0] < first[1]


if __name__ == "__main__":
    sys.exit(pytest.main([__file__, "-v"]))
