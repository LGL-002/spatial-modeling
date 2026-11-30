"""N2 城镇自动补标（典型箱法）。

场景：成员B 已人工标注若干城镇点（final_label=1），其余未标。
本脚本以「已标注且 prelabel=1」的城镇点为可信参照，取其 14 维特征的
p10—p90 构成"城镇典型箱"，把「未标注 且 prelabel=1 且落在典型箱内」的点补标为 1。

为什么不用单一指数：1992 期特征堆栈 NDBI 整体偏负（城镇/植被中位仅差 0.04），
单指数不可靠；改用多特征联合箱可显著降低与植被/耕地的混淆。

用法：
    python scripts/n2_auto_urban.py --period 1992 --dry-run
    python scripts/n2_auto_urban.py --period 1992 --apply   # 自动备份后写回

约束：
  - 不覆盖任何已标注点；不改动手工标注（含存疑点）。
  - 只补 prelabel=1 的点，避免把 WorldCover 的植被/耕地误引入城镇。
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
URBAN_CODE = 1
# 参与"典型箱"的判别特征（与城镇/植被区分相关且稳定）；descriptions 中均为同名大写
BOX_FEATURES = ["green", "swir1", "ndvi", "ndbi"]
FEATURES = BOX_FEATURES

log = logging.getLogger("n2_auto_urban")


def run(period: str, apply: bool, min_hits: int = 4,
        sample_dir: Path | None = None) -> dict:
    review = (Path(sample_dir) if sample_dir else REVIEW_DIR) / f"review_{period}_v1_B.csv"
    stack = FEATURE_DIR / f"{period}_featureStack_v1_A.tif"
    if not review.exists():
        raise FileNotFoundError(f"未找到判读工作表：{review}")
    if not stack.exists():
        raise FileNotFoundError(f"未找到特征堆栈：{stack}")

    df = pd.read_csv(review, encoding="utf-8-sig")
    if LABEL_COL not in df.columns:
        raise ValueError(f"缺少 {LABEL_COL} 列，实际列：{list(df.columns)}")
    df[NOTE_COL] = df[NOTE_COL].fillna("").astype(str) if NOTE_COL in df.columns else ""

    lab = pd.to_numeric(df[LABEL_COL], errors="coerce")
    with rasterio.open(stack) as ds:
        arr = ds.read().astype("float64")
        desc = [d.upper() for d in ds.descriptions]
    idx = {n: desc.index(n.upper()) for n in FEATURES}
    rr = df["pixel_row"].to_numpy(); cc = df["pixel_col"].to_numpy()
    F = {n: arr[idx[n]][rr, cc] for n in FEATURES}

    # 可信参照：已标注为城镇 且 prelabel=1
    ref = lab.eq(URBAN_CODE).to_numpy() & df["prelabel"].eq(URBAN_CODE).to_numpy()
    if ref.sum() < 10:
        raise ValueError(f"[{period}] 可信城镇参照不足（需 ≥10，实有 {int(ref.sum())}），无法建箱")

    lo = {n: float(np.percentile(F[n][ref], 10)) for n in BOX_FEATURES}
    hi = {n: float(np.percentile(F[n][ref], 90)) for n in BOX_FEATURES}
    log.info(f"[{period}] 可信城镇参照 {int(ref.sum())} 个；典型箱(p10—p90)：")
    for n in BOX_FEATURES:
        log.info(f"    {n:6s} [{lo[n]:+.3f}, {hi[n]:+.3f}]")

    # 判定：NDVI/NDBI 取上界内，green/swir1 取下界上
    hits = np.zeros(len(df), dtype=int)
    in_box = {
        "green": F["green"] >= lo["green"],
        "swir1":  F["swir1"] >= lo["swir1"],
        "ndvi":   F["ndvi"]  <= hi["ndvi"],
        "ndbi":   F["ndbi"]  >= lo["ndbi"],
    }
    for m in in_box.values():
        hits += m.astype(int)

    pool = lab.isna().to_numpy() & df["prelabel"].eq(URBAN_CODE).to_numpy()
    pick = pool & (hits >= min_hits)
    log.info(f"[{period}] 补标池（未标注且 prelabel=1）{int(pool.sum())} 个；"
             f"满足 ≥{min_hits}/4 典型条件 {int(pick.sum())} 个")

    # 已标注城镇中 NDVI 超参照 p90 的点：提示复核（不改动）
    suspicious = lab.eq(URBAN_CODE).to_numpy() & (F["ndvi"] > hi["ndvi"])
    if suspicious.any():
        rows = df.loc[suspicious, ["cand_id", "prelabel", "x_32648", "y_32648"]].copy()
        rows["ndvi"] = np.round(F["ndvi"][suspicious], 3)
        log.warning(f"[{period}] {int(suspicious.sum())} 个已标城镇点 NDVI 高于参照 p90={hi['ndvi']:.3f}，"
                    f"特征偏植被（疑似窄马路/绿地混合像元），建议目视复核：")
        for _, r_ in rows.iterrows():
            log.warning(f"    {r_['cand_id']} NDVI={r_['ndvi']} xy=({int(r_['x_32648'])},{int(r_['y_32648'])})")

    df.loc[pick, LABEL_COL] = URBAN_CODE
    tag = f"AI_auto_urban:typbox>={min_hits}/4"
    notes = df.loc[pick, NOTE_COL].fillna("").astype(str).str.strip()
    df.loc[pick, NOTE_COL] = np.where(notes.eq(""), tag, notes + " | " + tag)

    urban_total = int(pd.to_numeric(df[LABEL_COL], errors="coerce").eq(URBAN_CODE).sum())
    log.info(f"[{period}] 本次自动补标 {int(pick.sum())} 个；补标后城镇合计 {urban_total} 个")

    summary = {"period": period, "ref": int(ref.sum()), "auto": int(pick.sum()),
               "urban_total": urban_total, "suspicious": int(suspicious.sum())}

    if not apply:
        log.info(f"[{period}] --dry-run：未写文件。")
        return summary

    BACKUP_DIR.mkdir(parents=True, exist_ok=True)
    ts = datetime.now().strftime("%Y%m%d_%H%M%S")
    backup = BACKUP_DIR / f"review_{period}_v1_B_{ts}.csv"
    shutil.copy2(review, backup)
    df.to_csv(review, index=False, encoding="utf-8-sig")
    log.info(f"[{period}] 已备份 → {backup}")
    log.info(f"[{period}] 已写回 {review}")
    return summary


def main() -> None:
    ap = argparse.ArgumentParser(description="N2 城镇自动补标（典型箱法）")
    ap.add_argument("--period", choices=["1992", "2021"], required=True)
    ap.add_argument("--min-hits", type=int, default=4, choices=[3, 4],
                    help="满足典型箱条件的项数门槛，默认 4（最严）")
    g = ap.add_mutually_exclusive_group(required=True)
    g.add_argument("--dry-run", action="store_true")
    g.add_argument("--apply", action="store_true")
    ap.add_argument("--out-dir", default=None,
                    help="判读工作表所在样本根目录，默认 data/sample；演示时指向副本目录")
    args = ap.parse_args()
    logging.basicConfig(level=logging.INFO, format="%(message)s")
    run(args.period, apply=args.apply, min_hits=args.min_hits, sample_dir=args.out_dir)


if __name__ == "__main__":
    main()
