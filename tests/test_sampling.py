# tests/test_sampling.py
# ============================================================
# N2 采样模块单元测试
# 覆盖：正常（掩膜/间距/配额/划分/字段/导出）、边界（极少像元、间距过滤耗尽）、
#       异常（空掩膜、非法 period/间距/类别、配额不足、跨期混分）
# 真实数据用例：特征堆栈已交付则实测掩膜口径，未交付按 AGENTS §七.4 skip
# ============================================================
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))

import numpy as np
import pandas as pd
import geopandas as gpd
import pytest
from affine import Affine
from scipy.spatial.distance import pdist

from src.dl.constants import CLASS_MAP, RANDOM_STATE
from src.sample.sampling import (
    MIN_DISTANCE,
    SAMPLE_FIELDS,
    export_samples,
    finalize_sample_fields,
    generate_candidates,
    load_feature_mask,
    split_train_valid,
    stack_valid_mask,
    stratified_quota_select,
    validate_period,
)

TRANSFORM_30M = Affine(30.0, 0.0, 500000.0, 0.0, -30.0, 4100000.0)


# ------------------------------------------------------------
# 合成工具
# ------------------------------------------------------------
def make_mask(height=80, width=100, invalid_top=5):
    mask = np.ones((height, width), dtype=bool)
    mask[:invalid_top, :] = False
    return mask


def make_candidates(n=300, min_distance=60.0, seed=RANDOM_STATE):
    return generate_candidates(make_mask(), TRANSFORM_30M,
                               n_candidates=n, min_distance=min_distance, seed=seed)


def make_labeled_gdf(per_class=40, seed=RANDOM_STATE):
    """构造 4 类各 per_class 个点的带标签 GeoDataFrame（几何均匀铺开）。"""
    rng = np.random.RandomState(seed)
    codes = np.repeat([1, 2, 3, 4], per_class)
    xs = 500000.0 + np.arange(len(codes)) * 60.0
    ys = 4100000.0 - rng.rand(len(codes)) * 1000.0
    return gpd.GeoDataFrame(
        {"class_code": codes, "pixel_row": np.arange(len(codes)),
         "pixel_col": np.arange(len(codes)), "x_32648": xs, "y_32648": ys},
        geometry=gpd.points_from_xy(xs, ys), crs="EPSG:32648",
    )


# ------------------------------------------------------------
# stack_valid_mask：正常与异常
# ------------------------------------------------------------
def test_valid_mask_excludes_pixel_with_any_nodata_band():
    stack = np.zeros((3, 4, 5), dtype="float32")
    stack[0, 1, 2] = -9999.0   # 单波段命中 → 整像元排除
    stack[2, 3, 4] = -9999.0
    mask = stack_valid_mask(stack)
    assert mask.shape == (4, 5)
    assert mask.dtype == bool
    assert not mask[1, 2] and not mask[3, 4]
    assert mask.sum() == 4 * 5 - 2


def test_valid_mask_all_valid_and_all_invalid():
    assert stack_valid_mask(np.zeros((14, 6, 7), dtype="float32")).all()
    full_nodata = np.full((14, 6, 7), -9999.0, dtype="float32")
    assert not stack_valid_mask(full_nodata).any()


def test_valid_mask_nan_treated_invalid():
    stack = np.zeros((2, 3, 3), dtype="float32")
    stack[1, 0, 0] = np.nan
    assert not stack_valid_mask(stack)[0, 0]


@pytest.mark.parametrize("bad_stack", [
    np.zeros((10, 10), dtype="float32"),
    np.zeros((14, 5, 5, 1), dtype="float32"),
])
def test_valid_mask_rejects_non_3d(bad_stack):
    with pytest.raises(ValueError, match="3D"):
        stack_valid_mask(bad_stack)


# ------------------------------------------------------------
# generate_candidates：正常场景
# ------------------------------------------------------------
def test_candidates_within_mask_and_crs():
    cand = make_candidates()
    assert len(cand) > 0
    assert cand.crs.to_epsg() == 32648
    mask = make_mask()
    assert mask[cand["pixel_row"].to_numpy(), cand["pixel_col"].to_numpy()].all()


def test_candidates_min_distance_enforced():
    cand = make_candidates(n=300, min_distance=60.0)
    xy = cand[["x_32648", "y_32648"]].to_numpy()
    assert pdist(xy).min() >= 60.0


@pytest.mark.parametrize("period,expected_dist", [("1992", 60.0), ("2021", 30.0)])
def test_min_distance_matches_two_pixel_rule(period, expected_dist):
    """约定 §6：最小间距 ≥2 像元，1992 期 60 m、2021 期 30 m。"""
    assert MIN_DISTANCE[period] == expected_dist


def test_candidates_pixel_center_coordinates():
    cand = make_candidates(n=50)
    row, col = int(cand.iloc[0]["pixel_row"]), int(cand.iloc[0]["pixel_col"])
    expected_x = TRANSFORM_30M.c + (col + 0.5) * 30.0
    expected_y = TRANSFORM_30M.f - (row + 0.5) * 30.0
    assert cand.iloc[0]["x_32648"] == pytest.approx(expected_x)
    assert cand.iloc[0]["y_32648"] == pytest.approx(expected_y)
    assert cand.iloc[0].geometry.x == pytest.approx(expected_x)


