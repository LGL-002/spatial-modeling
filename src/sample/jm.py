# src/sample/jm.py
# ============================================================
# N2-S4 · 类间可分离性检验（Jeffries–Matusita 距离，成员B 唐磊）
# 依据：progress/guidance/N2-sample-guidance.md §4-S4、D8（2026-11-22 决策）
#
# 口径：
#   - 两期各自按 14 维特征（与 src.dl.constants.BAND_ORDER 一致）计算
#   - 指标固定为 JM 距离（D8 已拍板，TD 仅作备用不输出）
#   - 项目未定义 JM 通过阈值，**只报告不判定**（指导 §6 待确认 ③，AGENTS 红牌规则）
#   - JM 值域 [0, √2 ≈ 1.414]：0 完全重叠，越大越可分；常规经验 ≥1.9 为优（TD），
#     但本项目不套用任何跨项目阈值，仅登记数值。
# ============================================================
from __future__ import annotations

from pathlib import Path
from typing import Dict, List, Sequence, Tuple

import numpy as np

from src.dl.constants import BAND_ORDER, EPSG_CODE, RANDOM_STATE

VALID_CLASS_CODES: Tuple[int, ...] = (1, 2, 3, 4)
# JM 理论上限 √2；报告里同时给出 √2 归一化值便于横向比较
JM_MAX: float = float(np.sqrt(2.0))


# ============================================================
# 1. Bhattacharyya 距离 → JM 距离（两多元正态分布）
# ============================================================
def bhattacharyya_distance(X1: np.ndarray, X2: np.ndarray,
                           reg: float = 1e-6) -> float:
    """
    计算两类特征分布的 Bhattacharyya 距离 B。

    B = 1/8 · (μ1-μ2)ᵀ Σ_pool^{-1} (μ1-μ2)
        + 1/2 · ln(|Σ_pool| / √(|Σ1||Σ2|))
    其中 Σ_pool = (Σ1 + Σ2) / 2。

    Args:
        X1: (n1, d) 类 1 样本特征
        X2: (n2, d) 类 2 样本特征
        reg: 协方差对角加边项，防止样本少导致奇异

    Returns:
        B ≥ 0（数值不稳定时回退 0）

    Raises:
        ValueError: 输入非二维、两类特征维数不一致、某类样本 < 2
    """
    X1 = np.asarray(X1, dtype=float)
    X2 = np.asarray(X2, dtype=float)
    if X1.ndim != 2 or X2.ndim != 2:
        raise ValueError(f"X1/X2 必须为二维，得到 {X1.shape}/{X2.shape}")
    if X1.shape[1] != X2.shape[1]:
        raise ValueError(f"两类特征维数不一致：{X1.shape[1]} vs {X2.shape[1]}")
    if X1.shape[0] < 2 or X2.shape[0] < 2:
        raise ValueError("每类至少需要 2 个样本才能估计协方差")

    d = X1.shape[1]
    mu1 = X1.mean(axis=0)
    mu2 = X2.mean(axis=0)
    s1 = np.atleast_2d(np.cov(X1, rowvar=False))
    s2 = np.atleast_2d(np.cov(X2, rowvar=False))
    ridge = reg * np.eye(d)
    s1 = s1 + ridge
    s2 = s2 + ridge
    sp = (s1 + s2) / 2.0

    diff = (mu1 - mu2).reshape(-1, 1)
    try:
        quad = diff.T @ np.linalg.inv(sp) @ diff  # shape (1, 1)
        term1 = 0.125 * float(quad.item())
        _, logdet_sp = np.linalg.slogdet(sp)
        _, logdet_s1 = np.linalg.slogdet(s1)
        _, logdet_s2 = np.linalg.slogdet(s2)
        term2 = 0.5 * float(logdet_sp - 0.5 * (logdet_s1 + logdet_s2))
    except np.linalg.LinAlgError:
        return 0.0

    B = term1 + term2
    if not np.isfinite(B):
        return 0.0
    return max(float(B), 0.0)


def jm_distance(X1: np.ndarray, X2: np.ndarray, reg: float = 1e-6) -> float:
    """
    Jeffries–Matusita 距离：JM = √(2·(1 − e^(−B)))。

    B 很大时 e^(−B) → 0，JM → √2 ≈ 1.414（完全可分）。
    """
    B = bhattacharyya_distance(X1, X2, reg=reg)
    # exp(-B) 在 B 稍大时迅速下溢到 0，np.exp 已安全处理
    return float(np.sqrt(2.0 * (1.0 - np.exp(-B))))


