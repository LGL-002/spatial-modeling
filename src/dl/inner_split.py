# src/dl/inner_split.py
# ============================================================
# N4 v2 内层划分：从官方 train（336 点）按类别分层 8:2 切出
# inner_train / inner_val，仅 inner_val 用于早停；官方 valid（144 点）
# 不参与训练过程，只在训练结束后评价一次。
#
# 设计：stratify_inner_split 是纯函数（吃 DataFrame），便于无真实数据单测；
#       make_inner_split 负责从磁盘加载并落盘。
# ============================================================
from __future__ import annotations

import logging
from pathlib import Path
from typing import Optional

import numpy as np
import pandas as pd

from src.dl.constants import RANDOM_STATE
from src.dl.data_patch import load_samples_full

logger = logging.getLogger(__name__)

INNER_TRAIN = "inner_train"
INNER_VAL = "inner_val"
INNER_SPLIT_VALUES = (INNER_TRAIN, INNER_VAL)


def stratify_inner_split(
    train_df: pd.DataFrame,
    val_frac: float = 0.2,
    seed: int = RANDOM_STATE,
) -> pd.DataFrame:
    """对训练集行按 class_code 分层切 inner_train / inner_val。

    纯函数：不读磁盘、不写文件。输入须含 point_id、class_code 列；
    返回在输入基础上新增 inner_split 列的 DataFrame（不修改原 df）。

    切分规则：各类内 shuffle（固定 seed），取前 round(n*val_frac) 个为 inner_val，
    其余为 inner_train。用 np.random.default_rng 保证可复现。
    """
    if not isinstance(train_df, pd.DataFrame):
        raise TypeError("train_df 必须是 pandas.DataFrame")
    if train_df.empty:
        raise ValueError("train_df 为空，无法划分内层")
    for col in ("point_id", "class_code"):
        if col not in train_df.columns:
            raise ValueError(f"train_df 缺少必需列：{col}")
    if not 0.0 < val_frac < 1.0:
        raise ValueError(f"val_frac 必须在 (0,1) 内，收到 {val_frac}")

    out = train_df.copy()
    rng = np.random.default_rng(seed)
    split = np.empty(len(out), dtype=object)

    # 用位置索引而非 label，避免重复 index 干扰
    positions = np.arange(len(out))
    classes = out["class_code"].to_numpy()
    for cls in np.unique(classes):
        idx = positions[classes == cls]
        rng.shuffle(idx)  # 原地打乱，受同一 rng 控制 → 全函数可复现
        n_val = int(round(len(idx) * val_frac))
        n_val = max(0, min(n_val, len(idx)))
        split[idx[:n_val]] = INNER_VAL
        split[idx[n_val:]] = INNER_TRAIN

    out["inner_split"] = split
    return out


def make_inner_split(
    period: str,
    samples_version: str = "v1_B",
    val_frac: float = 0.2,
    seed: int = RANDOM_STATE,
) -> pd.DataFrame:
    """加载官方样本，取 split=='train' 的行做内层划分，返回含 period 列的 df。"""
    df = load_samples_full(period, samples_version)
    train_df = df[df["split"] == "train"]
    if train_df.empty:
        raise ValueError(
            f"{period}/{samples_version} 无 split=train 的样本，无法划分内层")
    out = stratify_inner_split(train_df, val_frac=val_frac, seed=seed)
    result = out[["point_id", "class_code", "inner_split"]].copy()
    result.insert(0, "period", int(period))
    result = result.sort_values(
        ["class_code", "inner_split", "point_id"]).reset_index(drop=True)
    logger.info("inner_split %s: inner_train=%d inner_val=%d (seed=%d)",
                period, int((result.inner_split == INNER_TRAIN).sum()),
                int((result.inner_split == INNER_VAL).sum()), seed)
    return result


def assert_no_overlap_with_official(
    inner_split_df: pd.DataFrame,
    period: str,
    samples_version: str = "v1_B",
) -> bool:
    """断言 inner_split 与官方 valid（144 点）无交集；有交集抛 AssertionError。"""
    official = load_samples_full(period, samples_version)
    valid_ids = set(official.loc[official["split"] == "valid", "point_id"].astype(str))
    inner_ids = set(inner_split_df["point_id"].astype(str))
    overlap = valid_ids & inner_ids
    if overlap:
        raise AssertionError(
            f"inner_split 与官方验证集交集非空，共 {len(overlap)} 个点："
            f"{sorted(overlap)[:5]}...")
    logger.info("inner_split 与官方 %d 个验证点无交集（period=%s）",
                len(valid_ids), period)
    return True


def save_inner_split(df: pd.DataFrame, out_path: str | Path) -> Path:
    out_path = Path(out_path)
    out_path.parent.mkdir(parents=True, exist_ok=True)
    df.to_csv(out_path, index=False, encoding="utf-8-sig")
    return out_path


def load_inner_split(path: str | Path) -> pd.DataFrame:
    df = pd.read_csv(path, encoding="utf-8-sig")
    missing = {"period", "point_id", "inner_split"} - set(df.columns)
    if missing:
        raise ValueError(f"inner_split 文件缺列：{missing}")
    bad = set(df["inner_split"].unique()) - set(INNER_SPLIT_VALUES)
    if bad:
        raise ValueError(f"inner_split 含非法取值：{bad}")
    return df


def split_subset_masks(
    train_df: pd.DataFrame,
    inner_split_df: pd.DataFrame,
    period: str,
) -> tuple[np.ndarray, np.ndarray]:
    """给定完整 train df 与 inner_split df，返回 (inner_train_mask, inner_val_mask)
    两个 bool 数组，长度与 train_df 一致。point_id 统一按 str 比较。"""
    inner = inner_split_df[inner_split_df["period"].astype(int) == int(period)]
    tr_ids = set(inner.loc[inner["inner_split"] == INNER_TRAIN, "point_id"].astype(str))
    iv_ids = set(inner.loc[inner["inner_split"] == INNER_VAL, "point_id"].astype(str))
    tr_mask = train_df["point_id"].astype(str).isin(tr_ids).to_numpy()
    iv_mask = train_df["point_id"].astype(str).isin(iv_ids).to_numpy()
    return tr_mask, iv_mask


if __name__ == "__main__":
    # 冒烟：用真实 1992 数据生成一份，断言无交集、总数守恒
    d = make_inner_split("1992")
    assert_no_overlap_with_official(d, "1992")
    assert len(d) == 336
    assert set(d["inner_split"]) <= set(INNER_SPLIT_VALUES)
    print("inner_split smoke OK:", d["inner_split"].value_counts().to_dict())
