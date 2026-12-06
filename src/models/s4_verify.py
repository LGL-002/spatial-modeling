"""A-S4 交付物复核脚本。

复核内容：
- 4 个 joblib 模型可加载，元数据与 14 维波段顺序一致；
- predict_proba 形状与概率和通过，验证集指标与精度表一致；
- 混淆矩阵合计为 144，重要性表行数符合预期；
- 输出模型与精度表的 MD5。

运行：conda run -n lqy_rs python src/models/s4_verify.py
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

from s4_dataset import (BAND_NAMES, PERIOD_PATHS, SAMPLE_PATHS, extract_features,
                        load_samples, split_dataset)
from s4_models import evaluate_model, load_model, validate_model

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
    """验证日志。"""
    LOG_DIR.mkdir(parents=True, exist_ok=True)
    logger = logging.getLogger("s4_verify")
    logger.setLevel(logging.INFO)
    logger.handlers.clear()
    handler = logging.FileHandler(LOG_DIR / "A-S4_verify_v1_A.txt", mode="w", encoding="utf-8")
    handler.setFormatter(logging.Formatter("%(asctime)s | %(levelname)s | %(message)s"))
    logger.addHandler(handler)
    logger.propagate = False
    return logger


def load_valid(period: int):
    """装载一期验证集。"""
    samples = load_samples(SAMPLE_PATHS[period], period=period)
    dataset = extract_features(PERIOD_PATHS[period], samples, period=period)
    return split_dataset(dataset, "valid")


def check_model(period: int, model_name: str, filename: str, logger: logging.Logger,
                X_valid: np.ndarray, y_valid: np.ndarray) -> None:
    """复核单个模型与对应精度表。"""
    model = load_model(CLASSIFY_DIR / filename)
    assert model.class_codes_ == [1, 2, 3, 4]
    assert tuple(model.band_names_) == BAND_NAMES
    assert int(model.period_) == period
    assert str(model.model_name_) == model_name
    proba = validate_model(model, X_valid)
    assert proba.shape == (len(X_valid), 4)
    result = evaluate_model(model, X_valid, y_valid, period, model_name)

    report = pd.read_csv(ACCURACY_DIR / f"accuracyReport_{period}_{model_name}_v1_A.csv")
    row = report.iloc[0]
    for key in ("OA", "Kappa", "F1_macro", "PA_1", "UA_1", "PA_2", "UA_2",
                "PA_3", "UA_3", "PA_4", "UA_4"):
        assert abs(float(row[key]) - float(result[key])) <= 1e-12, (key, row[key], result[key])

    cm = pd.read_csv(
        ACCURACY_DIR / f"confusionMatrix_{period}_{model_name}_v1_A.csv", index_col=0
    )
    assert cm.loc["total", "total"] == len(y_valid)
    assert int(cm.iloc[0].sum()) == 0
    assert int(cm.iloc[:, 0].sum()) == 0
    logger.info(
        "%s %s 复核通过: OA=%.6f, Kappa=%.6f, F1_macro=%.6f",
        period, model_name, result["OA"], result["Kappa"], result["F1_macro"],
    )


def main() -> None:
    logger = make_logger()
    valid = {period: load_valid(period) for period in (1992, 2021)}

    check_model(1992, "rf", "model_rf_1992_v1_A.joblib", logger, *valid[1992])
    check_model(2021, "rf", "model_rf_2021_v1_A.joblib", logger, *valid[2021])
    check_model(2021, "xgb", "model_xgb_2021_v1_A.joblib", logger, *valid[2021])
    check_model(2021, "stack", "model_stack_2021_v1_A.joblib", logger, *valid[2021])

    expected_rows = {
        "featureImportance_1992_rf_v1_A.csv": 14,
        "featureImportance_2021_rf_v1_A.csv": 14,
        "featureImportance_2021_xgb_v1_A.csv": 14,
        "featureImportance_2021_stack_v1_A.csv": 14,
        "featureImportance_2021_stack_base_v1_A.csv": 28,
        "featureImportance_1992_2021_v1_A.csv": 84,
    }
    for name, rows in expected_rows.items():
        frame = pd.read_csv(ACCURACY_DIR / name)
        assert len(frame) == rows, (name, len(frame), rows)
        logger.info("重要性表 %s 行数 %s，符合预期", name, len(frame))

    summary = pd.read_csv(ACCURACY_DIR / "accuracyReport_1992_2021_v1_A.csv")
    assert len(summary) == 4
    assert summary["OA"].between(0, 1).all()
    logger.info("精度汇总表 4 行，OA 均在 [0,1]")

    files = [
        CLASSIFY_DIR / "model_rf_1992_v1_A.joblib",
        CLASSIFY_DIR / "model_rf_2021_v1_A.joblib",
        CLASSIFY_DIR / "model_xgb_2021_v1_A.joblib",
        CLASSIFY_DIR / "model_stack_2021_v1_A.joblib",
        CLASSIFY_DIR / "readme_s4_v1_A.txt",
        ACCURACY_DIR / "accuracyReport_1992_2021_v1_A.csv",
        ACCURACY_DIR / "accuracyReport_1992_rf_v1_A.csv",
        ACCURACY_DIR / "accuracyReport_2021_rf_v1_A.csv",
        ACCURACY_DIR / "accuracyReport_2021_xgb_v1_A.csv",
        ACCURACY_DIR / "accuracyReport_2021_stack_v1_A.csv",
        ACCURACY_DIR / "confusionMatrix_1992_rf_v1_A.csv",
        ACCURACY_DIR / "confusionMatrix_2021_rf_v1_A.csv",
        ACCURACY_DIR / "confusionMatrix_2021_xgb_v1_A.csv",
        ACCURACY_DIR / "confusionMatrix_2021_stack_v1_A.csv",
        ACCURACY_DIR / "featureImportance_1992_rf_v1_A.csv",
        ACCURACY_DIR / "featureImportance_2021_rf_v1_A.csv",
        ACCURACY_DIR / "featureImportance_2021_xgb_v1_A.csv",
        ACCURACY_DIR / "featureImportance_2021_stack_v1_A.csv",
        ACCURACY_DIR / "featureImportance_2021_stack_base_v1_A.csv",
        ACCURACY_DIR / "featureImportance_1992_2021_v1_A.csv",
    ]
    for path in files:
        logger.info("MD5 %s  %s  %s bytes", md5(path), path.relative_to(ROOT), path.stat().st_size)


if __name__ == "__main__":
    main()
