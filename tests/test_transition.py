# tests/test_transition.py
# N6 转移矩阵用例：正常值、合计守恒、空交集异常、CSV 行结构。
import sys
from pathlib import Path

import numpy as np
import pytest

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))

from src.analysis.transition import (  # noqa: E402
    transition_matrix,
    write_csv,
)


def _pair(n=4):
    a = np.full((n, n), 2, dtype=np.uint8)
    b = np.full((n, n), 2, dtype=np.uint8)
    v = np.ones((n, n), dtype=bool)
    return a, b, v


def test_identity_transition():
    a, b, v = _pair()
    mat = transition_matrix(a, b, v)
    assert mat.shape == (4, 4)
    assert mat[1, 1] == 16, "无变化应落在对角线"
    assert mat.sum() == 16


def test_single_class_shift():
    a, b, v = _pair()
    b[:] = 1  # 全部转城镇
    mat = transition_matrix(a, b, v)
    assert mat[1, 0] == 16, "植被→城镇"
    assert np.trace(mat) == 0


@pytest.mark.parametrize("nodata_px", [1, 5])
def test_nodata_excluded_from_valid(nodata_px):
    a, b, v = _pair()
    v.flat[:nodata_px] = False  # 掩膜外不计
    a[0, 0] = 0
    b[0, 0] = 0
    mat = transition_matrix(a, b, v)
    # 显式口径：v 与两期>0 的交集
    expect = int(np.count_nonzero(v & (a > 0) & (b > 0)))
    assert mat.sum() == expect


def test_empty_valid_raises():
    a, b, _ = _pair()
    v = np.zeros((4, 4), dtype=bool)
    with pytest.raises(AssertionError, match="有效交集为空"):
        transition_matrix(a, b, v)


def test_shape_mismatch_raises():
    a, b, v = _pair()
    with pytest.raises(AssertionError, match="shape"):
        transition_matrix(a, b[:3, :], v)


def test_write_csv_unified_format(tmp_path):
    a, b, v = _pair()
    b[:] = 1
    mat = transition_matrix(a, b, v)
    out = tmp_path / "t.csv"
    write_csv(mat, out)
    lines = out.read_text(encoding="utf-8").strip().splitlines()
    data = [ln for ln in lines if not ln.startswith("#")]
    assert data[0] == "row,col,km2,cells"
    assert len(data) == 1 + 16 + 4 + 4 + 1, "表头+分项16+行合计4+列合计4+总计"
    assert all(len(ln.split(",")) == 4 for ln in data), "必须统一 4 列"
    assert data[-1].startswith("COL_TOTAL,ROW_TOTAL,")
    # 分项和 = 总计 cells
    total = int(data[-1].split(",")[3])
    parts = sum(int(ln.split(",")[3]) for ln in data[1:17])
    assert parts == total == 16