def test_candidates_reproducible_same_seed():
    a = make_candidates(seed=RANDOM_STATE)
    b = make_candidates(seed=RANDOM_STATE)
    assert a[["pixel_row", "pixel_col"]].equals(b[["pixel_row", "pixel_col"]])


def test_candidates_avoid_existing_points():
    existing = np.array([[500000.0 + 1500.0, 4100000.0 - 1500.0]])
    cand = generate_candidates(make_mask(), TRANSFORM_30M, n_candidates=200,
                               min_distance=60.0, existing_xy=existing)
    xy = cand[["x_32648", "y_32648"]].to_numpy()
    d = np.sqrt(((xy - existing[0]) ** 2).sum(axis=1))
    assert d.min() >= 60.0


# ------------------------------------------------------------
# generate_candidates：边界与异常
# ------------------------------------------------------------
def test_candidates_single_valid_pixel():
    mask = np.zeros((10, 10), dtype=bool)
    mask[5, 5] = True
    cand = generate_candidates(mask, TRANSFORM_30M, n_candidates=100, min_distance=60.0)
    assert len(cand) == 1
    assert cand.iloc[0]["pixel_row"] == 5 and cand.iloc[0]["pixel_col"] == 5


def test_candidates_fewer_than_requested_after_filter():
    """有效像元少且密集时，间距过滤后数量远小于请求值，不应报错。"""
    mask = np.zeros((10, 10), dtype=bool)
    mask[0:2, 0:2] = True  # 仅 4 像元（60×60 m）
    cand = generate_candidates(mask, TRANSFORM_30M, n_candidates=500, min_distance=60.0)
    assert 0 < len(cand) <= 4


def test_candidates_empty_mask_raises():
    with pytest.raises(ValueError, match="有效掩膜为空"):
        generate_candidates(np.zeros((10, 10), dtype=bool), TRANSFORM_30M,
                            n_candidates=10, min_distance=60.0)


@pytest.mark.parametrize("bad_dist", [0.0, -30.0])
def test_candidates_nonpositive_distance_raises(bad_dist):
    with pytest.raises(ValueError, match="min_distance"):
        generate_candidates(make_mask(), TRANSFORM_30M,
                            n_candidates=10, min_distance=bad_dist)


@pytest.mark.parametrize("bad_n", [0, -5])
def test_candidates_nonpositive_count_raises(bad_n):
    with pytest.raises(ValueError, match="n_candidates"):
        generate_candidates(make_mask(), TRANSFORM_30M,
                            n_candidates=bad_n, min_distance=60.0)


