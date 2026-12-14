# tests/test_expansion_index.py
# N6 扩张指数用例：强度公式、占比守恒、raw/smooth 并排 CSV、空输入异常。
import sys
from pathlib import Path

import numpy as np
import pytest

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))

from src.analysis.common import YEARS_SPAN  # noqa: E402
from src.analysis.expansion_index import (  # noqa: E402
    expansion_rows,
    write_csv,
)


def _stats(deltas):
    return [
        {"street_name": f"s{i}", "area_km2": 100.0, "delta_km2": d}
        for i, d in enumerate(deltas)
    ]


def test_intensity_formula():
    rows = expansion_rows(_stats([29.0]))
    assert rows[0]["intensity_per_year"] == pytest.approx(29.0 / (100.0 * YEARS_SPAN))
    assert YEARS_SPAN == 29


def test_share_sums_to_one():
    rows = expansion_rows(_stats([29.0, -14.5, 7.25]))
    assert sum(r["share_of_total_delta"] for r in rows) == pytest.approx(1.0)


def test_negative_delta_kept_signed():
    rows = expansion_rows(_stats([-14.5, 20.0]))
    assert rows[0]["intensity_per_year"] < 0, "缩减街道强度为负"
    assert rows[0]["share_of_total_delta"] < 0, "负增量占比为负（和不为 0）"


def test_zero_total_delta_gives_nan():
    rows = expansion_rows(_stats([10.0, -10.0]))
    assert np.isnan(rows[0]["share_of_total_delta"]), "全区和为 0 时占比为 NaN"


def test_empty_stats_raises():
    with pytest.raises(AssertionError, match="街道统计为空"):
        expansion_rows([])


def test_write_csv_parallel_columns(tmp_path):
    raw = expansion_rows(_stats([29.0, 5.0]))
    smooth = expansion_rows(_stats([27.0, 6.0]))
    out = tmp_path / "e.csv"
    write_csv(raw, smooth, out)
    lines = out.read_text(encoding="utf-8").strip().splitlines()
    assert lines[0].startswith("street_name,area_km2,delta_km2_raw,delta_km2_smooth")
    assert len(lines) == 3
    # 区间列 min~max
    parts = lines[1].split(",")
    assert "~" in parts[4] and "~" in parts[7]


def test_write_csv_length_mismatch_raises(tmp_path):
    raw = expansion_rows(_stats([29.0, 5.0]))
    smooth = expansion_rows(_stats([27.0]))
    with pytest.raises(AssertionError, match="行数"):
        write_csv(raw, smooth, tmp_path / "e.csv")
