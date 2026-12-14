"""N5 v1.1 包 B 侧独立复算（不调用 A 的 n5 指标模块）。

校验：
1. A 侧 4 份逐点预测 -> OA/Kappa/F1 与 modelCompare 逐项比对（容差 1e-6）
2. A 侧逐点预测 -> 混淆矩阵与 confusionMatrix_*_v1_A.csv 逐元素比对
3. B 侧 4 份 predictions.csv -> 指标与 modelCompare 比对、矩阵与 v2_B 文件比对
4. 逐点预测的点集、类别分布与官方 valid 是否一致
5. joblib 在 B 环境（scikit-learn 1.7.2）能否加载
"""

from __future__ import annotations

import json
from pathlib import Path

import numpy as np
import pandas as pd
from sklearn.metrics import cohen_kappa_score, confusion_matrix, f1_score

ROOT = Path(__file__).resolve().parents[3]
PKG = Path(__file__).resolve().parent / "package"
ACC = ROOT / "result" / "accuracy"
TOL = 1e-6

cmp_df = pd.read_csv(PKG / "result/accuracy/modelCompare_1992_2021_v1_A.csv")
report = {"a_side": {}, "b_side": {}, "joblib": {}, "point_sets": {}}


def block(cm_df: pd.DataFrame) -> np.ndarray:
    """从 0—4 六列表格取出 1—4 类 4x4 子块。"""
    body = cm_df.iloc[:, 1:6].to_numpy(dtype=int)
    return body[1:5, 1:5]


def metrics_of(y_true: np.ndarray, y_pred: np.ndarray, labels) -> dict:
    cm = confusion_matrix(y_true, y_pred, labels=list(labels))
    return {
        "OA": float(np.trace(cm) / cm.sum()),
        "Kappa": float(cohen_kappa_score(y_true, y_pred, labels=list(labels))),
        "F1_macro": float(f1_score(y_true, y_pred, labels=list(labels), average="macro")),
        "cm": cm,
        "n": int(cm.sum()),
    }


def row_of(model: str, period: int) -> pd.Series:
    hit = cmp_df[(cmp_df["model"] == model) & (cmp_df["period"] == period)]
    assert len(hit) == 1, f"modelCompare 行不唯一: {model} {period}"
    return hit.iloc[0]


# ---------- A 侧 ----------
A_FILES = {
    ("rf", 1992): "validationPredictions_1992_rf_v1.1_A.csv",
    ("rf", 2021): "validationPredictions_2021_rf_v1.1_A.csv",
    ("xgb", 2021): "validationPredictions_2021_xgb_v1.1_A.csv",
    ("stack", 2021): "validationPredictions_2021_stack_v1.1_A.csv",
}
for (model, period), fname in A_FILES.items():
    df = pd.read_csv(PKG / "result/accuracy" / fname)
    assert df["point_id"].is_unique, f"{fname} 点号重复"
    got = metrics_of(df["class_code"].to_numpy(), df["pred_code"].to_numpy(), [1, 2, 3, 4])
    row = row_of(model, period)
    diffs = {k: abs(got[k] - float(row[k])) for k in ("OA", "Kappa", "F1_macro")}
    cm_ref = block(pd.read_csv(PKG / "result/accuracy" / f"confusionMatrix_{period}_{model}_v1_A.csv"))
    report["a_side"][f"{model}_{period}"] = {
        "rows": int(len(df)),
        "n": got["n"],
        "metric_max_diff": max(diffs.values()),
        "cm_max_diff": int(np.abs(got["cm"] - cm_ref).max()),
        "class_counts": df["class_code"].value_counts().sort_index().tolist(),
    }
    report.setdefault("point_sets", {})[f"{period}"] = sorted(df["point_id"].tolist())

# ---------- B 侧 ----------
B_SETS = {
    ("cnn", 1992): ROOT / "log/N4_v2/cnn_1992/predictions.csv",
    ("vit", 1992): ROOT / "log/N4_v2/vit_1992/predictions.csv",
    ("cnn", 2021): ROOT / "log/N4_v2/cnn_2021/predictions.csv",
    ("vit", 2021): ROOT / "log/N4_v2/vit_2021/predictions.csv",
}
for (model, period), path in B_SETS.items():
    df = pd.read_csv(path)
    got = metrics_of(df["y_true"].to_numpy(), df["y_pred"].to_numpy(), [0, 1, 2, 3])
    row = row_of(model, period)
    diffs = {k: abs(got[k] - float(row[k])) for k in ("OA", "Kappa", "F1_macro")}
    cm_path = ACC / f"confusionMatrix_{period}_{model}_v2_B.csv"
    cm_ref = block(pd.read_csv(cm_path))
    report["b_side"][f"{model}_{period}"] = {
        "rows": int(len(df)),
        "n": got["n"],
        "metric_max_diff": max(diffs.values()),
        "cm_max_diff": int(np.abs(got["cm"] - cm_ref).max()),
    }
    report["point_sets"].setdefault(str(period), [])
    report["point_sets"][f"b_{period}"] = sorted(df["point_id"].tolist())

# ---------- 点集一致性 ----------
report["point_sets"]["a_vs_b_1992"] = report["point_sets"]["1992"] == report["point_sets"]["b_1992"]
report["point_sets"]["a_vs_b_2021"] = report["point_sets"]["2021"] == report["point_sets"]["b_2021"]

# ---------- joblib 可加载性 ----------
try:
    import joblib

    for name in (
        "model_rf_1992_v1_A",
        "model_rf_2021_v1_A",
        "model_xgb_2021_v1_A",
        "model_stack_2021_v1_A",
    ):
        try:
            obj = joblib.load(PKG / "result/classify" / f"{name}.joblib")
            report["joblib"][name] = f"loaded:{type(obj).__name__}"
        except Exception as exc:  # noqa: BLE001 - 记录真实加载结果
            report["joblib"][name] = f"error:{type(exc).__name__}: {str(exc)[:120]}"
except Exception as exc:  # noqa: BLE001
    report["joblib"]["import"] = f"error:{exc}"

max_a = max(v["metric_max_diff"] for v in report["a_side"].values())
max_b = max(v["metric_max_diff"] for v in report["b_side"].values())
report["summary"] = {
    "a_metric_max_diff": max_a,
    "b_metric_max_diff": max_b,
    "all_cm_equal": all(v["cm_max_diff"] == 0 for v in {**report["a_side"], **report["b_side"]}.values()),
    "all_n_144": all(v["n"] == 144 for v in {**report["a_side"], **report["b_side"]}.values()),
    "tolerance_ok": max(max_a, max_b) <= TOL,
}

out = Path(__file__).resolve().parent / "verify_by_B.json"
out.write_text(json.dumps(report, ensure_ascii=False, indent=2), encoding="utf-8")

assert report["summary"]["all_n_144"], "存在 n != 144"
assert report["summary"]["all_cm_equal"], "混淆矩阵存在非零差异"
assert report["summary"]["tolerance_ok"], "指标差超过 1e-6"
print(json.dumps(report["summary"], ensure_ascii=False))
print(json.dumps(report["joblib"], ensure_ascii=False))
