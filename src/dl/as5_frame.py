# src/dl/as5_frame.py
# ============================================================
# A-S5 独立核查 · 过渡带抽样框（纯函数模块，numpy only，可单测）
#
# 职责：
#   1. 从逐像元概率面构建“过渡带”候选像元（城镇概率区间 / 低置信 margin / 模型分歧）
#   2. 对候选像元按“城镇过渡 / 耕地过渡 / 其他过渡”分层
#   3. 排除距已有样本点 < min_dist 的像元
#   4. 分层随机抽样并保证点间最小间距（random_state 固定，可复现）
#
# 不依赖 rasterio / geopandas / torch；坐标与 I/O 由 scripts/ 编排。
# 类别口径（1-based class_code）：1 城镇 urban，2 植被 vegetation，
#   3 耕地 cropland，4 水域 water。
# ============================================================
from __future__ import annotations

from typing import Optional, Tuple

import numpy as np

# 类别码（1-based，与 CLASS_MAP / 模型 0-based 输出 +1 对齐）
URBAN = 1
VEGETATION = 2
CROPLAND = 3
WATER = 4

# 分层编码（用于抽样框 CSV 的 stratum 字段）
STRATUM_OTHER = "other"
STRATUM_URBAN = "urban"
STRATUM_CROPLAND = "cropland"
STRATUM_CODES = {STRATUM_OTHER: 0, STRATUM_URBAN: 1, STRATUM_CROPLAND: 2}


def transition_mask(
    prob_urban: np.ndarray,
    margin: np.ndarray,
    valid: Optional[np.ndarray] = None,
    *,
    urban_lo: float = 0.4,
    urban_hi: float = 0.7,
    margin_thresh: float = 0.2,
) -> np.ndarray:
    """过渡带掩膜：城镇概率 ∈ [urban_lo, urban_hi] 或 置信间隔 margin < margin_thresh。

    Args:
        prob_urban: 城镇 softmax 概率 (H, W)，float。
        margin: top1−top2 概率间隔 (H, W)，float；越小越不确定。
        valid: 有效像元布尔掩膜 (H, W)；None 视为全有效。
        urban_lo / urban_hi: 城镇概率过渡区间（A-S5 口径 0.4–0.7）。
        margin_thresh: 低置信阈值（A-S5 口径 0.2）。

    Returns:
        bool (H, W)：True 表示该像元落入过渡带。
    """
    prob_urban = np.asarray(prob_urban)
    margin = np.asarray(margin)
    if prob_urban.shape != margin.shape:
        raise ValueError(
            f"prob_urban {prob_urban.shape} 与 margin {margin.shape} 形状不一致"
        )
    if not (0.0 <= urban_lo < urban_hi <= 1.0):
        raise ValueError(f"urban 区间需满足 0<=lo<hi<=1，got ({urban_lo}, {urban_hi})")
    if not (0.0 < margin_thresh <= 1.0):
        raise ValueError(f"margin_thresh 需在 (0,1]，got {margin_thresh}")

    in_urban_band = (prob_urban >= urban_lo) & (prob_urban <= urban_hi)
    low_margin = margin < margin_thresh
    mask = in_urban_band | low_margin
    if valid is not None:
        valid = np.asarray(valid, dtype=bool)
        if valid.shape != prob_urban.shape:
            raise ValueError(
                f"valid {valid.shape} 与 prob_urban {prob_urban.shape} 形状不一致"
            )
        mask = mask & valid
    return mask


def disagreement_mask(
    pred_a: np.ndarray,
    pred_b: np.ndarray,
    valid: Optional[np.ndarray] = None,
) -> np.ndarray:
    """两模型硬分类不一致的像元（= 高不确定候选）。"""
    pred_a = np.asarray(pred_a)
    pred_b = np.asarray(pred_b)
    if pred_a.shape != pred_b.shape:
        raise ValueError(
            f"pred_a {pred_a.shape} 与 pred_b {pred_b.shape} 形状不一致"
        )
    mask = pred_a != pred_b
    if valid is not None:
        valid = np.asarray(valid, dtype=bool)
        if valid.shape != pred_a.shape:
            raise ValueError(f"valid {valid.shape} 与 pred_a {pred_a.shape} 形状不一致")
        mask = mask & valid
    return mask


def build_candidate_pool(
    cnn_trans: np.ndarray,
    vit_trans: np.ndarray,
    disagree: np.ndarray,
    valid: np.ndarray,
    water_highconf: Optional[np.ndarray] = None,
) -> Tuple[np.ndarray, np.ndarray]:
    """合并 CNN 过渡 ∪ ViT 过渡 ∪ 模型分歧，得到候选池。

    Args:
        cnn_trans / vit_trans / disagree: bool (H, W)。
        valid: 有效像元 bool (H, W)（边界内）。
        water_highconf: 高置信水域 bool (H,W)，命中则排除；None 不排除。

    Returns:
        (candidate, source):
          candidate: bool (H, W)
          source: uint8 (H, W) 位编码 —— 1=CNN 过渡，2=ViT 过渡，4=分歧；
                  非候选像元为 0。
    """
    for name, arr in (("cnn_trans", cnn_trans), ("vit_trans", vit_trans),
                      ("disagree", disagree), ("valid", valid)):
        arr = np.asarray(arr)
        if arr.ndim != 2:
            raise ValueError(f"{name} 需为 2D，got {arr.ndim}D")
        if arr.shape != valid.shape:
            raise ValueError(f"{name} {arr.shape} 与 valid {valid.shape} 不一致")

    candidate = (cnn_trans | vit_trans | disagree) & np.asarray(valid, dtype=bool)
    if water_highconf is not None:
        water_highconf = np.asarray(water_highconf, dtype=bool)
        if water_highconf.shape != valid.shape:
            raise ValueError(
                f"water_highconf {water_highconf.shape} 与 valid {valid.shape} 不一致"
            )
        candidate = candidate & (~water_highconf)

    source = np.zeros(valid.shape, dtype="uint8")
    source[cnn_trans] |= 1
    source[vit_trans] |= 2
    source[disagree] |= 4
    source[~candidate] = 0
    return candidate, source


