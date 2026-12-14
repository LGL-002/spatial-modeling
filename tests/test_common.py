# tests/test_common.py
# N6 共享工具用例：majority_block 众数降采样、mode_filter_3x3 邻域滤波。
import sys
from pathlib import Path

import numpy as np
import pytest

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))

from src.analysis.common import (  # noqa: E402
    CLASS_CODES,
    mode_filter_3x3,
)


def test_mode_filter_keeps_isolated_pixel():
    arr = np.array(
        [[0, 0, 0, 0],
         [0, 1, 2, 0],
         [0, 0, 0, 0],
         [0, 0, 0, 0]], dtype=np.uint8
    )
    out = mode_filter_3x3(arr)
    assert out[1, 1] == 1 and out[1, 2] == 2, "有效邻居不足半数保持原值"


def test_mode_filter_removes_salt():
    # 孤立噪点 4 被 2 的邻域同化
    arr = np.array(
        [[2, 2, 2],
         [2, 4, 2],
         [2, 2, 2]], dtype=np.uint8
    )
    out = mode_filter_3x3(arr)
    assert out[1, 1] == 2, "邻域众数应吞掉孤立噪点"
    assert out[0, 0] == 2


def test_mode_filter_nodata_center_untouched():
    arr = np.full((3, 3), 1, dtype=np.uint8)
    arr[1, 1] = 0
    out = mode_filter_3x3(arr)
    assert out[1, 1] == 0, "中心 NoData 保持"


def test_class_codes_locked():
    assert CLASS_CODES == (1, 2, 3, 4)
