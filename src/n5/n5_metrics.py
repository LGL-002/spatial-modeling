"""N5 统一精度引擎。

职责：
- 统一标签编码（0—3 / 1—4 → 1—4）；
- 由 4×4 混淆矩阵计算 OA、Kappa、PA、UA、F1、F1_macro；
- 从 joblib 重生成成员A 验证预测（不重训）；
- 读取成员B predictions.csv；
- 输出八模型指标表与日志。

运行：conda run -n lqy_rs python src/n5/n5_metrics.py
"""

from __future__ import annotations

import logging
import sys
from pathlib import Path

import numpy as np
import pandas as pd

ROOT = Path(__file__).resolve().parents[2]
MODELS_DIR = ROOT / "src" / "models"
if str(MODELS_DIR) not in sys.path:
    sys.path.insert(0, str(MODELS_DIR))

from s4_dataset import (PERIOD_PATHS, SAMPLE_PATHS, extract_features,
                        load_samples, split_dataset)  # noqa: E402
from s4_models import decode_labels, load_model, validate_model  # noqa: E402

ACC_DIR = ROOT / "result" / "accuracy"
CLS_DIR = ROOT / "result" / "classify"
LOG_DIR = ROOT / "log"
N4_LOG_DIR = LOG_DIR / "N4_v2"

CLASSES = (1, 2, 3, 4)
N_VALID = 144
PER_CLASS = 36
A_MODELS = {1992: ("rf",), 2021: ("rf", "xgb", "stack")}
B_MODELS = {1992: ("cnn", "vit"), 2021: ("cnn", "vit")}
MODEL_ORDER = (
    (1992, "rf"), (1992, "cnn"), (1992, "vit"),
    (2021, "rf"), (2021, "xgb"), (2021, "stack"),
    (2021, "cnn"), (2021, "vit"),
)
METRIC_KEYS = ["n_valid", "OA", "Kappa", "F1_macro"] + [
    f"{prefix}_{code}" for prefix in ("PA", "UA", "F1") for code in CLASSES
]


def detect_base(values) -> int:
    """判断标签编码基数：0 表示 0—3，1 表示 1—4。"""
    unique = set(np.unique(np.asarray(values)).tolist())
    if unique <= {0, 1, 2, 3}:
        return 0
    if unique <= {1, 2, 3, 4}:
        return 1
    raise ValueError(f"标签编码非法: {sorted(unique)}")


def normalize_labels(values, base: int | None = None) -> np.ndarray:
    """把 0—3 或 1—4 统一为 1—4。"""
    array = np.asarray(values)
    if base is None:
        base = detect_base(array)
    if not set(np.unique(array).tolist()) <= set(range(base, base + 4)):
        raise ValueError(f"标签超出 {base}—{base + 3} 范围")
    return array.astype(int) + (1 - base)


def confusion_matrix(y_true, y_pred, n_classes: int = 4) -> np.ndarray:
    """按统一 1—4 编码生成混淆矩阵，行为真实、列为预测。"""
    y_true = np.asarray(y_true, dtype=int)
    y_pred = np.asarray(y_pred, dtype=int)
    if y_true.shape != y_pred.shape:
        raise ValueError("y_true 与 y_pred 长度不一致")
    if not np.isin(y_true, list(range(1, n_classes + 1))).all():
        raise ValueError("y_true 含非法类别")
    if not np.isin(y_pred, list(range(1, n_classes + 1))).all():
        raise ValueError("y_pred 含非法类别")
    matrix = np.zeros((n_classes, n_classes), dtype=int)
    for true, pred in zip(y_true, y_pred):
        matrix[int(true) - 1, int(pred) - 1] += 1
    return matrix


