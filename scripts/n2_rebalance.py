"""N2 样本配平：撤销自动补标 + 按标准化距离补标到目标数。

场景：手工判读 + 此前自动补标后，各类数量不均衡（城镇 364 / 水系 288 超标，
植被 75 / 农田 98 不足）。本脚本把四类统一配平到目标数 TARGET：

  1. 保留所有手工标注（note 不含 AI_auto 标记的点）不动。
  2. 撤销此前的自动补标（note 含 AI_auto_ 的点 → final_label 清空、note 清空）。
  3. 对每类，以「手工锚点」在 10 个光谱/指数特征（band 1—10，排除 GLCM 纹理）上的
     均值/标准差建立标准化距离模型；把「未标注 且 prelabel==该类」的候选点按
     距离升序（越近越像该类）取前 n 个补标，n = TARGET - 手工数。

特征波段从 tif descriptions 动态定位，规避 BAND_ORDER 中 NDBI/MNDWI 顺序争议。

用法：
    python scripts/n2_rebalance.py --period 1992 --dry-run
    python scripts/n2_rebalance.py --period 1992 --apply   # 自动备份后写回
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
TARGET = 160  # 每类目标数（120 配额 × 1.33 冗余）
CLASS_NAMES = {1: "urban", 2: "vegetation", 3: "cropland", 4: "water"}
# 参与距离计算的特征：6 反射率 + 4 光谱指数（排除 GLCM 纹理，噪声大）
DISCRIM = ["blue", "green", "red", "nir", "swir1", "swir2",
           "ndvi", "ndwi", "ndbi", "mndwi"]
AUTO_PREFIX = "AI_auto_"

log = logging.getLogger("n2_rebalance")


def resolve_label_col(df: pd.DataFrame) -> str:
    """定位标注列；表头被 Excel 误改时按「note 前紧邻列」修正。"""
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
    F = {n: arr[idx[n]][rr, cc] for n in DISCRIM}
    Fmat = np.column_stack([F[n] for n in DISCRIM])

    lab = pd.to_numeric(df[LABEL_COL], errors="coerce")
    is_auto = df[NOTE_COL].str.contains(AUTO_PREFIX, regex=False)
    auto_before = int(is_auto.sum())

    # 撤销所有自动补标
    df.loc[is_auto, LABEL_COL] = np.nan
    df.loc[is_auto, NOTE_COL] = ""
    log.info(f"[{period}] 撤销自动补标 {auto_before} 个")

    summary = {"period": period, "target": target, "revoked": auto_before,
               "classes": {}}
    for code, cname in CLASS_NAMES.items():
        codef = float(code)
        manual = lab.eq(codef).to_numpy() & ~is_auto.to_numpy()
        n_manual = int(manual.sum())
        need = max(0, target - n_manual)

        # 手工锚点建距离模型
        if n_manual >= 2:
            mu = Fmat[manual].mean(axis=0)
            sd = Fmat[manual].std(axis=0) + 1e-6
        else:
            mu = Fmat.mean(axis=0)
            sd = Fmat.std(axis=0) + 1e-6
            log.warning(f"[{period}] 类{cname} 手工锚点仅 {n_manual} 个，用全表统计兜底")

        # 候选池：未标注 且 prelabel == 该类
        unlab = pd.to_numeric(df[LABEL_COL], errors="coerce").isna().to_numpy()
        pool = unlab & df["prelabel"].eq(code).to_numpy()
        n_pool = int(pool.sum())

        if need > 0 and n_pool > 0:
            z = (Fmat[pool] - mu) / sd
            dist = np.sqrt(np.mean(z ** 2, axis=1))
            order = np.argsort(dist)
            take_n = min(need, n_pool)
            take_idx = np.where(pool)[0][order[:take_n]]
            df.loc[take_idx, LABEL_COL] = code
            tag = f"{AUTO_PREFIX}{cname}:rebalance"
            df.loc[take_idx, NOTE_COL] = tag
            d_taken = dist[order[:take_n]]
            log.info(f"[{period}] 类{cname}: 手工 {n_manual} → 目标 {target}，"
                     f"补标 {take_n}（池 {n_pool}，距离中位 {np.median(d_taken):.3f}）")
        elif need > 0:
            log.warning(f"[{period}] 类{cname}: 需补 {need} 但候选池为 0，无法补足")
        else:
            log.info(f"[{period}] 类{cname}: 手工 {n_manual} ≥ 目标 {target}，无需补标")

        final_n = int(pd.to_numeric(df[LABEL_COL], errors="coerce").eq(codef).sum())
        summary["classes"][cname] = {"manual": n_manual, "pool": n_pool,
                                     "final": final_n}

    total = int(pd.to_numeric(df[LABEL_COL], errors="coerce").isin([1, 2, 3, 4]).sum())
    summary["total"] = total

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
    ap = argparse.ArgumentParser(description="N2 样本配平到目标数")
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
