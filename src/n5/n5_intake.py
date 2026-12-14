"""N5 输入接收与三项检查。

检查内容：
- 成员A 4 个 joblib 模型可加载，元数据与 14 维波段顺序一致；
- 成员A 4 份 v1_A 精度表、成员B 4 份 v2_B 精度表 n_valid=144，指标在合法范围；
- 成员B 4 份 predictions.csv 与官方 valid 144 点一致，重算 OA/Kappa/F1 与 v2 表一致；
- 成员A 1992 逐点预测与成员B 1992 预测点集一致；2021 用官方 valid 样本点集核对；
- 混淆矩阵 6×6、合计 144；
- 登记输入 MD5。

运行：conda run -n lqy_rs python src/n5/n5_intake.py
"""

from __future__ import annotations

import hashlib
import logging
import sys
from pathlib import Path

import joblib
import numpy as np
import pandas as pd

from n5_metrics import (confusion_matrix, detect_base, metrics_from_confusion,
                        normalize_labels)  # noqa: E402

ROOT = Path(__file__).resolve().parents[2]
ACC_DIR = ROOT / "result" / "accuracy"
CLS_DIR = ROOT / "result" / "classify"
LOG_DIR = ROOT / "log"
SAMPLE_DIR = ROOT / "data" / "sample"
FEATURE_DIR = ROOT / "data" / "feature"
N4_LOG_DIR = LOG_DIR / "N4_v2"
A5_REPORT = ROOT / "result" / "as5" / "as5_report_1992_v1_A.md"

CLASSES = (1, 2, 3, 4)
N_VALID = 144
PER_CLASS = 36

ACC_REQUIRED = ["period", "model", "n_valid", "OA", "Kappa", "F1_macro"] + [
    f"{prefix}_{code}" for prefix in ("PA", "UA", "F1") for code in CLASSES
]
MODEL_COMPARE_FIELDS = [
    "model", "period", "n_valid", "OA", "Kappa", "F1_macro",
    "PA_1", "UA_1", "F1_1", "PA_2", "UA_2", "F1_2",
    "PA_3", "UA_3", "F1_3", "PA_4", "UA_4", "F1_4",
    "best_epoch", "n_params", "train_time_sec",
]

A_MODELS = (
    (1992, "rf", "model_rf_1992_v1_A.joblib"),
    (2021, "rf", "model_rf_2021_v1_A.joblib"),
    (2021, "xgb", "model_xgb_2021_v1_A.joblib"),
    (2021, "stack", "model_stack_2021_v1_A.joblib"),
)

B_MODELS = (
    (1992, "cnn", N4_LOG_DIR / "cnn_1992" / "predictions.csv"),
    (1992, "vit", N4_LOG_DIR / "vit_1992" / "predictions.csv"),
    (2021, "cnn", N4_LOG_DIR / "cnn_2021" / "predictions.csv"),
    (2021, "vit", N4_LOG_DIR / "vit_2021" / "predictions.csv"),
)


def md5(path: Path) -> str:
    """计算文件 MD5。"""
    digest = hashlib.md5()
    with Path(path).open("rb") as handle:
        for chunk in iter(lambda: handle.read(1024 * 1024), b""):
            digest.update(chunk)
    return digest.hexdigest()


def read_csv(path: Path) -> pd.DataFrame:
    """读取 CSV，兼容带 BOM 的成员B 文件。"""
    return pd.read_csv(Path(path), encoding="utf-8-sig")


def check_accuracy_table(path: Path, period: int, model: str) -> dict:
    """检查一份单行精度表。"""
    frame = read_csv(path)
    missing = [column for column in ACC_REQUIRED if column not in frame.columns]
    if missing:
        raise ValueError(f"{Path(path).name} 缺字段: {missing}")
    if len(frame) != 1:
        raise ValueError(f"{Path(path).name} 行数应为 1，实际 {len(frame)}")
    row = frame.iloc[0].to_dict()
    if int(row["period"]) != period:
        raise ValueError(f"{Path(path).name} 期次 {row['period']} != {period}")
    if str(row["model"]) != model:
        raise ValueError(f"{Path(path).name} 模型 {row['model']} != {model}")
    if int(row["n_valid"]) != N_VALID:
        raise ValueError(f"{Path(path).name} n_valid {row['n_valid']} != {N_VALID}")
    for key in ["OA", "Kappa", "F1_macro"] + [
        f"{prefix}_{code}" for prefix in ("PA", "UA", "F1") for code in CLASSES
    ]:
        value = float(row[key])
        low, high = (-1.0, 1.0) if key == "Kappa" else (0.0, 1.0)
        if not np.isfinite(value) or not (low <= value <= high):
            raise ValueError(f"{Path(path).name} 的 {key} 非法: {value}")
    return row