def metrics_from_confusion(matrix: np.ndarray) -> dict:
    """由 4×4 混淆矩阵计算 OA、Kappa、PA、UA、F1。"""
    matrix = np.asarray(matrix, dtype=int)
    if matrix.shape != (4, 4):
        raise ValueError("混淆矩阵形状必须为 4×4")
    total = int(matrix.sum())
    if total == 0:
        raise ValueError("混淆矩阵为空")
    row_sum = matrix.sum(axis=1)
    col_sum = matrix.sum(axis=0)
    diagonal = np.diag(matrix)
    oa = float(diagonal.sum()) / total
    pe = float((row_sum * col_sum).sum()) / (total * total)
    kappa = float("nan") if pe == 1.0 else (oa - pe) / (1.0 - pe)
    pa = np.divide(diagonal, row_sum, out=np.full(4, np.nan), where=row_sum > 0)
    ua = np.divide(diagonal, col_sum, out=np.full(4, np.nan), where=col_sum > 0)
    f1 = np.divide(2 * pa * ua, pa + ua, out=np.full(4, np.nan), where=(pa + ua) > 0)
    result = {
        "n_valid": total,
        "OA": oa,
        "Kappa": kappa,
        "F1_macro": float(np.nanmean(f1)),
    }
    for index, code in enumerate(CLASSES):
        result[f"PA_{code}"] = float(pa[index])
        result[f"UA_{code}"] = float(ua[index])
        result[f"F1_{code}"] = float(f1[index])
    return result


def metrics_from_predictions(y_true, y_pred, base_true: int | None = None,
                             base_pred: int | None = None) -> tuple[dict, np.ndarray]:
    """由逐点标签计算指标与 4×4 混淆矩阵。"""
    y_true = np.asarray(y_true)
    y_pred = np.asarray(y_pred)
    if y_true.shape != y_pred.shape:
        raise ValueError("y_true 与 y_pred 长度不一致")
    if base_true is None:
        base_true = detect_base(y_true)
    if base_pred is None:
        base_pred = base_true
    y_true_norm = normalize_labels(y_true, base=base_true)
    y_pred_norm = normalize_labels(y_pred, base=base_pred)
    matrix = confusion_matrix(y_true_norm, y_pred_norm)
    return metrics_from_confusion(matrix), matrix


def read_predictions(path: Path, period: int, model: str) -> dict:
    """读取一份逐点预测并计算指标。"""
    frame = pd.read_csv(Path(path), encoding="utf-8-sig")
    required = ["point_id", "y_true", "y_pred"]
    missing = [column for column in required if column not in frame.columns]
    if missing:
        raise ValueError(f"{Path(path).name} 缺字段: {missing}")
    if len(frame) != N_VALID:
        raise ValueError(f"{Path(path).name} 行数应为 {N_VALID}，实际 {len(frame)}")
    if frame["point_id"].duplicated().any():
        raise ValueError(f"{Path(path).name} 存在重复 point_id")
    base = detect_base(frame["y_true"])
    y_true = normalize_labels(frame["y_true"], base=base)
    y_pred = normalize_labels(frame["y_pred"], base=base)
    counts = np.bincount(y_true, minlength=5)[1:]
    if counts.tolist() != [PER_CLASS] * 4:
        raise ValueError(f"{Path(path).name} 类别分布异常: {counts.tolist()}")
    metrics, matrix = metrics_from_predictions(y_true, y_pred)
    return {
        "period": period,
        "model": model,
        "source": "B",
        "y_true": y_true,
        "y_pred": y_pred,
        "point_ids": frame["point_id"].astype(str).tolist(),
        "metrics": metrics,
        "confusion": matrix,
    }


def load_period_valid(period: int) -> tuple[np.ndarray, np.ndarray, list[str]]:
    """装载一期官方 valid 特征、真值与点号。"""
    samples = load_samples(SAMPLE_PATHS[period], period=period)
    dataset = extract_features(PERIOD_PATHS[period], samples, period=period)
    X_valid, y_valid = split_dataset(dataset, "valid")
    mask = dataset.samples["split"].astype(str).to_numpy() == "valid"
    valid = dataset.samples.loc[mask].reset_index(drop=True)
    if len(valid) != N_VALID:
        raise ValueError(f"{period} 期 valid 行数异常: {len(valid)}")
    counts = np.bincount(y_valid, minlength=5)[1:]
    if counts.tolist() != [PER_CLASS] * 4:
        raise ValueError(f"{period} 期类别分布异常: {counts.tolist()}")
    return X_valid, y_valid, valid["point_id"].astype(str).tolist()


def predict_a_models() -> dict:
    """从 joblib 重生成成员A 验证预测，不重训。"""
    results = {}
    for period in (1992, 2021):
        X_valid, y_valid, point_ids = load_period_valid(period)
        for model_name in A_MODELS[period]:
            path = CLS_DIR / f"model_{model_name}_{period}_v1_A.joblib"
            model = load_model(path)
            proba = validate_model(model, X_valid)
            y_pred = decode_labels(np.argmax(proba, axis=1))
            matrix = confusion_matrix(y_valid, y_pred)
            results[(period, model_name)] = {
                "period": period,
                "model": model_name,
                "source": "A",
                "y_true": y_valid,
                "y_pred": y_pred,
                "point_ids": point_ids,
                "metrics": metrics_from_confusion(matrix),
                "confusion": matrix,
            }
    return results


