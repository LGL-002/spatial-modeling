# tests/test_constants.py
# ============================================================
# 校验 src/dl/constants.py 中的锁定约定（r5 / AGENTS.md §二）
# ============================================================
import sys
from pathlib import Path

# 允许 `python tests/test_constants.py` 直接运行；pytest 下由 conftest.py 负责
sys.path.insert(0, str(Path(__file__).resolve().parents[1]))

import pytest

from src.dl import constants


def test_channel_count_matches_band_order():
    assert constants.N_CHANNELS == len(constants.BAND_ORDER) == 14


@pytest.mark.parametrize("idx,expected", [
    (0, "blue"), (1, "green"), (2, "red"), (3, "nir"), (4, "swir1"), (5, "swir2"),
    (6, "ndvi"), (7, "ndwi"), (8, "ndbi"), (9, "mndwi"),
    (10, "glcm_contrast"), (11, "glcm_entropy"),
    (12, "glcm_homogeneity"), (13, "glcm_variance"),
])
def test_band_order_locked(idx, expected):
    """波段顺序由约定 r5 §4.2 锁定，两期一致。"""
    assert constants.BAND_ORDER[idx] == expected


# BAND_ORDER 语义名 → A 交付 tif 中 descriptions 的实际写法（GLCM 在 tif 里用三字母缩写）
_DESCRIPTION_MAP = {
    "blue": "BLUE", "green": "GREEN", "red": "RED", "nir": "NIR",
    "swir1": "SWIR1", "swir2": "SWIR2",
    "ndvi": "NDVI", "ndwi": "NDWI", "ndbi": "NDBI", "mndwi": "MNDWI",
    "glcm_contrast": "GLCM_CON", "glcm_entropy": "GLCM_ENT",
    "glcm_homogeneity": "GLCM_HOM", "glcm_variance": "GLCM_VAR",
}


@pytest.mark.parametrize("period", [1992, 2021])
def test_band_order_matches_delivered_tif(period):
    """防回归：代码常量必须与 A 交付 tif 的波段描述逐位一致（N2 验收 §四 ⑦ 方案一）。

    真实特征堆栈未交付时跳过；已交付时逐位比对，锁定索引 8=NDBI、9=MNDWI，
    防止 BAND_ORDER 再次与交付物顺序脱钩。
    """
    rasterio = pytest.importorskip("rasterio")
    tif_path = (
        Path(__file__).resolve().parents[1]
        / "data" / "feature" / f"{period}_featureStack_v1_A.tif"
    )
    if not tif_path.exists():
        pytest.skip(f"特征堆栈未交付：{tif_path.name}")

    with rasterio.open(tif_path) as ds:
        descriptions = ds.descriptions

    assert descriptions is not None, f"{tif_path.name} 缺少波段描述，无法校验顺序"
    assert len(descriptions) == constants.N_CHANNELS, "tif 波段数与 BAND_ORDER 不一致"

    expected = [_DESCRIPTION_MAP[name] for name in constants.BAND_ORDER]
    actual = [d.upper() if d else d for d in descriptions]
    assert actual == expected, (
        f"{tif_path.name} 实际波段序 {actual} 与 BAND_ORDER 期望 {expected} 不一致"
    )


def test_band_order_unique_and_ascii():
    assert len(set(constants.BAND_ORDER)) == len(constants.BAND_ORDER)
    assert all(name.isascii() for name in constants.BAND_ORDER)


@pytest.mark.parametrize("size", [7, 9])
def test_patch_size_is_odd_and_allowed(size):
    """约定 r5 §4.3：CNN 邻域切片允许 7×7 或 9×9，且必须为奇数。"""
    assert size % 2 == 1
    assert size in (7, 9)
    assert constants.PATCH_SIZE == 9  # 本实现取区间上限


def test_class_encoding():
    assert constants.N_CLASSES == 4
    assert constants.CLASS_MAP == {1: "urban", 2: "vegetation",
                                   3: "cropland", 4: "water"}
    assert constants.CLASS_NAMES == ["urban", "vegetation", "cropland", "water"]
    assert 0 not in constants.CLASS_MAP  # 0 为未分类 / NoData


def test_locked_scalars():
    assert constants.RANDOM_STATE == 42
    assert constants.EPSG_CODE == 32648


if __name__ == "__main__":
    raise SystemExit(pytest.main([__file__, "-v"]))
