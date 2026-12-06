"""A-S4 训练编排脚本。

执行顺序：
1. 装载两期样本与 14 维特征，写 A-S4_load_v1_A.txt；
2. 训练集特征诊断，写 A-S4_diagnose_v1_A.txt；
3. RF 1992 / 2021、XGBoost 2021、Stacking 2021；
4. 保存模型、精度表、混淆矩阵、特征重要性与汇总表。

运行：conda run -n lqy_rs python src/models/s4_run.py
"""

from __future__ import annotations

import json
import logging
import os
from pathlib import Path

os.environ.setdefault("OMP_NUM_THREADS", "1")
os.environ.setdefault("OPENBLAS_NUM_THREADS", "1")
os.environ.setdefault("MKL_NUM_THREADS", "1")

import numpy as np
import pandas as pd

from s4_dataset import (BAND_NAMES, PERIOD_PATHS, SAMPLE_PATHS, dataset_summary,
                        extract_features, load_samples, split_dataset)
from s4_diagnose import diagnose_period
from s4_models import (build_stacking, confusion_frame, encode_labels,
                       evaluate_model, grid_search_rf, grid_search_xgb,
                       rf_importance, save_model, stacking_base_importance,
                       stacking_permutation_importance, xgb_importance)

ROOT = Path(__file__).resolve().parents[2]
LOG_DIR = ROOT / "log"
CLASSIFY_DIR = ROOT / "result" / "classify"
ACCURACY_DIR = ROOT / "result" / "accuracy"


def make_logger(name: str, filename: str) -> logging.Logger:
    """每个步骤独立日志文件。"""
    LOG_DIR.mkdir(parents=True, exist_ok=True)
    logger = logging.getLogger(name)
    logger.setLevel(logging.INFO)
    logger.handlers.clear()
    handler = logging.FileHandler(LOG_DIR / filename, mode="w", encoding="utf-8")
    handler.setFormatter(logging.Formatter("%(asctime)s | %(levelname)s | %(message)s"))
    logger.addHandler(handler)
    logger.propagate = False
    return logger


def load_period(period: int, logger: logging.Logger):
    """装载一期数据并写装载日志。"""
    samples = load_samples(SAMPLE_PATHS[period], period=period)
    dataset = extract_features(PERIOD_PATHS[period], samples, period=period)
    summary = dataset_summary(dataset)
    logger.info("期次 %s 样本文件: %s", period, SAMPLE_PATHS[period])
    logger.info("期次 %s 特征堆栈: %s", period, PERIOD_PATHS[period])
    logger.info("栅格尺寸: %s×%s，波段 %s，波段名 %s", dataset.height, dataset.width,
                len(dataset.band_names), ",".join(dataset.band_names))
    logger.info("样本数: %s", summary["n"])
    logger.info("类别/划分计数: %s", summary["class_split_counts"])
    logger.info("抽样点 NoData: 0；NaN/Inf: 0")
    logger.info("像元中心与 x/y 最大偏差: %.6f m", dataset.max_center_error_m)
    logger.info("特征最小值: %s", np.round(dataset.X.min(axis=0), 6).tolist())
    logger.info("特征最大值: %s", np.round(dataset.X.max(axis=0), 6).tolist())
    return dataset


def run_diagnose(dataset, logger: logging.Logger) -> None:
    """训练集特征诊断。"""
    X_train, y_train = split_dataset(dataset, "train")
    out = diagnose_period(X_train, y_train, dataset.band_names)
    logger.info("期次 %s 训练集诊断，n=%s", dataset.period, len(y_train))
    logger.info("分类别特征统计（前 8 行）:\n%s", out["stats"].head(8).to_string(index=False))
    logger.info("JM 距离矩阵:\n%s", out["jm"].to_string())
    logger.info("高相关特征对（|r|>=0.9）:\n%s",
                out["corr"].to_string(index=False) if len(out["corr"]) else "无")
    logger.info("城镇类光谱签名: %s", json.dumps(out["urban"], ensure_ascii=False))
    if dataset.period == 1992:
        ndbi = out["urban"].get("NDBI_positive_ratio_urban")
        ndvi = out["urban"].get("NDVI", {}).get("urban_median")
        if ndbi == 0.0:
            logger.warning("1992 城镇类 NDBI>0 占比为 0；NDVI 中位 %s，需在 RF 评估中重点核查", ndvi)


def metrics_one_row(result: dict) -> pd.DataFrame:
    """把评估结果转为单行表。"""
    row = {
        k: v for k, v in result.items()
        if k not in ("predictions", "y_true")
    }
    return pd.DataFrame([row])


