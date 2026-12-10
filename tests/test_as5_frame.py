# tests/test_as5_frame.py
# A-S5 过渡带抽样框纯函数单测（无网络、无真实数据、无绝对路径）
from __future__ import annotations

import sys
from pathlib import Path

import numpy as np
import pytest

ROOT = Path(__file__).resolve().parents[1]
if str(ROOT) not in sys.path:
    sys.path.insert(0, str(ROOT))

from src.dl.as5_frame import (
    CROPLAND, STRATUM_CODES, URBAN, WATER,
    assign_stratum, build_candidate_pool, disagreement_mask,
    exclude_near_points, sample_min_spacing, transition_mask,
)


# ---------- transition_mask ----------
def test_transition_mask_urban_band_and_low_margin():
    prob = np.array([[0.3, 0.5, 0.8], [0.45, 0.69, 0.1]])
    margin = np.array([[0.9, 0.9, 0.9], [0.9, 0.05, 0.9]])
    m = transition_mask(prob, margin)
    # 0.5, 0.69 在 [0.4,0.7]；(1,1) margin 0.05<0.2 也算
    assert m.tolist() == [[False, True, False], [True, True, False]]


def test_transition_mask_respects_valid():
    prob = np.full((2, 2), 0.5)
    margin = np.full((2, 2), 0.9)
    valid = np.array([[True, False], [False, True]])
    m = transition_mask(prob, margin, valid=valid)
    assert m.tolist() == [[True, False], [False, True]]


@pytest.mark.parametrize("lo,hi", [(0.7, 0.4), (0.5, 0.5), (-0.1, 0.5), (0.4, 1.1)])
def test_transition_mask_rejects_bad_band(lo, hi):
    with pytest.raises(ValueError):
        transition_mask(np.zeros((2, 2)), np.ones((2, 2)), urban_lo=lo, urban_hi=hi)


@pytest.mark.parametrize("mt", [0.0, -0.1, 1.1])
def test_transition_mask_rejects_bad_margin(mt):
    with pytest.raises(ValueError):
        transition_mask(np.zeros((2, 2)), np.ones((2, 2)), margin_thresh=mt)


def test_transition_mask_shape_mismatch():
    with pytest.raises(ValueError):
        transition_mask(np.zeros((2, 2)), np.ones((3, 3)))


# ---------- disagreement_mask ----------
def test_disagreement_mask_basic():
    a = np.array([[1, 2], [3, 4]])
    b = np.array([[1, 3], [3, 1]])
    m = disagreement_mask(a, b)
    assert m.tolist() == [[False, True], [False, True]]


def test_disagreement_mask_with_valid():
    a = np.array([[1, 2], [3, 4]])
    b = np.array([[2, 2], [3, 3]])
    valid = np.array([[True, False], [True, False]])
    m = disagreement_mask(a, b, valid=valid)
    # (1,0) 处 a==b==3，无分歧；故仅 (0,0) 命中
    assert m.tolist() == [[True, False], [False, False]]


def test_disagreement_mask_shape_mismatch():
    with pytest.raises(ValueError):
        disagreement_mask(np.zeros((2, 2)), np.zeros((2, 3)))


# ---------- build_candidate_pool ----------
def test_build_candidate_pool_union_and_source_bits():
    cnn = np.array([[True, False], [False, False]])
    vit = np.array([[False, True], [False, False]])
    dis = np.array([[False, False], [True, False]])
    valid = np.ones((2, 2), dtype=bool)
    cand, src = build_candidate_pool(cnn, vit, dis, valid)
    assert cand.tolist() == [[True, True], [True, False]]
    # 位编码：1=cnn, 2=vit, 4=dis
    assert src.tolist() == [[1, 2], [4, 0]]


def test_build_candidate_pool_excludes_water():
    cnn = np.ones((2, 2), dtype=bool)
    vit = np.zeros((2, 2), dtype=bool)
    dis = np.zeros((2, 2), dtype=bool)
    valid = np.ones((2, 2), dtype=bool)
    water = np.array([[True, False], [False, False]])
    cand, src = build_candidate_pool(cnn, vit, dis, valid, water_highconf=water)
    assert cand.tolist() == [[False, True], [True, True]]
    # 被排除的水域像元 source 也归零
    assert src[0, 0] == 0


def test_build_candidate_pool_non_2d_raises():
    with pytest.raises(ValueError):
        build_candidate_pool(np.ones((4,)), np.zeros((2, 2)),
                             np.zeros((2, 2)), np.ones((2, 2), dtype=bool))