def check_confusion_table(path: Path) -> np.ndarray:
    """检查 6×6 混淆矩阵（0—4 + 合计）并返回 4×4 类别矩阵。"""
    frame = pd.read_csv(Path(path), index_col=0, encoding="utf-8-sig")
    expected = ["0", "1", "2", "3", "4", "total"]
    frame.index = [str(index).strip() for index in frame.index]
    frame.columns = [str(column).strip() for column in frame.columns]
    if frame.index.tolist() != expected:
        raise ValueError(f"{Path(path).name} 行标签异常: {frame.index.tolist()}")
    if frame.columns.tolist() != expected:
        raise ValueError(f"{Path(path).name} 列标签异常: {frame.columns.tolist()}")
    values = frame.to_numpy(dtype=int)
    if values.shape != (6, 6):
        raise ValueError(f"{Path(path).name} 形状异常: {values.shape}")
    if (values < 0).any():
        raise ValueError(f"{Path(path).name} 含负值")
    matrix = frame.loc[[str(code) for code in CLASSES],
                       [str(code) for code in CLASSES]].to_numpy(dtype=int)
    if int(matrix.sum()) != N_VALID:
        raise ValueError(f"{Path(path).name} 合计 {matrix.sum()} != {N_VALID}")
    if not (frame.loc["0", expected[:-1]] == 0).all():
        raise ValueError(f"{Path(path).name} 的 0 行非零")
    if not (frame.loc[expected[:-1], "0"] == 0).all():
        raise ValueError(f"{Path(path).name} 的 0 列非零")
    for label in [str(code) for code in CLASSES]:
        row_total = int(frame.loc[label, expected[:-1]].sum())
        col_total = int(frame.loc[expected[:-1], label].sum())
        if int(frame.loc[label, "total"]) != row_total:
            raise ValueError(f"{Path(path).name} 第 {label} 行合计不一致")
        if int(frame.loc["total", label]) != col_total:
            raise ValueError(f"{Path(path).name} 第 {label} 列合计不一致")
    if int(frame.loc["total", "total"]) != N_VALID:
        raise ValueError(f"{Path(path).name} 总合计 != {N_VALID}")
    return matrix


def check_predictions(path: Path, period: int, model: str,
                      report_path: Path | None = None) -> dict:
    """检查逐点预测并与对应精度表复核。"""
    frame = read_csv(path)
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
    metrics = metrics_from_confusion(confusion_matrix(y_true, y_pred))
    report_path = Path(report_path) if report_path is not None else (
        ACC_DIR / f"accuracyReport_{period}_{model}_v2_B.csv"
    )
    report = check_accuracy_table(report_path, period, model)
    keys = ["OA", "Kappa", "F1_macro"] + [
        f"{prefix}_{code}" for prefix in ("PA", "UA", "F1") for code in CLASSES
    ]
    for key in keys:
        if not np.isclose(metrics[key], float(report[key]), atol=1e-6, equal_nan=True):
            raise ValueError(
                f"{Path(path).name} 与精度表 {key} 不一致: "
                f"{metrics[key]} vs {report[key]}"
            )
    metrics["point_ids"] = set(frame["point_id"].astype(str))
    return metrics


def check_a_predictions_1992() -> dict:
    """检查成员A 1992 RF 逐点预测并与 v1_A 精度表复核。"""
    path = ACC_DIR / "validationPredictions_1992_rf_v1_A.csv"
    frame = read_csv(path)
    required = ["point_id", "class_code", "pred_code", "split"]
    missing = [column for column in required if column not in frame.columns]
    if missing:
        raise ValueError(f"{path.name} 缺字段: {missing}")
    valid = frame[frame["split"] == "valid"].copy()
    if len(valid) != N_VALID:
        raise ValueError(f"{path.name} valid 行数应为 {N_VALID}，实际 {len(valid)}")
    base = detect_base(valid["class_code"])
    y_true = normalize_labels(valid["class_code"], base=base)
    y_pred = normalize_labels(valid["pred_code"], base=base)
    metrics = metrics_from_confusion(confusion_matrix(y_true, y_pred))
    report = check_accuracy_table(
        ACC_DIR / "accuracyReport_1992_rf_v1_A.csv", 1992, "rf"
    )
    for key in ["OA", "Kappa", "F1_macro"] + [
        f"{prefix}_{code}" for prefix in ("PA", "UA", "F1") for code in CLASSES
    ]:
        if not np.isclose(metrics[key], float(report[key]), atol=1e-6, equal_nan=True):
            raise ValueError(f"{path.name} 与精度表 {key} 不一致")
    metrics["point_ids"] = set(valid["point_id"].astype(str))
    return metrics


