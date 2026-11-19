"""A-S3 特征模块的纯逻辑用例。

用例不依赖 GEE 初始化、网络与真实数据，覆盖：
- 正常场景：14 维波段顺序、指数定义、拉伸参数；
- 边界条件：未知期次、2021 期缺少融合影像；
- 异常输入：应抛出的 ValueError 与消息。

运行：pytest tests/test_s3_features.py -v
或：  python tests/test_s3_features.py
"""

import sys
from pathlib import Path

import pytest

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "src" / "gee"))

from s3_features import (BAND_NAMES, DENOM_EPS, INDEX_DEFS,  # noqa: E402
                         NIR_LOWER, NIR_UPPER, QUANT_LEVELS, build_stack)

EXPECTED_BANDS = [
    "BLUE", "GREEN", "RED", "NIR", "SWIR1", "SWIR2",
    "NDVI", "NDWI", "NDBI", "MNDWI",
    "GLCM_CON", "GLCM_ENT", "GLCM_HOM", "GLCM_VAR",
]


def test_band_names_order():
    """正常场景：14 个波段名称与顺序必须与约定 4.2 完全一致。"""
    assert len(BAND_NAMES) == 14
    assert BAND_NAMES == EXPECTED_BANDS


@pytest.mark.parametrize("name,pos,neg", [
    ("NDVI", "NIR", "RED"),
    ("NDWI", "GREEN", "NIR"),
    ("NDBI", "SWIR1", "NIR"),
    ("MNDWI", "GREEN", "SWIR1"),
])
def test_index_definitions(name, pos, neg):
    """正常场景：四个指数的分子正项与负项符合约定 4.1。"""
    assert (name, pos, neg) in INDEX_DEFS


def test_index_defs_complete():
    """正常场景：指数列表完整且顺序固定。"""
    assert [item[0] for item in INDEX_DEFS] == ["NDVI", "NDWI", "NDBI", "MNDWI"]


def test_stretch_parameters():
    """正常场景：NIR 拉伸与量化参数为 S3-1 拍板值。"""
    assert NIR_LOWER == 0.0
    assert NIR_UPPER == 0.5
    assert QUANT_LEVELS == 31
    assert DENOM_EPS == 1e-6


@pytest.mark.parametrize("period", [1990, 2000, 2020, None, "2021"])
def test_build_stack_rejects_unknown_period(period):
    """异常输入：未知期次应抛出 ValueError，且消息含“未知期次”。"""
    with pytest.raises(ValueError, match="未知期次"):
        build_stack(period, ms30=object())


def test_build_stack_requires_fused_for_2021():
    """边界条件：2021 期未传 15 m 融合影像时应显式报错。"""
    with pytest.raises(ValueError, match="2021 期需要传入 15 m 融合影像"):
        build_stack(2021, ms30=object(), fused15=None)


if __name__ == "__main__":
    sys.exit(pytest.main([__file__, "-v"]))
