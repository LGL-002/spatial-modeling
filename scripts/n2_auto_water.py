"""N2 水系自动补标（以人工水系锚点为基准）。

场景：成员B 已人工标注若干水系点（final_label=4），其余点未标。
本脚本以真实 MNDWI 波段（从特征堆栈 descriptions 动态识别）为主判据，
把「未标注 且 MNDWI > 阈值」的点补标为 4，并在 note 列留痕，便于人工复核。

判据依据（1992 期实测）：61 个手工水系锚点 MNDWI 均值 +0.15、75% 为正值；
MNDWI>0 的未标注点全部落在 prelabel=4 / water_prior=1 的既有水域候选内，零误伤其他类。
阈值放宽到 -0.1 起就开始混入植被/耕地，故默认 0.0。

用法：
    python scripts/n2_auto_water.py --period 1992 --dry-run     # 只统计，不写文件
    python scripts/n2_auto_water.py --period 1992 --apply       # 写回（自动备份原文件）

约束：
  - 不覆盖已标注点（final_label 已为 1—4 的行一律不动）。
  - 不臆测低 MNDWI 水系（如植被覆盖沟渠），此类点保持空值，仅统计并在报告中提示。
  - 写回前自动备份到 log/backup/。
"""
from __future__ import annotations

import argparse
import logging
import shutil
from datetime import datetime
from pathlib import Path

import numpy as np
import pandas as pd
import rasterio

ROOT = Path(__file__).resolve().parents[1]
REVIEW_DIR = ROOT / "data" / "sample"
FEATURE_DIR = ROOT / "data" / "feature"
BACKUP_DIR = ROOT / "log" / "backup"

LABEL_COL = "final_label"
NOTE_COL = "note"
WATER_CODE = 4
VALID_CODES = [1, 2, 3, 4]

log = logging.getLogger("n2_auto_water")


def mndwi_band_index(ds: rasterio.DatasetReader) -> int:
    """从 descriptions 动态定位 MNDWI 波段（0 基），避免硬编码顺序。"""
    desc = [(d or "").upper() for d in ds.descriptions]
    if "MNDWI" not in desc:
        raise ValueError(f"特征堆栈缺少 MNDWI 波段描述，实际为 {ds.descriptions}")
    return desc.index("MNDWI")


def resolve_label_col(df: pd.DataFrame) -> str:
    """定位标注列。若表头被误改（如 Excel 编辑），按「紧邻 note 之前」修正为 final_label。"""
    if LABEL_COL in df.columns:
        return LABEL_COL
    if NOTE_COL not in df.columns:
        raise ValueError(f"缺少 {LABEL_COL} 列，且无 {NOTE_COL} 列可推断标注列，实际列：{list(df.columns)}")
    idx = list(df.columns).index(NOTE_COL)
    if idx == 0:
        raise ValueError(f"无法推断标注列：{NOTE_COL} 位于首列，实际列：{list(df.columns)}")
    return list(df.columns)[idx - 1]