def check_model_metadata(path: Path, period: int, model: str) -> dict:
    """检查 joblib 模型可加载、元数据与 I/O 形状。"""
    estimator = joblib.load(Path(path))
    class_codes = list(getattr(estimator, "class_codes_", []))
    band_names = list(getattr(estimator, "band_names_", []))
    if class_codes != [1, 2, 3, 4]:
        raise ValueError(f"{Path(path).name} class_codes_ 异常: {class_codes}")
    if len(band_names) != 14:
        raise ValueError(f"{Path(path).name} band_names_ 维数异常: {len(band_names)}")
    if int(getattr(estimator, "period_", -1)) != period:
        raise ValueError(f"{Path(path).name} period_ 异常")
    if str(getattr(estimator, "model_name_", "")) != model:
        raise ValueError(f"{Path(path).name} model_name_ 异常")
    probe = np.zeros((2, 14), dtype=float)
    proba = estimator.predict_proba(probe)
    if proba.shape != (2, 4):
        raise ValueError(f"{Path(path).name} predict_proba 形状异常: {proba.shape}")
    if not np.allclose(proba.sum(axis=1), 1.0, atol=1e-6):
        raise ValueError(f"{Path(path).name} 概率和不为 1")
    return {"class_codes": class_codes, "band_names": band_names}


def check_model_compare(path: Path) -> pd.DataFrame:
    """检查成员B 的 N4 对比表字段与行数。"""
    frame = read_csv(path)
    missing = [column for column in MODEL_COMPARE_FIELDS if column not in frame.columns]
    if missing:
        raise ValueError(f"{Path(path).name} 缺字段: {missing}")
    if len(frame) != 4:
        raise ValueError(f"{Path(path).name} 行数应为 4，实际 {len(frame)}")
    keys = set(zip(frame["period"].astype(int), frame["model"].astype(str)))
    expected = {(1992, "cnn"), (1992, "vit"), (2021, "cnn"), (2021, "vit")}
    if keys != expected:
        raise ValueError(f"{Path(path).name} 模型行异常: {sorted(keys)}")
    return frame


def valid_ids(period: int) -> set[str]:
    """读取一期官方样本的 valid 点集并核对 144/36。"""
    frame = read_csv(SAMPLE_DIR / f"samples_{period}_v1_B.csv")
    valid = frame[frame["split"] == "valid"].copy()
    if len(valid) != N_VALID:
        raise ValueError(f"samples_{period}_v1_B.csv valid 行数异常: {len(valid)}")
    counts = valid["class_code"].value_counts().sort_index().tolist()
    if counts != [PER_CLASS] * 4:
        raise ValueError(f"samples_{period}_v1_B.csv 类别分布异常: {counts}")
    return set(valid["point_id"].astype(str))


