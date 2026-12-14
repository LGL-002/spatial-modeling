"""N5 交叉复核。

复核内容：
- 成员A 由 joblib 重推理的指标与 v1_A 精度表逐项一致；
- 成员B 由 predictions.csv 重算的指标与 v2_B 精度表逐项一致；
- 八份混淆矩阵与来源表逐元素一致、合计 144；
- 1992 RF 重推理预测与已交付逐点预测一致；
- 八行 modelCompare 的指标、分档与额外字段与引擎一致。

运行：conda run -n lqy_rs python src/n5/n5_verify.py
"""

from __future__ import annotations

import logging
import sys
from pathlib import Path

import numpy as np
import pandas as pd

ROOT = Path(__file__).resolve().parents[2]
sys.path.insert(0, str(ROOT / "src" / "n5"))

import n5_compare  # noqa: E402
import n5_intake  # noqa: E402
import n5_metrics  # noqa: E402

ACC_DIR = n5_metrics.ACC_DIR
LOG_DIR = n5_metrics.LOG_DIR


def compare_metrics(computed: dict, report: dict, keys=None,
                    atol: float = 1e-6) -> float:
    """逐项比较指标，返回最大绝对差。"""
    keys = keys or n5_metrics.METRIC_KEYS
    max_diff = 0.0
    for key in keys:
        expected = float(report[key])
        actual = float(computed[key])
        diff = abs(actual - expected)
        if not np.isfinite(diff) or diff > atol:
            raise ValueError(f"{key} 不一致: {actual} vs {expected}")
        max_diff = max(max_diff, diff)
    return max_diff


def compare_confusion(computed: np.ndarray, table: np.ndarray) -> int:
    """逐元素比较混淆矩阵，返回差值和（应为 0）。"""
    computed = np.asarray(computed, dtype=int)
    table = np.asarray(table, dtype=int)
    if computed.shape != table.shape:
        raise ValueError(f"混淆矩阵形状不一致: {computed.shape} vs {table.shape}")
    diff = int(np.abs(computed - table).sum())
    if diff != 0:
        raise ValueError(f"混淆矩阵逐元素差 {diff}")
    return diff


def check_a_saved_1992(results: dict, path: Path | None = None) -> int:
    """比较 1992 RF 重推理预测与已交付逐点预测。"""
    path = Path(path) if path is not None else (
        ACC_DIR / "validationPredictions_1992_rf_v1_A.csv"
    )
    saved = pd.read_csv(path, encoding="utf-8-sig")
    saved = saved[saved["split"].astype(str) == "valid"].copy()
    result = results[(1992, "rf")]
    computed = pd.DataFrame({
        "point_id": result["point_ids"],
        "y_true": result["y_true"],
        "y_pred": result["y_pred"],
    })
    merged = saved[["point_id", "class_code", "pred_code"]].merge(
        computed, on="point_id", how="inner"
    )
    if len(merged) != n5_metrics.N_VALID:
        raise ValueError(f"1992 逐点预测匹配 {len(merged)} 点，应为 144")
    true_diff = int((merged["class_code"].astype(int) != merged["y_true"].astype(int)).sum())
    pred_diff = int((merged["pred_code"].astype(int) != merged["y_pred"].astype(int)).sum())
    if true_diff or pred_diff:
        raise ValueError(
            f"1992 RF 逐点预测不一致: true_diff={true_diff}, pred_diff={pred_diff}"
        )
    return pred_diff


def check_model_compare_table(path: Path, results: dict, params: dict,
                              atol: float = 1e-6) -> dict:
    """复核 modelCompare 八行表的指标、分档与额外字段。"""
    frame = pd.read_csv(Path(path), encoding="utf-8", keep_default_na=False)
    expected_columns = n5_compare.REQUIRED_FIELDS + n5_compare.EXTRA_FIELDS
    if list(frame.columns) != expected_columns:
        raise ValueError(f"{Path(path).name} 字段异常: {list(frame.columns)}")
    if len(frame) != 8:
        raise ValueError(f"{Path(path).name} 行数应为 8，实际 {len(frame)}")
    for _, row in frame.iterrows():
        key = (int(row["period"]), str(row["model"]))
        if key not in results:
            raise ValueError(f"{Path(path).name} 出现未知模型: {key}")
        metrics = results[key]["metrics"]
        extra = params[key]
        for metric_key in n5_metrics.METRIC_KEYS:
            actual = float(row[metric_key])
            expected = float(metrics[metric_key])
            if abs(actual - expected) > atol:
                raise ValueError(f"{key} 的 {metric_key} 与引擎不一致")
        if str(row["best_epoch"]) != str(extra["best_epoch"]):
            raise ValueError(f"{key} 的 best_epoch 与来源不一致")
        if int(row["n_params"]) != int(extra["n_params"]):
            raise ValueError(f"{key} 的 n_params 与来源不一致")
        if str(row["train_time_sec"]) != str(extra["train_time_sec"]):
            raise ValueError(f"{key} 的 train_time_sec 与来源不一致")
        expected_standard = n5_compare.standard_level(metrics["OA"], metrics["Kappa"])
        if str(row["standard"]) != expected_standard:
            raise ValueError(f"{key} 的 standard 分档不一致")
    return {"rows": len(frame), "columns": len(frame.columns)}