def load_b_models() -> dict:
    """读取成员B 四份逐点预测。"""
    results = {}
    for period in (1992, 2021):
        for model_name in B_MODELS[period]:
            path = N4_LOG_DIR / f"{model_name}_{period}" / "predictions.csv"
            results[(period, model_name)] = read_predictions(path, period, model_name)
    return results


def collect_metrics() -> dict:
    """汇总八个模型的逐点预测与指标。"""
    results = load_b_models()
    results.update(predict_a_models())
    missing = [key for key in MODEL_ORDER if key not in results]
    if missing:
        raise ValueError(f"缺少模型结果: {missing}")
    return results


def metrics_table(results: dict) -> pd.DataFrame:
    """把八模型结果转为指标表。"""
    rows = []
    for period, model in MODEL_ORDER:
        result = results[(period, model)]
        row = {"model": model, "period": period}
        row.update({key: result["metrics"][key] for key in METRIC_KEYS})
        row["source"] = result["source"]
        rows.append(row)
    return pd.DataFrame(rows)[["model", "period"] + METRIC_KEYS + ["source"]]


def assert_report_agreement(results: dict, report_dir: Path = ACC_DIR,
                            atol: float = 1e-6) -> None:
    """把引擎指标与来源精度表逐项复核。"""
    for (period, model), result in results.items():
        version = "v1_A" if result["source"] == "A" else "v2_B"
        path = Path(report_dir) / f"accuracyReport_{period}_{model}_{version}.csv"
        report = pd.read_csv(path, encoding="utf-8-sig").iloc[0]
        for key in METRIC_KEYS:
            expected = float(report[key])
            actual = float(result["metrics"][key])
            if not np.isclose(actual, expected, atol=atol, equal_nan=True):
                raise ValueError(
                    f"{period} {model} 的 {key} 不一致: {actual} vs {expected}"
                )


def write_metrics_log(results: dict, path: Path | None = None,
                      report_dir: Path = ACC_DIR) -> Path:
    """写八模型指标日志并复核来源精度表。"""
    path = Path(path) if path is not None else LOG_DIR / "A-N5_metrics_v1_A.txt"
    path.parent.mkdir(parents=True, exist_ok=True)
    logger = logging.getLogger("n5_metrics")
    logger.setLevel(logging.INFO)
    logger.handlers.clear()
    handler = logging.FileHandler(path, mode="w", encoding="utf-8")
    handler.setFormatter(logging.Formatter("%(asctime)s | %(levelname)s | %(message)s"))
    logger.addHandler(handler)
    logger.propagate = False
    try:
        table = metrics_table(results)
        logger.info("N5 统一精度引擎：八模型指标开始")
        for _, row in table.iterrows():
            pa = [round(float(row[f"PA_{code}"]), 6) for code in CLASSES]
            ua = [round(float(row[f"UA_{code}"]), 6) for code in CLASSES]
            f1 = [round(float(row[f"F1_{code}"]), 6) for code in CLASSES]
            logger.info(
                "%s %s（%s）：n_valid=%d OA=%.6f Kappa=%.6f F1_macro=%.6f "
                "PA=%s UA=%s F1=%s",
                row["period"], row["model"], row["source"], int(row["n_valid"]),
                float(row["OA"]), float(row["Kappa"]), float(row["F1_macro"]),
                pa, ua, f1,
            )
        for period, model in MODEL_ORDER:
            matrix = results[(period, model)]["confusion"]
            logger.info("%s %s 混淆矩阵合计 %d", period, model, int(matrix.sum()))
        assert_report_agreement(results, report_dir=report_dir)
        logger.info("结论：PASS；八模型指标与来源精度表逐项一致（容差 1e-6）")
    except Exception:
        logger.exception("N5 精度引擎失败")
        raise
    finally:
        handler.close()
        logger.removeHandler(handler)
    return path


def main() -> None:
    """运行八模型精度复算并写日志。"""
    write_metrics_log(collect_metrics())


if __name__ == "__main__":
    main()