# ============================================================
# 2. 多类 JM 矩阵
# ============================================================
def jm_matrix(features: np.ndarray, labels: np.ndarray,
              class_codes: Sequence[int] = VALID_CLASS_CODES
              ) -> Tuple[Dict[Tuple[int, int], float], Dict[int, int]]:
    """
    计算多类间两两 JM 距离矩阵。

    Args:
        features: (N, d) 全体样本特征
        labels: (N,) 类别码，与 features 行对齐
        class_codes: 参与计算的类别码顺序

    Returns:
        (pairs, counts)
            pairs: {(i, j): JM}，i < j，含全部类对
            counts: {class_code: 样本数}
    """
    features = np.asarray(features, dtype=float)
    labels = np.asarray(labels)
    if features.ndim != 2:
        raise ValueError(f"features 必须二维，得到 {features.shape}")
    if len(features) != len(labels):
        raise ValueError("features 与 labels 行数不一致")

    grouped: Dict[int, np.ndarray] = {}
    counts: Dict[int, int] = {}
    for c in class_codes:
        sub = features[labels == c]
        grouped[c] = sub
        counts[c] = int(len(sub))
        if len(sub) < 2:
            raise ValueError(
                f"类别 {c} 仅 {len(sub)} 个样本，无法估计协方差（至少需 2）"
            )

    pairs: Dict[Tuple[int, int], float] = {}
    codes = list(class_codes)
    for a in range(len(codes)):
        for b in range(a + 1, len(codes)):
            i, j = codes[a], codes[b]
            pairs[(i, j)] = jm_distance(grouped[i], grouped[j])
    return pairs, counts


# ============================================================
# 3. 从特征堆栈按点坐标提取 14 维特征（供驱动脚本与测试复用）
# ============================================================
def extract_features_at_points(tif_path: str | Path,
                               xy: Sequence[Tuple[float, float]]
                               ) -> np.ndarray:
    """
    用 rasterio.sample 在特征堆栈上按 (x, y) 投影坐标提取像元值。

    Args:
        tif_path: 14 维特征堆栈（data/feature/{period}_featureStack_v1_A.tif）
        xy: 点坐标列表，坐标系须与栅格一致（本项目 EPSG:32648）

    Returns:
        (N, C) float 数组，C 为波段数（应为 14）

    Raises:
        ValueError: 点数为 0；返回波段数与 BAND_ORDER 不一致
    """
    import rasterio

    xy = list(xy)
    if len(xy) == 0:
        raise ValueError("xy 为空，无点可提取")

    with rasterio.open(tif_path) as src:
        values = list(src.sample(xy))

    arr = np.asarray(values, dtype=float)
    if arr.ndim == 1:  # 单点时 sample 返回一维
        arr = arr.reshape(1, -1)
    if arr.shape[1] != len(BAND_ORDER):
        raise ValueError(
            f"特征堆栈波段数 {arr.shape[1]} 与约定 14 维不一致"
        )
    return arr


# ============================================================
# 冒烟自检（纯断言、无输出、不写文件；完整用例见 tests/test_jm.py）
# ============================================================
if __name__ == "__main__":
    rng = np.random.RandomState(RANDOM_STATE)
    # 两类可分：均值相距 5 个标准差
    Xa = rng.normal(0, 1, size=(200, 6))
    Xb = rng.normal(5, 1, size=(200, 6))
    jm_sep = jm_distance(Xa, Xb)
    assert jm_sep > 1.4, f"高度可分两类 JM 应接近 √2，得到 {jm_sep}"

    # 两类重叠：同分布
    Xc = rng.normal(0, 1, size=(200, 6))
    Xd = rng.normal(0, 1, size=(200, 6))
    jm_over = jm_distance(Xc, Xd)
    assert jm_over < 0.5, f"同分布两类 JM 应接近 0，得到 {jm_over}"
    assert jm_over < jm_sep - 0.9, "重叠类 JM 必须远小于可分类"

    # 4 类矩阵
    feats = np.vstack([Xa, Xb, Xc + 10, Xd - 10])
    labs = np.array([1] * 200 + [2] * 200 + [3] * 200 + [4] * 200)
    pairs, counts = jm_matrix(feats, labs)
    assert len(pairs) == 6, "4 类应产生 6 个类对"
    assert all(c == 200 for c in counts.values()), "每类样本数应为 200"
    for v in pairs.values():
        assert 0.0 <= v <= JM_MAX + 1e-9, "JM 必须在 [0, √2]"

    # 边界：每类仅 1 个样本应报错
    try:
        jm_distance(Xa[:1], Xb[:1])
        raise AssertionError("单样本应抛 ValueError")
    except ValueError:
        pass