def verify_all() -> dict:
    """执行全部交叉复核并写日志。"""
    LOG_DIR.mkdir(parents=True, exist_ok=True)
    logger = logging.getLogger("n5_verify")
    logger.setLevel(logging.INFO)
    logger.handlers.clear()
    handler = logging.FileHandler(
        LOG_DIR / "A-N5_verify_v1_A.txt", mode="w", encoding="utf-8"
    )
    handler.setFormatter(logging.Formatter("%(asctime)s | %(levelname)s | %(message)s"))
    logger.addHandler(handler)
    logger.propagate = False
    try:
        results = n5_metrics.collect_metrics()
        params = n5_compare.collect_params(results)
        logger.info("N5 交叉复核开始：A 侧 joblib 重推理，B 侧 predictions.csv 重算")

        overall_max = 0.0
        for period, model in n5_metrics.MODEL_ORDER:
            key = (period, model)
            source = results[key]["source"]
            version = "v1_A" if source == "A" else "v2_B"
            report_path = ACC_DIR / f"accuracyReport_{period}_{model}_{version}.csv"
            matrix_path = ACC_DIR / f"confusionMatrix_{period}_{model}_{version}.csv"
            report = pd.read_csv(report_path, encoding="utf-8-sig").iloc[0].to_dict()
            table_matrix = n5_intake.check_confusion_table(matrix_path)
            max_diff = compare_metrics(results[key]["metrics"], report)
            overall_max = max(overall_max, max_diff)
            matrix_diff = compare_confusion(results[key]["confusion"], table_matrix)
            total = int(results[key]["confusion"].sum())
            logger.info(
                "%s %s（%s）：n_valid=%d OA=%.6f Kappa=%.6f F1_macro=%.6f；"
                "指标最大差=%.3e；混淆矩阵逐元素差=%d；合计=%d；PASS",
                period, model, source, results[key]["metrics"]["n_valid"],
                results[key]["metrics"]["OA"], results[key]["metrics"]["Kappa"],
                results[key]["metrics"]["F1_macro"], max_diff, matrix_diff, total,
            )

        saved_diff = check_a_saved_1992(results)
        logger.info("1992 RF 逐点预测复核：144 点 class_code 与 pred_code 全一致")

        s1992 = n5_intake.valid_ids(1992)
        s2021 = n5_intake.valid_ids(2021)
        for key in n5_metrics.MODEL_ORDER:
            point_ids = set(results[key]["point_ids"])
            expected = s1992 if key[0] == 1992 else s2021
            if point_ids != expected:
                raise ValueError(f"{key} 点集与官方 valid 不一致")
        logger.info("点集复核：1992/2021 八模型点集均与官方 valid 144 点一致")

        compare_info = check_model_compare_table(
            ACC_DIR / "modelCompare_1992_2021_v1_A.csv", results, params
        )
        logger.info(
            "modelCompare 复核：%d 行、%d 列；指标、分档与额外字段均与引擎一致",
            compare_info["rows"], compare_info["columns"],
        )
        logger.info(
            "结论：PASS；8 模型指标与混淆矩阵、1992 逐点预测、modelCompare 全部一致；"
            "全局指标最大差=%.3e，逐点预测差=%d",
            overall_max, saved_diff,
        )
        return {
            "status": "PASS",
            "models": len(n5_metrics.MODEL_ORDER),
            "max_metric_diff": overall_max,
        }
    except Exception:
        logger.exception("N5 交叉复核失败")
        raise
    finally:
        handler.close()
        logger.removeHandler(handler)


if __name__ == "__main__":
    verify_all()
