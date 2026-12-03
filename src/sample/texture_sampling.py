# src/sample/texture_sampling.py
# ============================================================
# 纹理分层采样 —— 对照实验 v2 样本集生成
#
# 唯一变量：采样规则。基线 v1 用分层随机 + 2 像元间距；
# 本模块按 GLCM_HOM（第 13 波段，同质性，值域 0—1）在类内做三分位分层，
# 用最大余数法配额 120，层内 seed=42 无放回随机抽。
#
# 其余全部冻结：同一份判读台账、同一特征堆栈、同一 7:3 分层与 seed=42。
# ============================================================
from __future__ import annotations

import logging
from pathlib import Path
from typing import Dict, List, Tuple, Optional

import numpy as np
import pandas as pd

from src.dl.data_patch import load_feature_stack
from src.dl.constants import BAND_ORDER, RANDOM_STATE

logger = logging.getLogger(__name__)

# GLCM_HOM 在 BAND_ORDER 里的索引（从 0 开始）
GLCM_HOM_INDEX = BAND_ORDER.index("glcm_homogeneity")
# 有效掩膜：排除 -9999 / NaN
_NODATA_THRESHOLD = -9000.0


def _valid_mask(arr: np.ndarray) -> np.ndarray:
    """返回 bool 数组，True 表示该位置为有效值（非 -9999 且有限）。"""
    return (arr > _NODATA_THRESHOLD) & np.isfinite(arr)


def read_review_pool(period: str) -> pd.DataFrame:
    """
    读 N2 判读台账，返回所有 final_label 非空的候选点。

    Args:
        period: "1992" 或 "2021"
    Returns:
        DataFrame，含 pixel_row, pixel_col, final_label (int), x_32648, y_32648 等
    """
    if period not in ("1992", "2021"):
        raise ValueError(f"period 必须 '1992' 或 '2021'，收到 '{period}'")

    csv_path = Path(f"data/sample/review_{period}_v1_B.csv")
    if not csv_path.exists():
        raise FileNotFoundError(f"判读台账不存在：{csv_path}")

    df = pd.read_csv(csv_path, encoding="utf-8-sig")
    df["final_label"] = pd.to_numeric(df.get("final_label"), errors="coerce")
    df = df[df["final_label"].notna()].copy()
    df["final_label"] = df["final_label"].astype(int)
    # 只保留合法 class_code（1..4）
    df = df[df["final_label"].isin([1, 2, 3, 4])].reset_index(drop=True)
    if df.empty:
        raise ValueError(f"判读台账 {csv_path} 没有有效 final_label")
    return df


def attach_texture(df: pd.DataFrame, period: str) -> pd.DataFrame:
    """
    给判读台账每个点附加 GLCM_HOM 值（第 13 波段）。

    Args:
        df: read_review_pool 的输出
        period: 期次（用于 load_feature_stack）
    Returns:
        新 DataFrame，多一列 tex_hom（float）；纹理在 -9000 外的点被标记为 -9999
    """
    stack = load_feature_stack(period)
    hom = stack[GLCM_HOM_INDEX]  # (H, W)
    valid_hom = _valid_mask(hom)

    rows = df["pixel_row"].to_numpy().astype(int)
    cols = df["pixel_col"].to_numpy().astype(int)

    # 边界检查
    H, W = hom.shape
    oob = (rows < 0) | (rows >= H) | (cols < 0) | (cols >= W)
    tex = np.full(len(df), -9999.0, dtype=np.float32)
    in_bounds = ~oob
    tex[in_bounds] = hom[rows[in_bounds], cols[in_bounds]]
    # 掩膜内无效的点也置 -9999
    mask_invalid = in_bounds & (~valid_hom[rows[in_bounds], cols[in_bounds]])
    tex[np.where(in_bounds)[0][mask_invalid]] = -9999.0

    out = df.copy()
    out["tex_hom"] = tex
    return out


def _largest_remainder(total: int, fractions: np.ndarray) -> np.ndarray:
    """
    最大余数法：按比例分配整数配额，合计等于 total。

    Args:
        total: 总配额
        fractions: 各层候选数比例（和可以 !=1，内部会归一化）
    Returns:
        int 数组，和为 total
    """
    frac = np.asarray(fractions, dtype=np.float64)
    frac = frac / frac.sum() * total
    base = np.floor(frac).astype(int)
    rem = total - base.sum()
    # 取小数部分最大的 rem 个 +1
    dec = frac - base
    order = np.argsort(-dec)
    for i in range(rem):
        base[order[i]] += 1
    return base


