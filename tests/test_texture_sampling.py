# tests/test_texture_sampling.py
# 纹理分层采样单元测试：配额、可复现、边界、异常
import numpy as np
import pandas as pd
import pytest

from src.sample.texture_sampling import (
    _largest_remainder, texture_stratify, _valid_mask,
)


def _make_df(values):
    n = len(values)
    return pd.DataFrame({
        "pixel_row": np.arange(n),
        "pixel_col": np.arange(n),
        "tex_hom": np.asarray(values, dtype=np.float32),
    })


def test_largest_remainder_sums_to_total():
    assert _largest_remainder(120, np.array([52, 54, 54])).sum() == 120
    assert _largest_remainder(10, np.array([1, 1, 1])).sum() == 10
    assert _largest_remainder(7, np.array([0.2, 0.5, 0.3])).sum() == 7


def test_largest_remainder_nonnegative():
    out = _largest_remainder(5, np.array([0, 3, 1]))
    assert out.sum() == 5 and (out >= 0).all()


def test_texture_stratify_quota_and_strata():
    # 160 个点，纹理值均匀分布
    values = np.linspace(0.05, 0.95, 160)
    picked, audit = texture_stratify(_make_df(values), quota=120, random_state=42)
    assert len(picked) == 120
    assert sum(audit["quota_allocated"]) == 120
    # 三层都应被抽到
    assert picked["tex_stratum"].nunique() == 3


def test_texture_stratify_reproducible():
    values = np.linspace(0.05, 0.95, 160)
    p1, _ = texture_stratify(_make_df(values), quota=120, random_state=42)
    p2, _ = texture_stratify(_make_df(values), quota=120, random_state=42)
    assert p1["pixel_row"].tolist() == p2["pixel_row"].tolist()


def test_texture_stratify_all_same_value():
    # 全同值：分位点并列，仍应抽出 quota 个
    df = _make_df(np.full(160, 0.5))
    picked, audit = texture_stratify(df, quota=120, random_state=42)
    assert len(picked) == 120


def test_texture_stratify_pool_smaller_than_quota():
    df = _make_df(np.linspace(0.1, 0.9, 50))
    picked, audit = texture_stratify(df, quota=120, random_state=42)
    assert len(picked) == 50
    assert "warning" in audit


def test_texture_stratify_rejects_bad_input():
    df = _make_df([0.1, 0.2])
    with pytest.raises(ValueError):
        texture_stratify(df, quota=0)
    with pytest.raises(ValueError):
        texture_stratify(df.iloc[0:0], quota=10)
    with pytest.raises(KeyError):
        texture_stratify(df.drop(columns=["tex_hom"]), quota=1)


def test_texture_stratify_all_invalid_values():
    df = _make_df(np.full(20, -9999.0))
    picked, audit = texture_stratify(df, quota=10)
    assert picked.empty
    assert "warning" in audit


def test_valid_mask():
    arr = np.array([0.1, -9999.0, np.nan, 0.5], dtype=np.float32)
    assert _valid_mask(arr).tolist() == [True, False, False, True]


if __name__ == "__main__":
    import sys
    sys.exit(pytest.main([__file__, "-v"]))
