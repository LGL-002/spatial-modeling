"""N2-S4 · 可分离性检验驱动（成员B 唐磊）

读取判读完成的 review_{period}_v1_B.csv（final_label 列），从两期特征堆栈提取
14 维特征，计算各类间 JM 距离矩阵，输出 CSV 报告到 result/accuracy/。

口径（指导 §4-S4、D8）：
  - 指标固定 JM 距离；项目未定义通过阈值，只报告不判定。
  - 两期各自计算，不跨期混算。
  - 特征与样本：用全部已判读标签的点（不限 120 配额），样本越多协方差越稳。

用法：
  python scripts/n2_jm_test.py --period 2021
  python scripts/n2_jm_test.py --period both
  python scripts/n2_jm_test.py --period 2021 --check   # 只校验样本量，不写报告
"""
from __future__ import annotations

import argparse
import logging
import sys
from pathlib import Path

import numpy as np
import pandas as pd

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))

from src.dl.constants import CLASS_MAP, BAND_ORDER  # noqa: E402
from src.sample.jm import (  # noqa: E402
    JM_MAX,
    VALID_CLASS_CODES,
    extract_features_at_points,
    jm_matrix,
)

logging.basicConfig(level=logging.INFO, format="%(message)s")
log = logging.getLogger("n2_jm")

REVIEW_DIR = ROOT / "data" / "sample"
FEATURE_DIR = ROOT / "data" / "feature"
OUT_DIR = ROOT / "result" / "accuracy"

VALID_LABEL_CODES = {1, 2, 3, 4}


def _rel(p: Path) -> str:
    try:
        return str(p.relative_to(ROOT))
    except ValueError:
        return str(p)


def load_labeled(period: str) -> pd.DataFrame:
    f = REVIEW_DIR / f"review_{period}_v1_B.csv"
    if not f.exists():
        raise FileNotFoundError(f"未找到判读工作表：{f}")
    df = pd.read_csv(f, encoding="utf-8-sig")
    if "final_label" not in df.columns:
        raise ValueError(f"{f.name} 缺少 final_label 列")
    # to_numeric 解析：空值/非法 → NaN，避免部分空行使 "1" 变 "1.0" 被误过滤
    df = df.copy()
    df["class_code"] = pd.to_numeric(df["final_label"], errors="coerce")
    df = df[df["class_code"].isin(VALID_LABEL_CODES)]
    df["class_code"] = df["class_code"].astype(int)
    return df


def run(period: str, check_only: bool, out_dir: Path | None = None) -> None:
    df = load_labeled(period)
    log.info(f"[{period}] 已判读有效标签 {len(df)} 个")
    counts = df["class_code"].value_counts().to_dict()
    for c in VALID_CLASS_CODES:
        n = counts.get(c, 0)
        flag = "✅" if n >= 2 else "⚠️ 不足"
        log.info(f"  类别 {c} {CLASS_MAP[c]:<12} {n:>5} 个  {flag}")

    short = [c for c in VALID_CLASS_CODES if counts.get(c, 0) < 2]
    if short:
        raise SystemExit(
            f"[{period}] 类别 {short} 样本不足 2，无法计算 JM（需补判读）"
        )

    if check_only:
        log.info(f"[{period}] --check：样本量满足，跳过报告写入")
        return

    tif = FEATURE_DIR / f"{period}_featureStack_v1_A.tif"
    if not tif.exists():
        raise FileNotFoundError(f"未找到特征堆栈：{tif}")

    xy = list(zip(df["x_32648"].to_numpy(), df["y_32648"].to_numpy()))
    feats = extract_features_at_points(tif, xy)
    # 剔除任一含 -9999/NaN 的点（防御性：候选点本应在有效掩膜内）
    bad = (feats == -9999).any(axis=1) | np.isnan(feats).any(axis=1)
    if bad.any():
        log.warning(f"[{period}] 剔除 {int(bad.sum())} 个落在无效像元的点（应已被 S1 排除）")
    feats = feats[~bad]
    labels = df["class_code"].to_numpy()[~bad]

    pairs, counts = jm_matrix(feats, labels)

    # 类对明细 CSV
    rows = []
    for (i, j), v in sorted(pairs.items()):
        rows.append({
            "period": period,
            "class_i": i, "name_i": CLASS_MAP[i],
            "class_j": j, "name_j": CLASS_MAP[j],
            "n_i": counts[i], "n_j": counts[j],
            "jm": round(v, 6),
            "jm_over_sqrt2": round(v / JM_MAX, 6),
        })
    pairs_df = pd.DataFrame(rows)

    # 矩阵 CSV（行/列为类别码，对称，对角线 0）
    mat = pd.DataFrame(0.0, index=VALID_CLASS_CODES, columns=VALID_CLASS_CODES)
    for (i, j), v in pairs.items():
        mat.loc[i, j] = round(v, 6)
        mat.loc[j, i] = round(v, 6)
    mat.index.name = "class_code"

    outd = out_dir or OUT_DIR
    outd.mkdir(parents=True, exist_ok=True)
    pairs_path = outd / f"jm_pairs_{period}_v1_B.csv"
    matrix_path = outd / f"jm_matrix_{period}_v1_B.csv"
    pairs_df.to_csv(pairs_path, index=False, encoding="utf-8")
    mat.to_csv(matrix_path, encoding="utf-8")

    log.info(f"[{period}] JM 类对明细 → {_rel(pairs_path)}")
    log.info(f"[{period}] JM 矩阵     → {_rel(matrix_path)}")
    log.info(f"[{period}] JM 值域 [0, √2≈{JM_MAX:.4f}]；本项目不设阈值，阈值待项目确认")
    log.info(f"[{period}] 特征维数 {feats.shape[1]}，波段序：{list(BAND_ORDER)}")


def main() -> None:
    ap = argparse.ArgumentParser(description="N2-S4 JM 可分离性检验")
    ap.add_argument("--period", choices=["1992", "2021", "both"], required=True)
    ap.add_argument("--check", action="store_true",
                    help="只校验每类样本量 ≥2，不写报告")
    ap.add_argument("--out-dir", type=Path, default=None,
                    help="JM 报告输出目录（默认 result/accuracy/；演示可指到 log/）")
    args = ap.parse_args()
    periods = ["1992", "2021"] if args.period == "both" else [args.period]
    for p in periods:
        run(p, check_only=args.check, out_dir=args.out_dir)


if __name__ == "__main__":
    main()
