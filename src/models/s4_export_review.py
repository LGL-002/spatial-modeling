"""导出 1992 期 RF 验证集逐点预测，供成员B 评估城镇/耕地补点或 samples v2。

输出：
- result/accuracy/validationPredictions_1992_rf_v1_A.csv（144 点全表）
- result/accuracy/misclassified_1992_rf_v1_A.csv（错分点）
- result/accuracy/errorSummary_1992_rf_v1_A.csv（真实类→预测类计数）
- log/A-S4_review_export_v1_A.txt（导出日志与 MD5）

运行：conda run -n lqy_rs python src/models/s4_export_review.py
"""

from __future__ import annotations

import hashlib
import logging
import os
from pathlib import Path

os.environ.setdefault("OMP_NUM_THREADS", "1")
os.environ.setdefault("OPENBLAS_NUM_THREADS", "1")
os.environ.setdefault("MKL_NUM_THREADS", "1")

import numpy as np
import pandas as pd

from s4_dataset import (CLASS_NAMES, PERIOD_PATHS, SAMPLE_PATHS, extract_features,
                        load_samples, split_dataset)
from s4_models import decode_labels, load_model, validate_model

ROOT = Path(__file__).resolve().parents[2]
LOG_DIR = ROOT / "log"
CLASSIFY_DIR = ROOT / "result" / "classify"
ACCURACY_DIR = ROOT / "result" / "accuracy"


def md5(path: Path) -> str:
    """计算文件 MD5。"""
    digest = hashlib.md5()
    with path.open("rb") as handle:
        for chunk in iter(lambda: handle.read(1024 * 1024), b""):
            digest.update(chunk)
    return digest.hexdigest()


def make_logger() -> logging.Logger:
    """导出日志。"""
    LOG_DIR.mkdir(parents=True, exist_ok=True)
    logger = logging.getLogger("s4_review_export")
    logger.setLevel(logging.INFO)
    logger.handlers.clear()
    handler = logging.FileHandler(LOG_DIR / "A-S4_review_export_v1_A.txt",
                                  mode="w", encoding="utf-8")
    handler.setFormatter(logging.Formatter("%(asctime)s | %(levelname)s | %(message)s"))
    logger.addHandler(handler)
    logger.propagate = False
    return logger


def main() -> None:
    logger = make_logger()
    samples = load_samples(SAMPLE_PATHS[1992], period=1992)
    dataset = extract_features(PERIOD_PATHS[1992], samples, period=1992)
    X_valid, y_valid = split_dataset(dataset, "valid")
    valid_mask = dataset.samples["split"].astype(str).to_numpy() == "valid"
    meta = dataset.samples.loc[valid_mask].reset_index(drop=True)

    model = load_model(CLASSIFY_DIR / "model_rf_1992_v1_A.joblib")
    proba = validate_model(model, X_valid)
    pred = decode_labels(np.argmax(proba, axis=1))

    out = meta[[
        "point_id", "class_code", "class_name", "split",
        "pixel_row", "pixel_col", "x_32648", "y_32648",
    ]].copy()
    out["pred_code"] = pred
    out["pred_name"] = [CLASS_NAMES[int(code)] for code in pred]
    for i, code in enumerate((1, 2, 3, 4)):
        out[f"prob_{code}"] = proba[:, i]
    for j, name in enumerate(dataset.band_names):
        out[name] = X_valid[:, j]
    out["correct"] = (pred == y_valid).astype(int)
    out["error_type"] = np.where(
        out["correct"] == 1, "correct",
        out["class_name"] + "->" + out["pred_name"],
    )
    out["urban_cropland_confusion"] = (
        ((out["class_code"] == 1) & (out["pred_code"] == 3))
        | ((out["class_code"] == 3) & (out["pred_code"] == 1))
    ).astype(int)
    top2 = np.sort(proba, axis=1)[:, -2:]
    out["prob_margin"] = top2[:, 1] - top2[:, 0]
    out = out.sort_values(["correct", "point_id"], ignore_index=True)

    full_path = ACCURACY_DIR / "validationPredictions_1992_rf_v1_A.csv"
    error_path = ACCURACY_DIR / "misclassified_1992_rf_v1_A.csv"
    summary_path = ACCURACY_DIR / "errorSummary_1992_rf_v1_A.csv"
    out.to_csv(full_path, index=False)
    errors = out[out["correct"] == 0].copy()
    errors.to_csv(error_path, index=False)
    summary = (
        errors.groupby(["class_name", "pred_name"]).size()
        .reset_index(name="count").sort_values("count", ascending=False, ignore_index=True)
    )
    summary.to_csv(summary_path, index=False)

    logger.info("验证集总点数: %s", len(out))
    logger.info("错分点数: %s", len(errors))
    logger.info("城镇/耕地类对错分点数: %s", int(out["urban_cropland_confusion"].sum()))
    logger.info("错分类型汇总:\n%s", summary.to_string(index=False))
    for path in (full_path, error_path, summary_path):
        logger.info("MD5 %s  %s  %s bytes", md5(path), path.relative_to(ROOT),
                    path.stat().st_size)


if __name__ == "__main__":
    main()