def run_intake() -> dict:
    """执行全部接收检查并写日志。"""
    LOG_DIR.mkdir(parents=True, exist_ok=True)
    logger = logging.getLogger("n5_intake")
    logger.setLevel(logging.INFO)
    logger.handlers.clear()
    handler = logging.FileHandler(
        LOG_DIR / "A-N5_intake_v1_A.txt", mode="w", encoding="utf-8"
    )
    handler.setFormatter(logging.Formatter("%(asctime)s | %(levelname)s | %(message)s"))
    logger.addHandler(handler)
    logger.propagate = False
    try:
        import sklearn
        import xgboost

        logger.info("N5 输入接收与三项检查开始")
        logger.info(
            "Python %s | numpy %s | pandas %s | sklearn %s | xgboost %s | joblib %s",
            sys.version.split()[0], np.__version__, pd.__version__,
            sklearn.__version__, xgboost.__version__, joblib.__version__,
        )
        cov = np.cov(np.array([[1.0, 2.0], [3.0, 4.0]]))
        assert cov.shape == (2, 2)
        logger.info("numpy 冒烟通过：np.cov 未触发 0xc06d007f")

        for period, model, filename in A_MODELS:
            path = CLS_DIR / filename
            meta = check_model_metadata(path, period, model)
            logger.info(
                "A 模型 %s：period=%s model=%s class_codes=%s bands=%d MD5=%s",
                filename, period, model, meta["class_codes"],
                len(meta["band_names"]), md5(path),
            )

        for period, model, _ in A_MODELS:
            path = ACC_DIR / f"accuracyReport_{period}_{model}_v1_A.csv"
            row = check_accuracy_table(path, period, model)
            logger.info(
                "A 精度表 %s：n_valid=%s OA=%.6f Kappa=%.6f F1_macro=%.6f MD5=%s",
                path.name, row["n_valid"], float(row["OA"]),
                float(row["Kappa"]), float(row["F1_macro"]), md5(path),
            )

        for period, model, prediction_path in B_MODELS:
            path = ACC_DIR / f"accuracyReport_{period}_{model}_v2_B.csv"
            row = check_accuracy_table(path, period, model)
            logger.info(
                "B 精度表 %s：n_valid=%s OA=%.6f Kappa=%.6f F1_macro=%.6f MD5=%s",
                path.name, row["n_valid"], float(row["OA"]),
                float(row["Kappa"]), float(row["F1_macro"]), md5(path),
            )

        b_metrics = {}
        for period, model, prediction_path in B_MODELS:
            metrics = check_predictions(prediction_path, period, model)
            b_metrics[(period, model)] = metrics
            logger.info(
                "B 预测 %s：144 行、36/类，重算 OA=%.6f Kappa=%.6f F1_macro=%.6f，"
                "与 v2_B 精度表一致，MD5=%s",
                prediction_path.relative_to(ROOT), metrics["OA"], metrics["Kappa"],
                metrics["F1_macro"], md5(prediction_path),
            )

        a_1992 = check_a_predictions_1992()
        logger.info(
            "A 预测 validationPredictions_1992_rf_v1_A.csv：144 行，"
            "重算 OA=%.6f Kappa=%.6f F1_macro=%.6f，与 v1_A 精度表一致，MD5=%s",
            a_1992["OA"], a_1992["Kappa"], a_1992["F1_macro"],
            md5(ACC_DIR / "validationPredictions_1992_rf_v1_A.csv"),
        )

        for period, model, _ in A_MODELS:
            path = ACC_DIR / f"confusionMatrix_{period}_{model}_v1_A.csv"
            matrix = check_confusion_table(path)
            logger.info(
                "A 混淆矩阵 %s：4×4 合计 %d，6×6 合计自洽，MD5=%s",
                path.name, int(matrix.sum()), md5(path),
            )
        for period, model, _ in B_MODELS:
            path = ACC_DIR / f"confusionMatrix_{period}_{model}_v2_B.csv"
            matrix = check_confusion_table(path)
            logger.info(
                "B 混淆矩阵 %s：4×4 合计 %d，6×6 合计自洽，MD5=%s",
                path.name, int(matrix.sum()), md5(path),
            )

        compare_path = ACC_DIR / "modelCompare_N4_v2_B.csv"
        compare = check_model_compare(compare_path)
        logger.info(
            "B 对比表 %s：%d 行、%d 字段，MD5=%s",
            compare_path.name, len(compare), len(MODEL_COMPARE_FIELDS), md5(compare_path),
        )

        s1992 = valid_ids(1992)
        s2021 = valid_ids(2021)
        b_1992 = b_metrics[(1992, "cnn")]["point_ids"]
        b_2021 = b_metrics[(2021, "cnn")]["point_ids"]
        assert s1992 == a_1992["point_ids"] == b_1992
        assert s2021 == b_2021
        assert b_metrics[(1992, "vit")]["point_ids"] == s1992
        assert b_metrics[(2021, "vit")]["point_ids"] == s2021
        logger.info(
            "点集核对：1992 valid 144 与 A/B 预测一致；2021 valid 144 与 B 预测一致"
        )

        sample_paths = [
            SAMPLE_DIR / "samples_1992_v1_B.csv",
            SAMPLE_DIR / "samples_2021_v1_B.csv",
        ]
        feature_paths = [
            FEATURE_DIR / "1992_featureStack_v1_A.tif",
            FEATURE_DIR / "2021_featureStack_v1_A.tif",
        ]
        for path in sample_paths + feature_paths:
            logger.info("输入文件 %s：MD5=%s", path.name, md5(path))
        logger.info("A-S5 报告 %s：MD5=%s", A5_REPORT.name, md5(A5_REPORT))

        logger.info("结论：PASS；输入齐全，三项检查通过，无暂停等待项")
        return {
            "status": "PASS",
            "a_models": len(A_MODELS),
            "b_models": len(B_MODELS),
            "valid_points": N_VALID,
        }
    except Exception:
        logger.exception("N5 输入接收失败")
        raise
    finally:
        handler.close()
        logger.removeHandler(handler)


if __name__ == "__main__":
    run_intake()
