# scripts/run_n4_v2.py
# ============================================================
# N4 v2 编排：
#   1. 生成 inner_split（官方 train 分层 8:2），断言与官方 valid 无交集
#   2. 4 组重训（CNN/ViT × 1992/2021）：inner_val 早停，官方 valid 只评一次
#   3. 重出 4 幅分类栅格，叠加边界 + 特征 NoData 掩膜
#   4. 汇总 modelCompare_N4_v2_B.csv
#   5. 断言：metrics 可由 predictions.csv 完全复算
#   6. 记录 v1/v2 有效像元差异（验证 2021 NoData 修复）
# ============================================================
from __future__ import annotations

import csv
import logging
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
if str(ROOT) not in sys.path:
    sys.path.insert(0, str(ROOT))

import numpy as np
import pandas as pd
import rasterio

from src.dl.constants import CLASS_MAP, RANDOM_STATE
from src.dl.infer import predict_raster
from src.dl.inner_split import (
    assert_no_overlap_with_official, make_inner_split, save_inner_split,
)
from src.dl.metrics import compute_all_metrics
from src.dl.runner import N4_ACCURACY_DIR, N4_CLASSIFY_DIR, N4_V2_LOG_DIR, run_n4_v2

INNER_SPLIT_DIR = ROOT / "result" / "n4_v2"
INNER_SPLIT_DIR.mkdir(parents=True, exist_ok=True)

PERIODS = ["1992", "2021"]
MODELS = ["cnn", "vit"]
SEED = RANDOM_STATE


def _add_log_file(path: Path) -> logging.FileHandler:
    path.parent.mkdir(parents=True, exist_ok=True)
    fh = logging.FileHandler(path, mode="w", encoding="utf-8")
    fh.setFormatter(logging.Formatter("%(asctime)s %(levelname)s %(message)s"))
    logging.getLogger().addHandler(fh)
    return fh


def verify_predictions_reproducible(work_dir: Path, metrics: dict) -> bool:
    """从 predictions.csv 复算 OA/Kappa/macroF1，须与 metrics 完全一致。"""
    df = pd.read_csv(work_dir / "predictions.csv")
    m = compute_all_metrics(
        df["y_true"].to_numpy(), df["y_pred"].to_numpy(), len(CLASS_MAP))
    for key in ("oa", "kappa", "macro_f1"):
        assert abs(m[key] - metrics[key]) < 1e-9, \
            f"{work_dir.name}: {key} 复算不一致 {m[key]} vs {metrics[key]}"
    return True


def write_model_compare(rows: list[dict]) -> Path:
    out = N4_ACCURACY_DIR / "modelCompare_N4_v2_B.csv"
    n_classes = len(CLASS_MAP)
    header = ["model", "period", "n_valid", "OA", "Kappa", "F1_macro"]
    for c in range(n_classes):
        header += [f"PA_{c + 1}", f"UA_{c + 1}", f"F1_{c + 1}"]
    header += ["best_epoch", "n_params", "train_time_sec"]
    with open(out, "w", newline="", encoding="utf-8-sig") as f:
        w = csv.writer(f)
        w.writerow(header)
        for r in rows:
            row = [r["model"], r["period"], r["n_valid"],
                   f"{r['oa']:.6f}", f"{r['kappa']:.6f}", f"{r['macro_f1']:.6f}"]
            for c in range(n_classes):
                row += [f"{r['per_class_recall'][c]:.6f}",
                        f"{r['per_class_precision'][c]:.6f}",
                        f"{r['per_class_f1'][c]:.6f}"]
            row += [r["best_epoch"], r["n_params"], round(r["train_time_sec"], 2)]
            w.writerow(row)
    logging.info("modelCompare 写出：%s", out)
    return out


def compare_effective_pixels() -> None:
    """核对 2021 v2 有效像元比 v1 少约 10,794；1992 应一致。"""
    logging.info("=== v1/v2 有效像元对比 ===")
    for period in PERIODS:
        for model in MODELS:
            v1 = N4_CLASSIFY_DIR / f"classify_{period}_{model}_v1_B.tif"
            v2 = N4_CLASSIFY_DIR / f"classify_{period}_{model}_v2_B.tif"
            if not v1.exists() or not v2.exists():
                logging.info("  %s/%s: 缺 v1 或 v2，跳过", period, model)
                continue
            with rasterio.open(v1) as a, rasterio.open(v2) as b:
                n1 = int((a.read(1) > 0).sum())
                n2 = int((b.read(1) > 0).sum())
            logging.info("  %s/%s: v1=%d v2=%d  diff(v1-v2)=%d",
                         period, model, n1, n2, n1 - n2)


def main() -> None:
    logging.basicConfig(level=logging.INFO,
                        format="%(asctime)s %(levelname)s %(message)s", force=True)
    rows: list[dict] = []
    for period in PERIODS:
        df_split = make_inner_split(period, seed=SEED)
        assert_no_overlap_with_official(df_split, period)
        isp = INNER_SPLIT_DIR / f"inner_split_{period}_v1_B.csv"
        save_inner_split(df_split, isp)
        logging.info("inner_split 落盘：%s（inner_train=%d inner_val=%d）",
                     isp,
                     int((df_split.inner_split == "inner_train").sum()),
                     int((df_split.inner_split == "inner_val").sum()))

        for model in MODELS:
            work_dir = N4_V2_LOG_DIR / f"{model}_{period}"
            fh = _add_log_file(N4_V2_LOG_DIR / f"{model}_{period}.log")
            try:
                logging.info("======== %s / %s  v2 训练开始 ========", model, period)
                res = run_n4_v2(
                    period, model,
                    inner_split_df=df_split,
                    inner_split_path=str(isp),
                    seed=SEED, verbose=True,
                )
                verify_predictions_reproducible(work_dir, res)
                logging.info("======== %s / %s  推理分类栅格 ========", model, period)
                predict_raster(period, model, samples_version="v2_B",
                               mask_feature_nodata=True)
                rows.append(res)
            finally:
                logging.getLogger().removeHandler(fh)
                fh.close()

    write_model_compare(rows)
    compare_effective_pixels()

    print("\n=== v2 训练汇总 ===")
    for r in rows:
        print(f"{r['model']:3s} {r['period']}: OA={r['oa']:.4f} "
              f"Kappa={r['kappa']:.4f} macroF1={r['macro_f1']:.4f} "
              f"best_epoch={r['best_epoch']} "
              f"inner_train={r.get('n_inner_train')} "
              f"inner_val={r.get('n_inner_val')}")
    logging.info("ALL DONE: 4 组训练 + 4 幅栅格 + modelCompare 完成")


if __name__ == "__main__":
    main()
