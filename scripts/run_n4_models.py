# scripts/run_n4_models.py
# ============================================================
# N4 训练驱动：CNN / ViT × 1992 / 2021
# 用法：
#   python scripts/run_n4_models.py --all
#   python scripts/run_n4_models.py --model cnn --period 1992
# ============================================================
from __future__ import annotations

import argparse
import csv
import logging
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
if str(ROOT) not in sys.path:
    sys.path.insert(0, str(ROOT))

from src.dl.runner import run_n4, normalize_model_name

LOG_DIR = Path("log/N4")
ACCURACY_DIR = Path("result/accuracy")
MODELS = ("cnn", "vit")               # 交付物规范名
MODEL_CHOICES = ("cnn", "vit", "transformer")  # transformer 为 vit 别名
PERIODS = ("1992", "2021")


def _setup_logging(model: str, period: str) -> None:
    LOG_DIR.mkdir(parents=True, exist_ok=True)
    logging.basicConfig(
        level=logging.INFO,
        format="%(asctime)s %(levelname)s %(message)s",
        handlers=[
            logging.FileHandler(LOG_DIR / f"{model}_{period}.log", encoding="utf-8"),
            logging.StreamHandler(sys.stdout),
        ],
        force=True,
    )


def _write_summary(results: list[dict], samples_version: str) -> Path:
    out_path = ACCURACY_DIR / f"modelCompare_N4_{samples_version}.csv"
    with open(out_path, "w", newline="", encoding="utf-8-sig") as f:
        w = csv.writer(f)
        header = ["model", "period", "n_valid", "OA", "Kappa", "F1_macro"]
        for c in range(1, 5):
            header += [f"PA_{c}", f"UA_{c}", f"F1_{c}"]
        header += ["best_epoch", "n_params", "train_time_sec"]
        w.writerow(header)
        for r in results:
            row = [r["model"], r["period"], r["n_valid"],
                   f"{r['oa']:.6f}", f"{r['kappa']:.6f}", f"{r['macro_f1']:.6f}"]
            for c in range(4):
                row += [f"{r['per_class_recall'][c]:.6f}",
                        f"{r['per_class_precision'][c]:.6f}",
                        f"{r['per_class_f1'][c]:.6f}"]
            row += [r["best_epoch"], r["n_params"], f"{r['train_time_sec']:.2f}"]
            w.writerow(row)
    return out_path


def main() -> int:
    parser = argparse.ArgumentParser(description="N4 CNN/ViT 训练")
    parser.add_argument("--model", choices=MODEL_CHOICES)
    parser.add_argument("--period", choices=PERIODS)
    parser.add_argument("--samples-version", default="v1_B")
    parser.add_argument("--epochs", type=int, default=80)
    parser.add_argument("--patience", type=int, default=10)
    parser.add_argument("--all", action="store_true")
    args = parser.parse_args()

    if args.all:
        jobs = [(m, p) for m in MODELS for p in PERIODS]
    else:
        if not args.model or not args.period:
            parser.error("必须同时提供 --model 和 --period，或使用 --all")
        jobs = [(args.model, args.period)]

    results = []
    for model, period in jobs:
        model = normalize_model_name(model)
        _setup_logging(model, period)
        logging.info("=" * 60)
        logging.info("开始 N4 训练：model=%s period=%s samples=%s",
                     model, period, args.samples_version)
        metrics = run_n4(
            period=period,
            model_name=model,
            samples_version=args.samples_version,
            epochs=args.epochs,
            patience=args.patience,
        )
        results.append(metrics)
        logging.info("结果：OA=%.4f Kappa=%.4f macroF1=%.4f best_epoch=%d",
                     metrics["oa"], metrics["kappa"],
                     metrics["macro_f1"], metrics["best_epoch"])

    summary = _write_summary(results, args.samples_version)
    logging.info("全部完成，共 %d 组；汇总写入 %s", len(results), summary)
    return 0


if __name__ == "__main__":
    sys.exit(main())