def texture_stratify(
    class_df: pd.DataFrame,
    quota: int,
    random_state: int = RANDOM_STATE,
    n_strata: int = 3,
) -> Tuple[pd.DataFrame, Dict]:
    """
    对单类做纹理分层抽样。

    分层规则（类内独立）：
    - 取 tex_hom 在有效候选里的分位点 (1/n_strata, 2/n_strata, ...)
      例 n_strata=3：q1=33.3%、q2=66.7%
    - 分配：按各层候选数比例用最大余数法分到 quota
    - 层内：RandomState(seed) 无放回随机抽，配额不足全取
    - 无效 tex_hom（-9999）的点不参与分层、也不参与抽取

    Args:
        class_df: 单类候选 DataFrame，必须含 tex_hom 列
        quota: 配额（如 120）
        random_state: 随机种子
        n_strata: 分层数，默认 3（低/中/高）

    Returns:
        抽中的子 DataFrame + 分层审计信息 dict
    """
    if quota <= 0:
        raise ValueError(f"quota 必须 >0，收到 {quota}")
    if class_df.empty:
        raise ValueError("class_df 为空")
    if "tex_hom" not in class_df.columns:
        raise KeyError("class_df 缺少 tex_hom 列，请先调 attach_texture")
    if n_strata <= 0:
        raise ValueError(f"n_strata 必须 >0，收到 {n_strata}")

    valid = class_df[class_df["tex_hom"] > _NODATA_THRESHOLD].copy()
    if valid.empty:
        logger.warning("该类所有候选点 tex_hom 均无效，全返回空 DataFrame")
        return class_df.iloc[0:0].copy(), {
            "strata": [],
            "quota_allocated": [],
            "candidates_per_stratum": [],
            "warning": "all tex_hom invalid",
        }

    rng = np.random.RandomState(random_state)
    sorted_vals = np.sort(valid["tex_hom"].to_numpy())

    # 算分位点
    qs = []
    for i in range(1, n_strata):
        qs.append(np.percentile(sorted_vals, 100.0 * i / n_strata))

    # 分层标签（0..n_strata-1）
    strata_labels = np.digitize(valid["tex_hom"].to_numpy(), qs, right=False)
    valid = valid.copy()
    valid["tex_stratum"] = strata_labels

    strata_counts = valid["tex_stratum"].value_counts().sort_index()
    all_labels = list(range(n_strata))
    counts_full = np.array([strata_counts.get(l, 0) for l in all_labels])

    if counts_full.sum() < quota:
        logger.warning(
            "该类有效候选数 %d < quota=%d，全部取入", counts_full.sum(), quota
        )
        picked = valid.copy()
        audit = {
            "strata": all_labels,
            "quota_allocated": counts_full.tolist(),
            "candidates_per_stratum": counts_full.tolist(),
            "warning": "pool smaller than quota, took all",
        }
        return picked, audit

    # 最大余数法分配额
    allocated = _largest_remainder(quota, counts_full.astype(float))
    # 候选不足的层：全取，多出的配额回给其他层
    for s in all_labels:
        if allocated[s] > counts_full[s]:
            allocated[s] = counts_full[s]
    # 回补：按比例给剩余层
    remaining = quota - allocated.sum()
    if remaining > 0:
        eligible = [s for s in all_labels if allocated[s] < counts_full[s]]
        while remaining > 0 and eligible:
            # 选可用候选最多的层优先补 1
            best = max(eligible, key=lambda s: counts_full[s] - allocated[s])
            allocated[best] += 1
            if allocated[best] >= counts_full[best]:
                eligible.remove(best)
            remaining -= 1

    # 层内无放回随机抽
    pick_idx = []
    for s in all_labels:
        s_df = valid[valid["tex_stratum"] == s]
        need = allocated[s]
        if need == 0 or s_df.empty:
            continue
        if need >= len(s_df):
            pick_idx.extend(s_df.index.tolist())
        else:
            take = rng.choice(s_df.index.to_numpy(), size=need, replace=False)
            pick_idx.extend(take.tolist())

    picked = valid.loc[pick_idx].copy()
    audit = {
        "strata": all_labels,
        "quota_allocated": allocated.tolist(),
        "candidates_per_stratum": counts_full.tolist(),
        "q_boundaries": [float(x) for x in qs],
        "n_strata": n_strata,
    }
    return picked, audit


def build_texture_sample_set(
    period: str,
    quota_per_class: int = 120,
    random_state: int = RANDOM_STATE,
    n_strata: int = 3,
) -> Tuple[pd.DataFrame, List[Dict]]:
    """
    生成单期纹理分层样本集。

    Args:
        period: "1992" / "2021"
        quota_per_class: 每类配额，默认 120
        random_state: 随机种子，默认 42
        n_strata: 分层数，默认 3
    Returns:
        (picked_full_df, audits_list)
          picked_full_df: 抽中的样本，含 tex_hom / tex_stratum 审计列，尚未划分 train/valid
          audits_list: 每类一份审计 dict
    """
    pool = read_review_pool(period)
    pool = attach_texture(pool, period)

    class_codes = sorted(pool["final_label"].unique())
    all_picked = []
    audits = []
    for cc in class_codes:
        c_df = pool[pool["final_label"] == cc].reset_index(drop=True)
        picked, audit = texture_stratify(
            c_df, quota=quota_per_class,
            random_state=random_state, n_strata=n_strata,
        )
        audit["class_code"] = int(cc)
        audit["period"] = int(period)
        audits.append(audit)
        if picked.empty:
            logger.warning("class_code=%d 抽得 0 点", cc)
            continue
        all_picked.append(picked)

    if not all_picked:
        raise RuntimeError(f"{period} 期四类全部抽得 0 点，无法构建样本集")

    full = pd.concat(all_picked, ignore_index=True)
    # 用 int 列替代 final_label 命名为 class_code
    full = full.rename(columns={"final_label": "class_code"})
    full["period"] = int(period)
    return full, audits


if __name__ == "__main__":
    logging.basicConfig(level=logging.INFO, format="%(message)s")
    for p in ("1992", "2021"):
        df, audits = build_texture_sample_set(p, quota_per_class=120)
        print(f"{p}: {len(df)} 点")
        print(df["class_code"].value_counts().sort_index().to_dict())
        for a in audits:
            print(f"  class {a['class_code']}: quota={a['quota_allocated']} "
                  f"pool={a['candidates_per_stratum']}")