# ---------- assign_stratum ----------
def test_assign_stratum_priority():
    # (0,0) 两模型都耕地 → cropland；(0,1) cnn=城镇,vit=耕地 → urban 优先
    cnn = np.array([[CROPLAND, URBAN], [WATER, 2]])
    vit = np.array([[CROPLAND, CROPLAND], [WATER, 2]])
    s = assign_stratum(cnn, vit)
    assert s.tolist() == [
        [STRATUM_CODES["cropland"], STRATUM_CODES["urban"]],
        [STRATUM_CODES["other"], STRATUM_CODES["other"]],
    ]


def test_assign_stratum_candidate_filters():
    cnn = np.array([[URBAN, CROPLAND]])
    vit = np.array([[URBAN, CROPLAND]])
    cand = np.array([[True, False]])
    s = assign_stratum(cnn, vit, candidate=cand)
    # 非候选像元归零为 other
    assert s.tolist() == [[STRATUM_CODES["urban"], STRATUM_CODES["other"]]]


def test_assign_stratum_shape_mismatch():
    with pytest.raises(ValueError):
        assign_stratum(np.zeros((2, 2)), np.zeros((2, 3)))


# ---------- exclude_near_points ----------
def test_exclude_near_points_basic():
    coords = np.array([[0.0, 0.0], [100.0, 0.0], [200.0, 0.0]])
    forbidden = np.array([[50.0, 0.0]])
    keep = exclude_near_points(coords, forbidden, min_dist=60.0)
    # 距 50 的距离：50(<60 排除)、50(排除)、150(保留)
    assert keep.tolist() == [False, False, True]


def test_exclude_near_points_empty_forbidden_keeps_all():
    coords = np.array([[0.0, 0.0], [1.0, 1.0]])
    keep = exclude_near_points(coords, np.empty((0, 2)), min_dist=10.0)
    assert keep.tolist() == [True, True]


def test_exclude_near_points_zero_dist_keeps_all():
    coords = np.array([[0.0, 0.0], [0.0, 0.0]])
    forbidden = np.array([[0.0, 0.0]])
    keep = exclude_near_points(coords, forbidden, min_dist=0.0)
    assert keep.tolist() == [True, True]


def test_exclude_near_points_bad_shapes():
    with pytest.raises(ValueError):
        exclude_near_points(np.zeros((3, 3)), np.zeros((2, 2)), 1.0)
    with pytest.raises(ValueError):
        exclude_near_points(np.zeros((3, 2)), np.zeros((2, 3)), 1.0)
    with pytest.raises(ValueError):
        exclude_near_points(np.zeros((3, 2)), np.zeros((2, 2)), -1.0)


# ---------- sample_min_spacing ----------
def test_sample_min_spacing_respects_spacing_and_count():
    # 点间距 200m，要求 ≥150m：任意 3 个都满足，贪心应取满 n=3
    coords = np.array([[0.0, 0.0], [200.0, 0.0], [400.0, 0.0], [600.0, 0.0]])
    idx = sample_min_spacing(coords, n=3, min_spacing=150.0, seed=42)
    assert len(idx) == 3
    sel = coords[idx]
    # 两两间距 ≥150
    for i in range(len(sel)):
        for j in range(i + 1, len(sel)):
            assert np.linalg.norm(sel[i] - sel[j]) >= 150.0


def test_sample_min_spacing_reproducible():
    coords = np.random.RandomState(0).rand(50, 2) * 1000
    a = sample_min_spacing(coords, n=10, min_spacing=100.0, seed=42)
    b = sample_min_spacing(coords, n=10, min_spacing=100.0, seed=42)
    assert np.array_equal(a, b)


def test_sample_min_spacing_large_spacing_returns_fewer():
    coords = np.array([[0.0, 0.0], [10.0, 0.0], [20.0, 0.0]])
    idx = sample_min_spacing(coords, n=3, min_spacing=1000.0, seed=1)
    assert len(idx) == 1  # 只能选一个


def test_sample_min_spacing_edge_cases():
    assert len(sample_min_spacing(np.empty((0, 2)), n=5, min_spacing=1.0)) == 0
    assert len(sample_min_spacing(np.array([[1.0, 2.0]]), n=0, min_spacing=1.0)) == 0


def test_sample_min_spacing_bad_inputs():
    with pytest.raises(ValueError):
        sample_min_spacing(np.zeros((3, 3)), n=1, min_spacing=1.0)
    with pytest.raises(ValueError):
        sample_min_spacing(np.zeros((3, 2)), n=-1, min_spacing=1.0)
    with pytest.raises(ValueError):
        sample_min_spacing(np.zeros((3, 2)), n=1, min_spacing=-1.0)


if __name__ == "__main__":
    sys.exit(pytest.main([__file__, "-v"]))