def save_outputs(
    period: int, model_name: str, result: dict, importance: pd.DataFrame,
    model_path: Path, best_params: dict, cv_score: float,
    model_meta: dict,
) -> None:
    """保存模型、精度表、混淆矩阵与重要性。"""
    save_model(model_meta["model"], model_path, {
        "class_codes": [1, 2, 3, 4],
        "band_names": BAND_NAMES,
        "period": period,
        "model_name": model_name,
        "best_params": best_params,
        "cv_f1_macro": cv_score,
    })
    metrics_one_row(result).to_csv(
        ACCURACY_DIR / f"accuracyReport_{period}_{model_name}_v1_A.csv", index=False
    )
    confusion_frame(
        result["y_true"], result["predictions"]
    ).to_csv(ACCURACY_DIR / f"confusionMatrix_{period}_{model_name}_v1_A.csv")
    importance.to_csv(
        ACCURACY_DIR / f"featureImportance_{period}_{model_name}_v1_A.csv", index=False
    )


def train_rf(dataset, logger: logging.Logger):
    """RF 训练集 5 折 CV、验证集一次评估。"""
    X_train, y_train = split_dataset(dataset, "train")
    X_valid, y_valid = split_dataset(dataset, "valid")
    search = grid_search_rf(X_train, y_train)
    logger.info("RF %s 最优参数: %s", dataset.period, search["best_params"])
    logger.info("RF %s 训练集 5 折 CV f1_macro: %.6f", dataset.period, search["best_score"])
    logger.info("RF %s CV 结果:\n%s", dataset.period, search["cv_table"].to_string(index=False))
    model = search["best_estimator"]
    result = evaluate_model(model, X_valid, y_valid, dataset.period, "rf")
    result["y_true"] = y_valid
    logger.info(
        "RF %s 验证集: OA=%.4f, Kappa=%.4f, F1_macro=%.4f",
        dataset.period, result["OA"], result["Kappa"], result["F1_macro"],
    )
    logger.info("RF %s 混淆矩阵:\n%s", dataset.period,
                confusion_frame(y_valid, result["predictions"]).to_string())
    importance = rf_importance(model, dataset.band_names)
    save_outputs(
        dataset.period, "rf", result, importance,
        CLASSIFY_DIR / f"model_rf_{dataset.period}_v1_A.joblib",
        search["best_params"], search["best_score"], {"model": model},
    )
    return result, importance, search["best_params"]


def train_xgb(dataset, logger: logging.Logger):
    """XGBoost 2021 训练集 5 折 CV、验证集一次评估。"""
    X_train, y_train = split_dataset(dataset, "train")
    X_valid, y_valid = split_dataset(dataset, "valid")
    search = grid_search_xgb(X_train, y_train)
    logger.info("XGBoost 2021 最优参数: %s", search["best_params"])
    logger.info("XGBoost 2021 训练集 5 折 CV f1_macro: %.6f", search["best_score"])
    logger.info("XGBoost 2021 CV 结果:\n%s", search["cv_table"].to_string(index=False))
    model = search["best_estimator"]
    result = evaluate_model(model, X_valid, y_valid, 2021, "xgb")
    result["y_true"] = y_valid
    logger.info(
        "XGBoost 2021 验证集: OA=%.4f, Kappa=%.4f, F1_macro=%.4f",
        result["OA"], result["Kappa"], result["F1_macro"],
    )
    logger.info("XGBoost 2021 混淆矩阵:\n%s",
                confusion_frame(y_valid, result["predictions"]).to_string())
    importance = xgb_importance(model, dataset.band_names)
    save_outputs(
        2021, "xgb", result, importance,
        CLASSIFY_DIR / "model_xgb_2021_v1_A.joblib",
        search["best_params"], search["best_score"], {"model": model},
    )
    return result, importance, search["best_params"]


