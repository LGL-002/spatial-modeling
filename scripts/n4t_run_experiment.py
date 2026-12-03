# scripts/n4t_run_experiment.py
# ============================================================
# 对照实验训练驱动：4 组 = 2 期 × 2 采样规则
# 用法：
#   python scripts/n4t_run_experiment.py --all
#   python scripts/n4t_run_experiment.py --period 1992 --group baseline_random
# ============================================================
from __future__ import annotations

import argparse
import logging
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
if str(ROOT) not in sys.path:
    sys.path.insert(0, str(ROOT))

from src.dl.runner import run_experiment

EXPERIMENT_DIR = Path("result/experiment/texture_sampling")
LOG_DIR = Path("log/N2-texsample")

GROUPS = {
    "baseline_random": "v1_B",
    "texture_stratified": "v2_B",
}


def _setup_logging(period: str, group: str) -> None:
    LOG_DIR.mkdir(parents=True, exist_ok=True)
    logging.basicConfig(
        level=logging.INFO,
        format="%(asctime)s %(levelname)s %(message)s",
        handlers=[
            logging.FileHandler(LOG_DIR / f"{period}_{group}.log", encoding="utf-8"),
            logging.StreamHandler(sys.stdout),
        ],
        force=True,
    )


def main():
    parser = argparse.ArgumentParser()
    parser.add_argument("--period", choices=["1992", "2021"])
    parser.add_argument("--group", choices=list(GROUPS))
    parser.add_argument("--epochs", type=int, default=80)
    parser.add_argument("--patience", type=int, default=10)
    parser.add_argument("--all", action="store_true")
    args = parser.parse_args()

    if args.all:
        jobs = [(p, g) for p in ("1992", "2021") for g in GROUPS]
    else:
        if not args.period or not args.group:
            parser.error("必须同时提供 --period 和 --group，或使用 --all")
        jobs = [(args.period, args.group)]

    results = []
    for period, group in jobs:
        _setup_logging(period, group)
        logging.info("=" * 60)
        logging.info("开始实验：period=%s group=%s samples=%s",
                     period, group, GROUPS[group])
        metrics = run_experiment(
            period=period,
            group=group,
            samples_version=GROUPS[group],
            epochs=args.epochs,
            patience=args.patience,
        )
        results.append(metrics)
        logging.info("结果：OA=%.4f Kappa=%.4f macroF1=%.4f",
                     metrics["oa"], metrics["kappa"], metrics["macro_f1"])

    logging.info("全部完成，共 %d 组", len(results))
    return 0


if __name__ == "__main__":
    sys.exit(main())