def run(period: str, threshold: float, apply: bool,
        sample_dir: Path | None = None) -> dict:
    review = (Path(sample_dir) if sample_dir else REVIEW_DIR) / f"review_{period}_v1_B.csv"
    stack = FEATURE_DIR / f"{period}_featureStack_v1_A.tif"
    if not review.exists():
        raise FileNotFoundError(f"未找到判读工作表：{review}")
    if not stack.exists():
        raise FileNotFoundError(f"未找到特征堆栈：{stack}")

    df = pd.read_csv(review, encoding="utf-8-sig")
    label_col = resolve_label_col(df)
    if label_col != LABEL_COL:
        log.info(f"[{period}] 表头 '{label_col}' 非标准，将修正为 '{LABEL_COL}'")
        df = df.rename(columns={label_col: LABEL_COL})
    # note 统一为字符串列，避免全空时被读成 float64 导致赋值告警
    if NOTE_COL not in df.columns:
        df[NOTE_COL] = ""
    df[NOTE_COL] = df[NOTE_COL].fillna("").astype(str)

    lab = pd.to_numeric(df[LABEL_COL], errors="coerce")
    anchors = lab.eq(WATER_CODE).to_numpy()
    unlabeled = lab.isna().to_numpy()

    with rasterio.open(stack) as ds:
        mndwi_idx = mndwi_band_index(ds)
        band = ds.read(mndwi_idx + 1).astype("float64")
    mndwi = band[df["pixel_row"].to_numpy(), df["pixel_col"].to_numpy()]

    log.info(f"[{period}] MNDWI 波段 = 第 {mndwi_idx + 1} 个（desc={ds_descriptions(stack)}）")
    log.info(f"[{period}] 已有水系锚点 {int(anchors.sum())} 个；未标注 {int(unlabeled.sum())} 个")
    if anchors.sum() == 0:
        raise ValueError(f"[{period}] 无水系锚点（final_label=4），无法据此补标")

    a_mndwi = mndwi[anchors]
    log.info(
        f"[{period}] 锚点 MNDWI 分位：min={a_mndwi.min():+.3f} "
        f"p10={np.percentile(a_mndwi, 10):+.3f} 中位={np.median(a_mndwi):+.3f} "
        f"max={a_mndwi.max():+.3f}；>阈值占比={float((a_mndwi > threshold).mean()):.2f}"
    )
    low_anchor = int((a_mndwi <= threshold).sum())
    if low_anchor:
        log.warning(
            f"[{period}] 有 {low_anchor} 个手工锚点 MNDWI<={threshold}（疑似植被覆盖水体/沟渠），"
            f"这类低指数水系无法靠阈值自动识别，本次不提标"
        )

    pick = unlabeled & (mndwi > threshold)
    n_pick = int(pick.sum())
    if "prelabel" in df.columns:
        log.info(f"[{period}] 选中点的 prelabel 构成：{df.loc[pick, 'prelabel'].value_counts().to_dict()}")
    if "water_prior" in df.columns:
        log.info(f"[{period}] 其中 water_prior=1：{int((df.loc[pick, 'water_prior'] == 1).sum())}")

    df.loc[pick, LABEL_COL] = WATER_CODE
    tag = f"AI_auto_water:MNDWI>{threshold:g}"
    notes = df.loc[pick, NOTE_COL].fillna("").astype(str).str.strip()
    df.loc[pick, NOTE_COL] = np.where(notes.eq(""), tag, notes + " | " + tag)

    water_total = int(pd.to_numeric(df[LABEL_COL], errors="coerce").eq(WATER_CODE).sum())
    log.info(f"[{period}] 本次自动补标 {n_pick} 个；补标后水系合计 {water_total} 个")

    # 剩余「prelabel=4 但未标」的点：可能是窄水体或 WorldCover 误标，留空待人工
    if "prelabel" in df.columns:
        residual = df[df["prelabel"].eq(WATER_CODE) & pd.to_numeric(df[LABEL_COL], errors="coerce").isna()]
        if len(residual):
            log.info(
                f"[{period}] 另余 {len(residual)} 个 prelabel=4 但 MNDWI<={threshold} 的点保持空值，"
                f"待人工确认（cand_id 前 5：{residual['cand_id'].head(5).tolist()}）"
            )

    summary = {
        "period": period, "anchors": int(anchors.sum()), "auto": n_pick,
        "water_total": water_total, "low_anchor": low_anchor,
    }

    if not apply:
        log.info(f"[{period}] --dry-run：未写文件。确认无误后加 --apply 写回。")
        return summary

    BACKUP_DIR.mkdir(parents=True, exist_ok=True)
    ts = datetime.now().strftime("%Y%m%d_%H%M%S")
    backup = BACKUP_DIR / f"review_{period}_v1_B_{ts}.csv"
    shutil.copy2(review, backup)
    df.to_csv(review, index=False, encoding="utf-8-sig")
    log.info(f"[{period}] 已备份原文件 → {backup}")
    log.info(f"[{period}] 已写回 {review}")
    return summary


def ds_descriptions(path: Path) -> str:
    with rasterio.open(path) as ds:
        return ",".join((d or "?") for d in ds.descriptions)


def main() -> None:
    ap = argparse.ArgumentParser(description="N2 水系自动补标（MNDWI 判据）")
    ap.add_argument("--period", choices=["1992", "2021"], required=True)
    ap.add_argument("--threshold", type=float, default=0.0,
                    help="MNDWI 阈值，默认 0.0；放宽会混入植被/耕地，慎调")
    g = ap.add_mutually_exclusive_group(required=True)
    g.add_argument("--dry-run", action="store_true", help="只统计不写文件")
    g.add_argument("--apply", action="store_true", help="写回（自动备份）")
    ap.add_argument("--out-dir", default=None,
                    help="判读工作表所在样本根目录，默认 data/sample；演示时指向副本目录")
    args = ap.parse_args()

    logging.basicConfig(level=logging.INFO, format="%(message)s")
    run(args.period, args.threshold, apply=args.apply, sample_dir=args.out_dir)


if __name__ == "__main__":
    main()