def assign_stratum(
    pred_cnn: np.ndarray,
    pred_vit: np.ndarray,
    candidate: Optional[np.ndarray] = None,
) -> np.ndarray:
    """为每个像元分配分层编码（仅在 candidate 内有意义）。

    规则（互斥，优先级从高到低）：
      urban    : CNN 或 ViT 任一预测为城镇 (1)
      cropland : 任一预测为耕地 (3) 且无一预测城镇
      other    : 其余（植被/水域边缘等）

    Returns:
        uint8 (H, W)：0=other, 1=urban, 2=cropland。
    """
    pred_cnn = np.asarray(pred_cnn)
    pred_vit = np.asarray(pred_vit)
    if pred_cnn.shape != pred_vit.shape:
        raise ValueError(
            f"pred_cnn {pred_cnn.shape} 与 pred_vit {pred_vit.shape} 形状不一致"
        )
    is_urban = (pred_cnn == URBAN) | (pred_vit == URBAN)
    is_cropland = (pred_cnn == CROPLAND) | (pred_vit == CROPLAND)
    stratum = np.full(pred_cnn.shape, STRATUM_CODES[STRATUM_OTHER], dtype="uint8")
    stratum[is_cropland & ~is_urban] = STRATUM_CODES[STRATUM_CROPLAND]
    stratum[is_urban] = STRATUM_CODES[STRATUM_URBAN]
    if candidate is not None:
        stratum = stratum.copy()
        stratum[~np.asarray(candidate, dtype=bool)] = STRATUM_CODES[STRATUM_OTHER]
    return stratum


def exclude_near_points(
    coords: np.ndarray,
    forbidden: np.ndarray,
    min_dist: float,
) -> np.ndarray:
    """返回 coords 中与任一 forbidden 点距离 ≥ min_dist 的布尔掩码。

    Args:
        coords: (K, 2) 候选点 xy（投影坐标，单位米）。
        forbidden: (M, 2) 需避开的样本点 xy。
        min_dist: 最小容许距离（米）。

    Returns:
        bool (K,)：True 表示该候选点可保留。

    注意：纯 numpy cdist 实现，适合中小 K；超大候选池请在脚本层用
    栅格化缓冲或 cKDTree 预过滤后再调用本函数做校验。
    """
    coords = np.asarray(coords, dtype=float)
    forbidden = np.asarray(forbidden, dtype=float)
    if coords.ndim != 2 or coords.shape[1] != 2:
        raise ValueError(f"coords 需为 (K,2)，got {coords.shape}")
    if forbidden.size == 0:
        return np.ones(coords.shape[0], dtype=bool)
    if forbidden.ndim != 2 or forbidden.shape[1] != 2:
        raise ValueError(f"forbidden 需为 (M,2)，got {forbidden.shape}")
    if min_dist < 0:
        raise ValueError(f"min_dist 不能为负，got {min_dist}")
    # (K, M) 距离矩阵 → 每行到最近 forbidden 的距离
    diff = coords[:, None, :] - forbidden[None, :, :]
    dist = np.sqrt((diff ** 2).sum(axis=2))
    nearest = dist.min(axis=1)
    return nearest >= min_dist


def sample_min_spacing(
    coords: np.ndarray,
    n: int,
    min_spacing: float,
    seed: int = 42,
) -> np.ndarray:
    """从 coords 中随机抽至多 n 个点，保证选中点两两间距 ≥ min_spacing。

    算法：固定 seed 打乱后贪心接受（与已选点的距离均 ≥ min_spacing）。
    若候选池不足以满足间距，返回数量可能 < n（调用方应检测并降级间距）。

    Args:
        coords: (K, 2) 候选点 xy。
        n: 目标抽样数。
        min_spacing: 选中点间最小间距（米）。
        seed: 随机种子（固定以复现）。

    Returns:
        int (m,) 选中点在 coords 中的下标，m ≤ n。
    """
    coords = np.asarray(coords, dtype=float)
    if coords.ndim != 2 or coords.shape[1] != 2:
        raise ValueError(f"coords 需为 (K,2)，got {coords.shape}")
    if n < 0:
        raise ValueError(f"n 不能为负，got {n}")
    if min_spacing < 0:
        raise ValueError(f"min_spacing 不能为负，got {min_spacing}")

    rng = np.random.default_rng(seed)
    K = coords.shape[0]
    if K == 0 or n == 0:
        return np.array([], dtype=int)

    order = rng.permutation(K)
    selected = []
    selected_xy = np.empty((0, 2), dtype=float)
    for idx in order:
        if len(selected) >= n:
            break
        xy = coords[idx]
        if selected_xy.shape[0] == 0:
            selected.append(int(idx))
            selected_xy = np.vstack([selected_xy, xy[None, :]])
            continue
        d = np.sqrt(((selected_xy - xy[None, :]) ** 2).sum(axis=1))
        if (d >= min_spacing).all():
            selected.append(int(idx))
            selected_xy = np.vstack([selected_xy, xy[None, :]])
    return np.asarray(selected, dtype=int)
