"""N5 八行模型对比表生成。

职责：
- 复用 `n5_metrics` 的八模型指标；
- 读取成员B `metrics.json` 的 best_epoch、n_params、train_time_sec；
- 计算成员A 树模型规模：RF/XGB 节点数，Stacking 为 RF+XGB 节点数加 SVM 支持向量与元学习器系数；
- 输出 `modelCompare_1992_2021_v1_A.csv`：21 个必备字段 + `standard` 分档列。

运行：conda run -n lqy_rs python src/n5/n5_compare.py
"""

from __future__ import annotations

import json
import logging
import sys
from pathlib import Path

import pandas as pd

ROOT = Path(__file__).resolve().parents[2]
sys.path.insert(0, str(ROOT / "src" / "n5"))

import n5_metrics  # noqa: E402

ACC_DIR = n5_metrics.ACC_DIR
LOG_DIR = n5_metrics.LOG_DIR
N4_LOG_DIR = n5_metrics.N4_LOG_DIR
CLASSES = n5_metrics.CLASSES

REQUIRED_FIELDS = [
    "model", "period", "n_valid", "OA", "Kappa", "F1_macro",
    "PA_1", "UA_1", "F1_1", "PA_2", "UA_2", "F1_2",
    "PA_3", "UA_3", "F1_3", "PA_4", "UA_4", "F1_4",
    "best_epoch", "n_params", "train_time_sec",
]
EXTRA_FIELDS = ["standard"]


def standard_level(oa: float, kappa: float) -> str:
    """按达标线与目标线给出分档。"""
    if oa >= 0.80 and kappa >= 0.75:
        return "target"
    if oa > 0.75 and kappa > 0.70:
        return "threshold"
    return "fail"


def count_tree_nodes(estimator) -> int:
    """统计单棵树、RF 或 XGBoost 的节点数。"""
    if hasattr(estimator, "get_booster"):
        frame = estimator.get_booster().trees_to_dataframe()
        return int(len(frame))
    if hasattr(estimator, "tree_"):
        return int(estimator.tree_.node_count)
    if hasattr(estimator, "estimators_"):
        return int(sum(count_tree_nodes(tree) for tree in estimator.estimators_))
    raise ValueError(f"无法计算模型节点数: {type(estimator).__name__}")


def count_model_params(estimator) -> int:
    """计算树模型规模；Stacking 为异构组件规模之和。"""
    if hasattr(estimator, "final_estimator_") and hasattr(estimator, "estimators_"):
        names = [name for name, _ in estimator.estimators]
        fitted = dict(zip(names, estimator.estimators_))
        rf_nodes = count_tree_nodes(fitted["rf"])
        xgb_nodes = count_tree_nodes(fitted["xgb"])
        svc = fitted["svm"].named_steps["svc"]
        svm_support = int(svc.support_vectors_.shape[0])
        meta = estimator.final_estimator_
        meta_coef = int(meta.coef_.size + meta.intercept_.size)
        return rf_nodes + xgb_nodes + svm_support + meta_coef
    return count_tree_nodes(estimator)


def load_b_params(period: int, model: str, path: Path | None = None) -> dict:
    """读取成员B 的 best_epoch、n_params、train_time_sec。"""
    path = Path(path) if path is not None else (
        N4_LOG_DIR / f"{model}_{period}" / "metrics.json"
    )
    data = json.loads(path.read_text(encoding="utf-8"))
    for key in ("best_epoch", "n_params", "train_time_sec"):
        if key not in data:
            raise ValueError(f"{Path(path).name} 缺字段: {key}")
    return {
        "best_epoch": int(data["best_epoch"]),
        "n_params": int(data["n_params"]),
        "train_time_sec": f"{float(data['train_time_sec']):.6f}",
    }


def collect_params(results: dict) -> dict:
    """汇总八模型的额外字段。"""
    params = {}
    for (period, model), result in results.items():
        if result["source"] == "A":
            estimator = n5_metrics.load_model(
                n5_metrics.CLS_DIR / f"model_{model}_{period}_v1_A.joblib"
            )
            params[(period, model)] = {
                "best_epoch": "NA",
                "n_params": count_model_params(estimator),
                "train_time_sec": "NA",
            }
        else:
            params[(period, model)] = load_b_params(period, model)
    return params


def build_compare_table(results: dict, params: dict) -> pd.DataFrame:
    """生成 8 行、21 个必备字段 + standard 的对比表。"""
    rows = []
    for period, model in n5_metrics.MODEL_ORDER:
        metrics = results[(period, model)]["metrics"]
        extra = params[(period, model)]
        row = {
            "model": model,
            "period": int(period),
            "n_valid": int(metrics["n_valid"]),
            "OA": f"{metrics['OA']:.6f}",
            "Kappa": f"{metrics['Kappa']:.6f}",
            "F1_macro": f"{metrics['F1_macro']:.6f}",
        }
        for prefix in ("PA", "UA", "F1"):
            for code in CLASSES:
                row[f"{prefix}_{code}"] = f"{metrics[f'{prefix}_{code}']:.6f}"
        row["best_epoch"] = extra["best_epoch"]
        row["n_params"] = int(extra["n_params"])
        row["train_time_sec"] = extra["train_time_sec"]
        row["standard"] = standard_level(metrics["OA"], metrics["Kappa"])
        rows.append(row)
    frame = pd.DataFrame(rows)
    return frame[REQUIRED_FIELDS + EXTRA_FIELDS]


def write_table(table: pd.DataFrame, path: Path | None = None,
                log_path: Path | None = None) -> Path:
    """写对比表与生成日志。"""
    path = Path(path) if path is not None else (
        ACC_DIR / "modelCompare_1992_2021_v1_A.csv"
    )
    path.parent.mkdir(parents=True, exist_ok=True)
    table.to_csv(path, index=False, encoding="utf-8")
    log_path = Path(log_path) if log_path is not None else (
        LOG_DIR / "A-N5_compare_v1_A.txt"
    )
    log_path.parent.mkdir(parents=True, exist_ok=True)
    logger = logging.getLogger("n5_compare")
    logger.setLevel(logging.INFO)
    logger.handlers.clear()
    handler = logging.FileHandler(log_path, mode="w", encoding="utf-8")
    handler.setFormatter(logging.Formatter("%(asctime)s | %(levelname)s | %(message)s"))
    logger.addHandler(handler)
    logger.propagate = False
    try:
        logger.info("N5 modelCompare：%d 行、%d 列（21 个必备字段 + standard）",
                    len(table), len(table.columns))
        logger.info("字段：%s", list(table.columns))
        logger.info("分档统计：%s", table["standard"].value_counts().to_dict())
        for _, row in table.iterrows():
            logger.info(
                "%s %s：OA=%s Kappa=%s F1_macro=%s standard=%s "
                "best_epoch=%s n_params=%s train_time_sec=%s",
                row["period"], row["model"], row["OA"], row["Kappa"],
                row["F1_macro"], row["standard"], row["best_epoch"],
                row["n_params"], row["train_time_sec"],
            )
        logger.info("结论：PASS；modelCompare 已生成")
    except Exception:
        logger.exception("N5 modelCompare 生成失败")
        raise
    finally:
        handler.close()
        logger.removeHandler(handler)
    return path


def write_compare(path: Path | None = None, log_path: Path | None = None) -> Path:
    """计算八模型指标与额外字段，写对比表。"""
    results = n5_metrics.collect_metrics()
    params = collect_params(results)
    table = build_compare_table(results, params)
    return write_table(table, path=path, log_path=log_path)


def main() -> None:
    """运行对比表生成。"""
    write_compare()


if __name__ == "__main__":
    main()