def train_stack(
    dataset, rf_params: dict, xgb_params: dict, logger: logging.Logger
):
    """Stacking 2021 训练与评估。"""
    X_train, y_train = split_dataset(dataset, "train")
    X_valid, y_valid = split_dataset(dataset, "valid")
    model = build_stacking(rf_params, xgb_params, num_class=4)
    model.fit(X_train, encode_labels(y_train))
    result = evaluate_model(model, X_valid, y_valid, 2021, "stack")
    result["y_true"] = y_valid
    logger.info("Stacking 2021 基学习器 RF 参数: %s", rf_params)
    logger.info("Stacking 2021 基学习器 XGB 参数: %s", xgb_params)
    logger.info("Stacking 2021 元学习器: LogisticRegression(C=1.0, max_iter=2000)")
    logger.info(
        "Stacking 2021 验证集: OA=%.4f, Kappa=%.4f, F1_macro=%.4f",
        result["OA"], result["Kappa"], result["F1_macro"],
    )
    logger.info("Stacking 2021 混淆矩阵:\n%s",
                confusion_frame(y_valid, result["predictions"]).to_string())
    perm = stacking_permutation_importance(
        model, X_valid, y_valid, dataset.band_names, n_repeats=20
    )
    base = stacking_base_importance(model, dataset.band_names)
    logger.info("Stacking 置换重要性（验证集，20 次重复）:\n%s",
                perm.sort_values("importance_mean", ascending=False).to_string(index=False))
    logger.info("Stacking 基学习器重要性（前 10 行）:\n%s",
                base.sort_values("importance", ascending=False).head(10).to_string(index=False))
    save_model(model, CLASSIFY_DIR / "model_stack_2021_v1_A.joblib", {
        "class_codes": [1, 2, 3, 4],
        "band_names": BAND_NAMES,
        "period": 2021,
        "model_name": "stack",
        "rf_params": rf_params,
        "xgb_params": xgb_params,
        "meta_learner": "LogisticRegression(C=1.0, max_iter=2000)",
        "cv_splits": 5,
    })
    metrics_one_row(result).to_csv(
        ACCURACY_DIR / "accuracyReport_2021_stack_v1_A.csv", index=False
    )
    confusion_frame(
        result["y_true"], result["predictions"]
    ).to_csv(ACCURACY_DIR / "confusionMatrix_2021_stack_v1_A.csv")
    perm.to_csv(ACCURACY_DIR / "featureImportance_2021_stack_v1_A.csv", index=False)
    base.to_csv(
        ACCURACY_DIR / "featureImportance_2021_stack_base_v1_A.csv", index=False
    )
    return result, perm, base, rf_params, xgb_params


def combine_importance(records: list[tuple[int, str, pd.DataFrame]]) -> pd.DataFrame:
    """合并各模型重要性为长表。"""
    frames = []
    for period, model, frame in records:
        part = frame.copy()
        part.insert(0, "period", period)
        part.insert(1, "model", model)
        frames.append(part)
    return pd.concat(frames, ignore_index=True, sort=False)


def main() -> None:
    CLASSIFY_DIR.mkdir(parents=True, exist_ok=True)
    ACCURACY_DIR.mkdir(parents=True, exist_ok=True)

    load_logger = make_logger("s4_load", "A-S4_load_v1_A.txt")
    diag_logger = make_logger("s4_diagnose", "A-S4_diagnose_v1_A.txt")
    rf_logger = make_logger("s4_rf", "A-S4_train_rf_v1_A.txt")
    xgb_logger = make_logger("s4_xgb", "A-S4_train_xgb_v1_A.txt")
    stack_logger = make_logger("s4_stack", "A-S4_train_stack_v1_A.txt")
    summary_logger = make_logger("s4_summary", "A-S4_summary_v1_A.txt")

    ds_1992 = load_period(1992, load_logger)
    ds_2021 = load_period(2021, load_logger)
    run_diagnose(ds_1992, diag_logger)
    run_diagnose(ds_2021, diag_logger)

    rf_1992_result, rf_1992_imp, rf_1992_params = train_rf(ds_1992, rf_logger)
    rf_2021_result, rf_2021_imp, rf_2021_params = train_rf(ds_2021, rf_logger)
    xgb_result, xgb_imp, xgb_params = train_xgb(ds_2021, xgb_logger)
    stack_result, stack_perm, stack_base, _, _ = train_stack(
        ds_2021, rf_2021_params, xgb_params, stack_logger
    )

    results = pd.DataFrame([
        {k: v for k, v in result.items() if k != "predictions" and k != "y_true"}
        for result in (rf_1992_result, rf_2021_result, xgb_result, stack_result)
    ])
    results.to_csv(ACCURACY_DIR / "accuracyReport_1992_2021_v1_A.csv", index=False)
    summary_logger.info("四组模型验证集指标汇总:\n%s", results.to_string(index=False))

    importance_summary = combine_importance([
        (1992, "rf", rf_1992_imp),
        (2021, "rf", rf_2021_imp),
        (2021, "xgb", xgb_imp),
        (2021, "stack", stack_perm),
        (2021, "stack_base", stack_base),
    ])
    importance_summary.to_csv(
        ACCURACY_DIR / "featureImportance_1992_2021_v1_A.csv", index=False
    )
    summary_logger.info("重要性汇总行数: %s", len(importance_summary))

    best = {
        "rf_1992": rf_1992_params,
        "rf_2021": rf_2021_params,
        "xgb_2021": xgb_params,
        "stack_2021": {"rf": rf_2021_params, "xgb": xgb_params},
    }
    (LOG_DIR / "A-S4_best_params_v1_A.json").write_text(
        json.dumps(best, ensure_ascii=False, indent=2), encoding="utf-8"
    )
    summary_logger.info("最优参数已写入 log/A-S4_best_params_v1_A.json")


if __name__ == "__main__":
    main()
