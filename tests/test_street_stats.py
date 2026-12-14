# tests/test_street_stats.py
# N6 街道统计用例：正常统计、合计守恒、无有效像元异常、CSV 写出。
import sys
from pathlib import Path

import numpy as np
import pytest

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))

from src.analysis.street_stats import (  # noqa: E402
    CSV_HEADER,
    street_urban_stats,
    totals_row,
    write_csv,
)


def _synthetic():
    cls92 = np.full((4, 4), 2, dtype=np.uint8)
    cls21 = np.full((4, 4), 2, dtype=np.uint8)
    cls92[:2, :] = 1  # 街道1 上半区 1992 全城镇
    cls21[:, :3] = 1  # 2021 左侧 3 列城镇
    valid = np.ones((4, 4), dtype=bool)
    grid = np.concatenate([np.full((4, 2), 1), np.full((4, 2), 2)], axis=1).astype(np.int16)
    return cls92, cls21, valid, grid


def test_stats_values():
    cls92, cls21, valid, grid = _synthetic()
    stats = street_urban_stats(cls92, cls21, valid, grid, ["甲", "乙"])
    assert len(stats) == 2
    s1, s2 = stats
    # 街道1（左 2 列）：8 像元；1992 城镇为行 0-1 ∩ 街道1 = 2×2 = 4 像元
    assert s1["valid_cells"] == 8 and s2["valid_cells"] == 8
    assert s1["urban_km2_1992"] == pytest.approx(4 * 900 / 1e6)
    assert s1["delta_km2"] == pytest.approx(s1["urban_km2_2021"] - s1["urban_km2_1992"])


def test_totals_conservation():
    cls92, cls21, valid, grid = _synthetic()
    stats = street_urban_stats(cls92, cls21, valid, grid, ["甲", "乙"])
    tot = totals_row(stats)
    assert tot["valid_cells"] == 16
    assert tot["street_name"] == "ALL"
    assert abs(tot["urban_km2_1992"] - sum(s["urban_km2_1992"] for s in stats)) < 1e-9
    assert abs(tot["delta_km2"] - sum(s["delta_km2"] for s in stats)) < 1e-9


def test_share_denominator_common():
    """两期占比用同一分母（街道交集总面积）。"""
    cls92, cls21, valid, grid = _synthetic()
    stats = street_urban_stats(cls92, cls21, valid, grid, ["甲", "乙"])
    for s in stats:
        assert s["urban_share_1992"] == pytest.approx(
            s["urban_km2_1992"] / s["area_km2"], rel=1e-6
        )


def test_empty_street_raises():
    cls92, cls21, valid, grid = _synthetic()
    with pytest.raises(AssertionError, match="无有效交集像元"):
        street_urban_stats(cls92, cls21, valid, grid, ["甲", "乙", "不存在"])


def test_shape_mismatch_raises():
    cls92, cls21, valid, grid = _synthetic()
    with pytest.raises(AssertionError, match="shape"):
        street_urban_stats(cls92, cls21, valid, grid[:3], ["甲", "乙"])


def test_write_csv_roundtrip(tmp_path):
    cls92, cls21, valid, grid = _synthetic()
    stats = street_urban_stats(cls92, cls21, valid, grid, ["甲", "乙"])
    out = tmp_path / "s.csv"
    write_csv(stats, out)
    text = out.read_text(encoding="utf-8")
    lines = text.strip().splitlines()
    assert lines[0] == CSV_HEADER
    assert len(lines) == 1 + 2 + 1, "表头 + 2 街道 + 合计"
    assert lines[-1].startswith("ALL,")