# ------------------------------------------------------------
# stratified_quota_select
# ------------------------------------------------------------
def test_quota_select_counts_and_reproducible():
    cand = make_candidates(n=300)
    cand["prelabel"] = np.tile([1, 2, 3, 4], len(cand) // 4 + 1)[:len(cand)]
    sel1 = stratified_quota_select(cand, "prelabel", quota=20)
    sel2 = stratified_quota_select(cand, "prelabel", quota=20)
    assert len(sel1) == 80
    assert (sel1["prelabel"].value_counts() == 20).all()
    assert sel1[["pixel_row", "pixel_col"]].equals(sel2[["pixel_row", "pixel_col"]])


def test_quota_select_insufficient_class_raises():
    gdf = make_labeled_gdf(per_class=10)
    with pytest.raises(ValueError, match="候选不足"):
        stratified_quota_select(gdf, "class_code", quota=20)


@pytest.mark.parametrize("bad_code", [0, 5, -1])
def test_quota_select_invalid_label_raises(bad_code):
    gdf = make_labeled_gdf(per_class=5)
    gdf.loc[gdf.index[0], "class_code"] = bad_code
    with pytest.raises(ValueError, match="非法类别值"):
        stratified_quota_select(gdf, "class_code", quota=2)


# ------------------------------------------------------------
# split_train_valid：7:3 分层、每期独立、valid 下限
# ------------------------------------------------------------
def test_split_ratio_stratified_120_per_class():
    """约定 §6 目标口径：每类 120 → train 84 / valid 36。"""
    gdf = make_labeled_gdf(per_class=120)
    out = split_train_valid(gdf)
    assert set(out["split"].unique()) == {"train", "valid"}
    for code in (1, 2, 3, 4):
        sub = out[out["class_code"] == code]
        assert (sub["split"] == "train").sum() == 84
        assert (sub["split"] == "valid").sum() == 36


def test_split_reproducible_same_seed():
    gdf = make_labeled_gdf(per_class=40)
    a = split_train_valid(gdf, min_valid_per_class=5)
    b = split_train_valid(gdf, min_valid_per_class=5)
    assert a["split"].equals(b["split"])


def test_split_rejects_multiple_periods():
    gdf = make_labeled_gdf(per_class=40)
    gdf["period"] = 1992
    gdf.loc[gdf.index[:10], "period"] = 2021
    with pytest.raises(ValueError, match="每期独立"):
        split_train_valid(gdf, min_valid_per_class=5)


def test_split_enforces_min_valid_per_class():
    gdf = make_labeled_gdf(per_class=10)  # valid 仅 3/类
    with pytest.raises(ValueError, match="验证集"):
        split_train_valid(gdf, min_valid_per_class=30)


def test_split_rejects_invalid_class_code():
    gdf = make_labeled_gdf(per_class=40)
    gdf.loc[gdf.index[0], "class_code"] = 9
    with pytest.raises(ValueError, match="非法类别值"):
        split_train_valid(gdf, min_valid_per_class=5)


# ------------------------------------------------------------
# finalize_sample_fields / validate_period
# ------------------------------------------------------------
def make_final_input(per_class=40):
    gdf = make_labeled_gdf(per_class=per_class)
    return split_train_valid(gdf, min_valid_per_class=5)


def test_finalize_fields_complete_and_typed():
    fin = finalize_sample_fields(make_final_input(), "1992")
    assert list(fin.columns[:-1]) == SAMPLE_FIELDS
    assert (fin["period"] == 1992).all()
    assert pd.api.types.is_integer_dtype(fin["period"])
    assert fin["point_id"].is_unique
    assert fin["point_id"].str.startswith("1992_").all()
    assert set(fin["class_name"]) <= set(CLASS_MAP.values())  # 英文（D3）
    assert all(len(c) <= 10 for c in SAMPLE_FIELDS), "shp 字段名须 ≤10 字符"


def test_finalize_class_name_mapping_correct():
    fin = finalize_sample_fields(make_final_input(), "2021")
    for code, name in CLASS_MAP.items():
        assert (fin.loc[fin["class_code"] == code, "class_name"] == name).all()


@pytest.mark.parametrize("bad_period", ["1993", "2000", "abc"])
def test_validate_period_rejects_unknown(bad_period):
    with pytest.raises(ValueError, match="period"):
        validate_period(bad_period)
    with pytest.raises(ValueError, match="period"):
        finalize_sample_fields(make_final_input(), bad_period)


def test_finalize_requires_split_column():
    gdf = make_labeled_gdf(per_class=10)
    with pytest.raises(ValueError, match="split"):
        finalize_sample_fields(gdf, "1992")


# ------------------------------------------------------------
# export_samples：双格式导出与回读（tmp_path，不写真实 data/sample）
# ------------------------------------------------------------
@pytest.mark.parametrize("period", ["1992", "2021"])
def test_export_roundtrip_shp_and_csv(tmp_path, period):
    fin = finalize_sample_fields(make_final_input(), period)
    shp_path, csv_path = export_samples(fin, period, out_dir=tmp_path)

    assert shp_path.name == f"samples_{period}_v1_B.shp"  # 约定 §7 命名（D2）
    assert csv_path.name == f"samples_{period}_v1_B.csv"
    assert shp_path.parent == tmp_path / "samples" / period  # 按样本根分期次归档
    assert shp_path.exists() and csv_path.exists()

    back = gpd.read_file(shp_path)
    assert len(back) == len(fin)
    assert back.crs.to_epsg() == 32648
    assert set(back["split"].unique()) == {"train", "valid"}

    df = pd.read_csv(csv_path)
    assert len(df) == len(fin)
    assert "geometry" not in df.columns
    assert {"x_32648", "y_32648", "pixel_row", "pixel_col"} <= set(df.columns)
    assert (df["period"] == int(period)).all()


# ------------------------------------------------------------
# 真实特征堆栈（已交付则实测；未交付 skip，不依赖网络）
# ------------------------------------------------------------
@pytest.mark.parametrize("period,res", [("1992", 30.0), ("2021", 15.0)])
def test_real_feature_mask_with_boundary(period, res):
    tif = Path(f"data/feature/{period}_featureStack_v1_A.tif")
    boundary = Path("data/raw/longquanyi_boundary_v1.shp")
    if not (tif.exists() and boundary.exists()):
        pytest.skip("真实特征堆栈或区界未交付")

    mask, transform, crs = load_feature_mask(tif, boundary)
    assert mask.any(), "有效掩膜不应为空"
    assert abs(transform.a) == pytest.approx(res)
    # readme_s3：两期有效占比约 65%，区界相交后不应高于全图有效占比
    assert 0.3 < mask.mean() < 0.8

    cand = generate_candidates(mask, transform, n_candidates=200,
                               min_distance=MIN_DISTANCE[period])
    assert len(cand) > 0
    assert mask[cand["pixel_row"].to_numpy(), cand["pixel_col"].to_numpy()].all()
    xy = cand[["x_32648", "y_32648"]].to_numpy()
    if len(cand) > 1:
        assert pdist(xy).min() >= MIN_DISTANCE[period]


if __name__ == "__main__":
    raise SystemExit(pytest.main([__file__, "-v"]))
