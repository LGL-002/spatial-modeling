"""N2 样本裁剪（下采样）：把超量类别精选到目标数。

场景：2021 期人工目视判读完成（final_label 全填，各类超量），需裁剪到每类 TARGET。
与 n2_rebalance.py（补标）不同，本脚本只做「下采样」：

  对每类，若已标数 > TARGET，则在该类已标点中，按「距该类特征中位数的
  标准化距离」升序保留最中心的 TARGET 个，其余 final_label 清空（回退未标注），
  并在 note 留痕以便追溯。

特征波段从 tif descriptions 动态定位（10 个光谱/指数特征，排除 GLCM 纹理），
规避 BAND_ORDER 中 NDBI/MNDWI 顺序争议。

用法：
    python scripts/n2_trim.py --period 2021 --dry-run
    python scripts/n2_trim.py --period 2021 --apply   # 自动备份后写回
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
TARGET = 160
CLASS_NAMES = {1: "urban", 2: "vegetation", 3: "cropland", 4: "water"}
DISCRIM = ["blue", "green", "red", "nir", "swir1", "swir2",
           "ndvi", "ndwi", "ndbi", "mndwi"]

log = logging.getLogger("n2_trim")


def resolve_label_col(df: pd.DataFrame) -> str:
    if LABEL_COL in df.columns:
        return LABEL_COL
    if NOTE_COL not in df.columns:
        raise ValueError(f"缺少 {LABEL_COL} 列，实际列：{list(df.columns)}")
    idx = list(df.columns).index(NOTE_COL)
    if idx == 0:
        raise ValueError(f"无法定位标注列：{list(df.columns)}")
    return list(df.columns)[idx - 1]


def run(period: str, target: int, apply: bool,
        sample_dir: Path | None = None) -> dict:
    review = (Path(sample_dir) if sample_dir else REVIEW_DIR) / f"review_{period}_v1_B.csv"
    stack = FEATURE_DIR / f"{period}_featureStack_v1_A.tif"
    if not review.exists():
        raise FileNotFoundError(f"未找到判读工作表：{review}")
    if not stack.exists():
        raise FileNotFoundError(f"未找到特征堆栈：{stack}")

    df = pd.read_csv(review, encoding="utf-8-sig")
    lc = resolve_label_col(df)
    if lc != LABEL_COL:
        log.info(f"[{period}] 表头 '{lc}' 非标准，修正为 '{LABEL_COL}'")
        df = df.rename(columns={lc: LABEL_COL})
    if NOTE_COL not in df.columns:
        df[NOTE_COL] = ""
    df[NOTE_COL] = df[NOTE_COL].fillna("").astype(str)

    with rasterio.open(stack) as ds:
        arr = ds.read().astype("float64")
        desc = [d.upper() for d in ds.descriptions]
    idx = {n: desc.index(n.upper()) for n in DISCRIM}
    rr = df["pixel_row"].to_numpy(); cc = df["pixel_col"].to_numpy()
    Fmat = np.column_stack([arr[idx[n]][rr, cc] for n in DISCRIM])

    lab = pd.to_numeric(df[LABEL_COL], errors="coerce")
    summary = {"period": period, "target": target, "classes": {}}
    total_trimmed = 0

    for code, cname in CLASS_NAMES.items():
        codef = float(code)
        cur = lab.eq(codef).to_numpy()
        m = int(cur.sum())
        if m <= target:
            summary["classes"][cname] = {"before": m, "kept": m, "trimmed": 0}
            log.info(f"[{period}] 类{cname}: {m} ≤ {target}，无需裁剪")
            continue

        # 该类已标点的标准化距离（到中位数）
        mu = np.median(Fmat[cur], axis=0)
        sd = Fmat[cur].std(axis=0) + 1e-6
        z = (Fmat[cur] - mu) / sd
        dist = np.sqrt(np.mean(z ** 2, axis=1))
        order = np.argsort(dist)  # 距离升序

        cur_idx = np.where(cur)[0]
        keep_idx = cur_idx[order[:target]]
        drop_idx = cur_idx[order[target:]]

        # 保留：final_label 不变，note 标记 keep
        kept = df.loc[keep_idx, NOTE_COL].str.strip()
        df.loc[keep_idx, NOTE_COL] = np.where(
            kept.eq(""), f"AI_keep:{cname}", kept + f" | AI_keep:{cname}"
        )

        # 裁剪：final_label 清空，note 标记 trimmed_from
        df.loc[drop_idx, LABEL_COL] = np.nan
        df.loc[drop_idx, NOTE_COL] = f"AI_trimmed_from:{cname}"

        total_trimmed += len(drop_idx)
        summary["classes"][cname] = {"before": m, "kept": target,
                                     "trimmed": len(drop_idx)}
        log.info(f"[{period}] 类{cname}: {m} → {target}（裁 {len(drop_idx)}，"
                 f"保留点距离中位 {np.median(dist[order[:target]]):.3f}）")

    summary["total_trimmed"] = total_trimmed
    final_dist = pd.to_numeric(df[LABEL_COL], errors="coerce").value_counts().sort_index().to_dict()
    summary["final"] = final_dist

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
    ap = argparse.ArgumentParser(description="N2 样本裁剪到目标数")
    ap.add_argument("--period", choices=["1992", "2021"], required=True)
    ap.add_argument("--target", type=int, default=TARGET, help="每类目标数，默认 160")
    g = ap.add_mutually_exclusive_group(required=True)
    g.add_argument("--dry-run", action="store_true")
    g.add_argument("--apply", action="store_true")
    ap.add_argument("--out-dir", default=None,
                    help="判读工作表所在样本根目录，默认 data/sample；演示时指向副本目录")
    args = ap.parse_args()
    logging.basicConfig(level=logging.INFO, format="%(message)s")
    run(args.period, args.target, apply=args.apply, sample_dir=args.out_dir)


if __name__ == "__main__":
    main()
