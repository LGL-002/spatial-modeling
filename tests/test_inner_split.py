# tests/test_inner_split.py
# 内层划分：分层比例、可复现、无交集、边界与异常
import numpy as np
import pandas as pd
import pytest

from src.dl.inner_split import (
    INNER_TRAIN, INNER_VAL, INNER_SPLIT_VALUES,
    stratify_inner_split, split_subset_masks,
)

HAS_1992 = (pytest.importorskip("pathlib").Path
            ("data/sample/samples/1992/samples_1992_v1_B.csv").exists())


def _make_df(per_class=10, classes=(1, 2, 3, 4)):
    rows = []
    pid = 0
    for c in classes:
        for _ in range(per_class):
            rows.append({"point_id": f"p{pid}", "class_code": c, "split": "train"})
            pid += 1
    return pd.DataFrame(rows)


# ---------------- 正常场景 ----------------
def test_stratify_counts_default_80_20():
    df = _make_df(per_class=10)  # 40 行，每类 10
    out = stratify_inner_split(df, val_frac=0.2, seed=42)
    assert len(out) == 40
    for cls in (1, 2, 3, 4):
        sub = out[out.class_code == cls]
        assert (sub.inner_split == INNER_VAL).sum() == 2  # round(10*0.2)
        assert (sub.inner_split == INNER_TRAIN).sum() == 8


def test_all_rows_assigned_exactly_once():
    df = _make_df(per_class=7)
    out = stratify_inner_split(df, seed=1)
    assert set(out["inner_split"]) <= set(INNER_SPLIT_VALUES)
    assert out["inner_split"].notna().all()
    # 原 df 未被修改
    assert "inner_split" not in df.columns


def test_reproducible_same_seed():
    df = _make_df(per_class=11)
    a = stratify_inner_split(df, seed=42)["inner_split"].tolist()
    b = stratify_inner_split(df, seed=42)["inner_split"].tolist()
    assert a == b


def test_different_seed_generally_differs():
    df = _make_df(per_class=20)
    a = stratify_inner_split(df, seed=1)["inner_split"].tolist()
    b = stratify_inner_split(df, seed=2)["inner_split"].tolist()
    # 极小概率相同；这里种子差异足够大
    assert a != b


@pytest.mark.parametrize("val_frac,expected_val_per_class",
                         [(0.2, 2), (0.5, 5), (0.8, 8)])
def test_val_frac_changes_ratio(val_frac, expected_val_per_class):
    df = _make_df(per_class=10)
    out = stratify_inner_split(df, val_frac=val_frac, seed=7)
    assert (out[out.class_code == 1].inner_split == INNER_VAL).sum() == \
        expected_val_per_class


def test_split_subset_masks_alignment():
    df = _make_df(per_class=10)
    inner = stratify_inner_split(df, seed=42)
    inner.insert(0, "period", 1992)
    tr, iv = split_subset_masks(df, inner, 1992)
    assert tr.sum() + iv.sum() == len(df)
    assert (tr & iv).sum() == 0  # 互斥
    # 与 stratify 结果一致
    df2 = df.copy()
    df2["inner_split"] = inner["inner_split"].to_numpy()
    assert tr.sum() == (df2.inner_split == INNER_TRAIN).sum()
    assert iv.sum() == (df2.inner_split == INNER_VAL).sum()


# ---------------- 边界条件 ----------------
def test_single_class_dataset():
    df = _make_df(per_class=5, classes=(1,))
    out = stratify_inner_split(df, seed=3)
    assert len(out) == 5
    assert (out.inner_split == INNER_VAL).sum() == 1
    assert (out.inner_split == INNER_TRAIN).sum() == 4


def test_extreme_val_frac_zero_puts_all_in_train():
    df = _make_df(per_class=10)
    # val_frac 趋近 0 应全归 train（int(round(0))=0）
    out = stratify_inner_split(df, val_frac=1e-9, seed=42)
    assert (out.inner_split == INNER_VAL).sum() == 0
    assert (out.inner_split == INNER_TRAIN).sum() == len(df)


def test_val_frac_rounding_handles_small_class():
    # 每类 3 个，round(3*0.2)=1 → 每类 1 val
    df = _make_df(per_class=3)
    out = stratify_inner_split(df, val_frac=0.2, seed=0)
    for cls in (1, 2, 3, 4):
        assert (out[out.class_code == cls].inner_split == INNER_VAL).sum() == 1


def test_preserves_point_id_values():
    df = _make_df(per_class=2)
    out = stratify_inner_split(df, seed=42)
    assert set(out["point_id"]) == set(df["point_id"])


def test_integer_point_ids_compare_via_str():
    df = pd.DataFrame({"point_id": [1, 2, 3, 4], "class_code": [1, 1, 2, 2]})
    inner = stratify_inner_split(df, seed=42)
    inner.insert(0, "period", 1992)
    tr, iv = split_subset_masks(df, inner, 1992)
    assert tr.sum() + iv.sum() == 4


# ---------------- 异常输入 ----------------
def test_raises_on_missing_class_code():
    bad = pd.DataFrame({"point_id": ["a", "b"]})
    with pytest.raises(ValueError, match="class_code"):
        stratify_inner_split(bad)


def test_raises_on_missing_point_id():
    bad = pd.DataFrame({"class_code": [1, 2]})
    with pytest.raises(ValueError, match="point_id"):
        stratify_inner_split(bad)


def test_raises_on_empty_df():
    with pytest.raises(ValueError, match="为空"):
        stratify_inner_split(pd.DataFrame(columns=["point_id", "class_code"]))


def test_raises_on_bad_val_frac():
    df = _make_df(per_class=5)
    with pytest.raises(ValueError):
        stratify_inner_split(df, val_frac=0.0)
    with pytest.raises(ValueError):
        stratify_inner_split(df, val_frac=1.0)
    with pytest.raises(ValueError):
        stratify_inner_split(df, val_frac=-0.1)


def test_raises_on_non_dataframe():
    with pytest.raises(TypeError):
        stratify_inner_split([{"point_id": "a", "class_code": 1}])


def test_split_subset_masks_period_filter():
    df = _make_df(per_class=5)
    inner = stratify_inner_split(df, seed=42)
    inner.insert(0, "period", 2021)  # period 不匹配 → 全 False
    tr, iv = split_subset_masks(df, inner, 1992)
    assert tr.sum() == 0 and iv.sum() == 0


# ---------------- 真实数据集成（未交付则跳过）----------------
@pytest.mark.skipif(not HAS_1992, reason="真实样本未交付")
def test_make_inner_split_real_1992_conserved_and_no_overlap():
    from src.dl.inner_split import (
        make_inner_split, assert_no_overlap_with_official, INNER_TRAIN, INNER_VAL,
    )
    d = make_inner_split("1992", seed=42)
    assert len(d) == 336  # 官方 train 总数
    assert set(d["inner_split"]) <= set(INNER_SPLIT_VALUES)
    # 8:2 → 约 269 / 67
    n_tr = int((d.inner_split == INNER_TRAIN).sum())
    n_iv = int((d.inner_split == INNER_VAL).sum())
    assert n_tr + n_iv == 336
    assert abs(n_iv - round(336 * 0.2)) <= 4  # 分层舍入误差很小
    assert assert_no_overlap_with_official(d, "1992") is True


if __name__ == "__main__":
    import sys
    sys.exit(pytest.main([__file__, "-v"]))
