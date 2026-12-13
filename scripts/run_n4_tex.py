# scripts/run_n4_tex.py
# ============================================================
# N4 纹理样本对照训练（探针，非正式交付）：
#   样本：data/sample/samples/{period}/samples_{period}_v2_B.csv（纹理分层采样，
#         非官方样本，2026-12-03 对照实验产物）
#   协议：与 N4 v2 一致——v2 样本 train 按类分层 8:2 切 inner_train/inner_val，
#         仅 inner_val 早停；v2 样本 valid（144 点）训练后只评一次
#   产物：全部用 tex_B 后缀，写入 log/N4_tex/，不触碰 v1_B / v2_B 正式产物
# 目的：判断纹理采样能否让 1992 期达到 OA>75% 且 Kappa>0.70
# ============================================================
from __future__ import annotations

import csv
import logging
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
if str(ROOT) not in sys.path:
    sys.path.insert(0, str(ROOT))

import pandas as pd

from src.dl.constants import CLASS_MAP, RANDOM_STATE
from src.dl.data_patch import load_samples_full
from src.dl.inner_split import stratify_inner_split
from src.dl.metrics import compute_all_metrics
from src.dl.runner import N4_ACCURACY_DIR, N4_CLASSIFY_DIR, run_n4_v2

PERIODS = ["1992"]
MODELS = ["cnn", "vit"]
SAMPLE_VERSION = "v2_B"
OUT_VERSION = "tex_B"
SEED = RANDOM_STATE
LOG_DIR = ROOT / "log" / "N4_tex"
SPLIT_DIR = ROOT / "log" / "N4_tex" / "inner_split"


def build_inner_split(period: str) -> tuple[pd.DataFrame, Path]:
    """从纹理样本的 train 子集按类分层切 inner_train / inner_val。"""
    df = load_samples_full(period, SAMPLE_VERSION)
    train_df = df[df["split"] == "train"].copy()
    valid_ids = set(df.loc[df["split"] == "valid", "point_id"])
    split = stratify_inner_split(train_df, val_frac=0.2, seed=SEED)
    assert not (set(split["point_id"]) & valid_ids), "inner split 与 valid 存在交集"
    SPLIT_DIR.mkdir(parents=True, exist_ok=True)
    path = SPLIT_DIR / f"inner_split_{period}_{OUT_VERSION}.csv"
    split.to_csv(path, index=False, encoding="utf-8-sig")
    logging.info("inner_split：%s（inner_train=%d inner_val=%d）", path,
                 int((split.inner_split == "inner_train").sum()),
                 int((split.inner_split == "inner_val").sum()))
    return split, path


def verify_reproducible(work_dir: Path, metrics: dict) -> None:
    df = pd.read_csv(work_dir / "predictions.csv")
    m = compute_all_metrics(df["y_true"].to_numpy(), df["y_pred"].to_numpy(), len(CLASS_MAP))
    for key in ("oa", "kappa", "macro_f1"):
        assert abs(m[key] - metrics[key]) < 1e-9, \
            f"{work_dir.name}: {key} 复算不一致 {m[key]} vs {metrics[key]}"


def write_compare(rows: list[dict]) -> Path:
    out = N4_ACCURACY_DIR / f"modelCompare_n4{OUT_VERSION}.csv"
    n = len(CLASS_MAP)
    header = ["model", "period", "n_valid", "OA", "Kappa", "F1_macro"]
    for c in range(n):
        header += [f"PA_{c + 1}", f"UA_{c + 1}", f"F1_{c + 1}"]
    header += ["best_epoch", "n_params", "train_time_sec"]
    with open(out, "w", newline="", encoding="utf-8-sig") as f:
        w = csv.writer(f)
        w.writerow(header)
        for r in rows:
            row = [r["model"], r["period"], r["n_valid"],
                   f"{r['oa']:.6f}", f"{r['kappa']:.6f}", f"{r['macro_f1']:.6f}"]
            for c in range(n):
                row += [f"{r['per_class_recall'][c]:.6f}",
                        f"{r['per_class_precision'][c]:.6f}",
                        f"{r['per_class_f1'][c]:.6f}"]
            row += [r["best_epoch"], r["n_params"], round(r["train_time_sec"], 2)]
            w.writerow(row)
    logging.info("对照汇总写出：%s", out)
    return out


def main() -> None:
    logging.basicConfig(level=logging.INFO,
                        format="%(asctime)s %(levelname)s %(message)s", force=True)
    LOG_DIR.mkdir(parents=True, exist_ok=True)
    rows: list[dict] = []
    for period in PERIODS:
        split = build_inner_split(period)[0]
        isp = SPLIT_DIR / f"inner_split_{period}_{OUT_VERSION}.csv"
        for model in MODELS:
            work_dir = LOG_DIR / f"{model}_{period}"
            fh = logging.FileHandler(LOG_DIR / f"{model}_{period}.log",
                                     mode="w", encoding="utf-8")
            fh.setFormatter(logging.Formatter("%(asctime)s %(levelname)s %(message)s"))
            logging.getLogger().addHandler(fh)
            try:
                logging.info("======== %s / %s 纹理样本训练开始 ========", model, period)
                res = run_n4_v2(
                    period, model,
                    inner_split_df=split,
                    inner_split_path=str(isp),
                    samples_version=OUT_VERSION,
                    sample_version=SAMPLE_VERSION,
                    seed=SEED, verbose=True,
                    log_dir=LOG_DIR,
                )
                verify_reproducible(work_dir, res)
                rows.append(res)
            finally:
                logging.getLogger().removeHandler(fh)
                fh.close()

    write_compare(rows)
    print("\n=== 纹理样本对照结果（valid=纹理样本 144 点）===")
    for r in rows:
        ok = r["oa"] > 0.75 and r["kappa"] > 0.70
        print(f"{r['model']:3s} {r['period']}: OA={r['oa']:.4f} "
              f"Kappa={r['kappa']:.4f} macroF1={r['macro_f1']:.4f} "
              f"best_epoch={r['best_epoch']} 达标={ok}")


if __name__ == "__main__":
    main()
