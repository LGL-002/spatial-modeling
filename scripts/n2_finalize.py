"""N2-S5 · 定稿样本集导出驱动（成员B 唐磊）

读取判读完成的 review_{period}_v1_B.csv（final_label 列），
每类配额 120 → 7:3 分层划分（seed=42）→ 组装定稿字段 →
导出 samples_{period}_v1_B.shp + 同内容 .csv 副本。

用法：
  python scripts/n2_finalize.py --period both --check    # 仅校验每类是否 ≥120
  python scripts/n2_finalize.py --period 2021            # 导出到 data/sample/
  python scripts/n2_finalize.py --period 1992 --out-dir log/n2_demo   # 改输出目录

口径（指导 §4-S5、D2/D5/D9）：
  - 命名按约定 §7：samples_{period}_v1_B.{shp,csv}（要素在前）
  - class_name 英文（D3，待 A 确认）；附加 point_id/pixel_row/pixel_col/x/y（D4）
  - 每期独立划分；F-6 复核：所有定稿点 14 波段均非 -9999，结果打印留痕
"""
from __future__ import annotations

import argparse
import logging
import sys
from pathlib import Path

import numpy as np
import pandas as pd
import geopandas as gpd

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))

from src.dl.constants import CLASS_MAP, EPSG_CODE, RANDOM_STATE  # noqa: E402
from src.sample.sampling import (  # noqa: E402
    QUOTA_PER_CLASS,
    VALID_CLASS_CODES,
    export_samples,
    finalize_sample_fields,
    split_train_valid,
    stratified_quota_select,
)

logging.basicConfig(level=logging.INFO, format="%(message)s")
log = logging.getLogger("n2_finalize")

REVIEW_DIR = ROOT / "data" / "sample"
FEATURE_DIR = ROOT / "data" / "feature"
DEFAULT_OUT = ROOT / "data" / "sample"

VALID_LABEL_CODES = {1, 2, 3, 4}


def _rel(p: Path) -> str:
    """日志里尽量显示相对项目根的路径；在项目外则回退绝对路径。"""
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
    # 用 to_numeric 解析：空值/非法 → NaN；避免部分空行使整列变 float 后
    # astype(str) 得到 "1.0" 而被误过滤（1992 期部分填写时的典型坑）
    df = df.copy()
    df["class_code"] = pd.to_numeric(df["final_label"], errors="coerce")
    df = df[df["class_code"].isin(VALID_LABEL_CODES)]
    df["class_code"] = df["class_code"].astype(int)
    return df


def build_gdf(df: pd.DataFrame) -> gpd.GeoDataFrame:
    return gpd.GeoDataFrame(
        df,
        geometry=gpd.points_from_xy(df["x_32648"], df["y_32648"]),
        crs=f"EPSG:{EPSG_CODE}",
    )


def recheck_valid_pixels(tif_path: Path, gdf: gpd.GeoDataFrame) -> tuple[int, int]:
    """F-6 留痕：复核所有定稿点的 14 波段均非 -9999/NaN。"""
    import rasterio

    xy = list(zip(gdf["x_32648"], gdf["y_32648"]))
    with rasterio.open(tif_path) as src:
        vals = np.asarray(list(src.sample(xy)), dtype=float)
    bad = (vals == -9999).any(axis=1) | np.isnan(vals).any(axis=1)
    return int(bad.sum()), len(gdf)


def run(period: str, check_only: bool, out_dir: Path, quota: int) -> None:
    df = load_labeled(period)
    log.info(f"[{period}] 已判读有效标签 {len(df)} 个")
    counts = df["class_code"].value_counts().to_dict()
    for c in VALID_CLASS_CODES:
        n = counts.get(c, 0)
        flag = "✅" if n >= quota else f"⚠️ 不足（需 {quota}）"
        log.info(f"  类别 {c} {CLASS_MAP[c]:<12} {n:>5} 个  {flag}")

    short = [c for c in VALID_CLASS_CODES if counts.get(c, 0) < quota]
    if short:
        raise SystemExit(
            f"[{period}] 类别 {short} 不足 {quota} 个：请继续判读或定向补采样"
        )
    if check_only:
        log.info(f"[{period}] --check：每类 ≥ {quota}，满足导出条件")
        return

    gdf = build_gdf(df)
    sel = stratified_quota_select(gdf, "class_code", quota=quota, seed=RANDOM_STATE)
    sel = split_train_valid(sel, seed=RANDOM_STATE)
    fin = finalize_sample_fields(sel, period)

    shp, csv = export_samples(fin, period, out_dir=out_dir)
    log.info(f"[{period}] 导出主件 → {_rel(shp)}")
    log.info(f"[{period}] 导出副本 → {_rel(csv)}")

    # 划分统计留痕
    pivot = fin.pivot_table(index="class_code", columns="split",
                            values="point_id", aggfunc="count", fill_value=0)
    log.info(f"[{period}] 配额 {quota}/类，7:3 划分：\n{pivot}")

    # F-6 复核
    tif = FEATURE_DIR / f"{period}_featureStack_v1_A.tif"
    if tif.exists():
        bad, total = recheck_valid_pixels(tif, fin)
        log.info(f"[{period}] F-6 复核：{total} 点中 {bad} 个含无效像元（应为 0）")
    else:
        log.warning(f"[{period}] 特征堆栈不存在，跳过 F-6 复核：{tif}")


def main() -> None:
    ap = argparse.ArgumentParser(description="N2-S5 定稿样本集导出")
    ap.add_argument("--period", choices=["1992", "2021", "both"], required=True)
    ap.add_argument("--check", action="store_true",
                    help="只校验每类是否 ≥ 配额，不导出")
    ap.add_argument("--out-dir", default=str(DEFAULT_OUT),
                    help="输出目录，默认 data/sample/")
    ap.add_argument("--quota", type=int, default=QUOTA_PER_CLASS,
                    help=f"每类配额，默认 {QUOTA_PER_CLASS}")
    args = ap.parse_args()
    periods = ["1992", "2021"] if args.period == "both" else [args.period]
    for p in periods:
        run(p, check_only=args.check, out_dir=Path(args.out_dir), quota=args.quota)


if __name__ == "__main__":
    main()
