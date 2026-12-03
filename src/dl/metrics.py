# src/dl/metrics.py
# ============================================================
# 分类精度指标：混淆矩阵、OA、Kappa、每类 P/R/F1、macro-F1
# 输入均为 numpy 数组，标签 0-based（长度 N）
# ============================================================
from __future__ import annotations

from typing import Tuple

import numpy as np


def confusion_matrix(y_true: np.ndarray, y_pred: np.ndarray,
                     n_classes: int = 4) -> np.ndarray:
    """
    构建 n_classes×n_classes 混淆矩阵，真值在行、预测在列。

    Args:
        y_true: 0-based 真值 (N,)
        y_pred: 0-based 预测 (N,)
        n_classes: 类别数

    Returns:
        cm[i,j] = 真值 i 被判成 j 的样本数

    Raises:
        ValueError: y_true / y_pred 长度不同、含越界值或非整数
    """
    y_true = np.asarray(y_true)
    y_pred = np.asarray(y_pred)
    if y_true.shape != y_pred.shape:
        raise ValueError(f"y_true/y_pred 长度不同：{y_true.shape} vs {y_pred.shape}")
    if len(y_true) == 0:
        raise ValueError("y_true 不能为空")
    if not np.issubdtype(y_true.dtype, np.integer) or not np.issubdtype(y_pred.dtype, np.integer):
        # 允许 float 但值必须是整数
        if not np.allclose(y_true, y_true.astype(int)) or not np.allclose(y_pred, y_pred.astype(int)):
            raise ValueError("标签必须是整数")
        y_true = y_true.astype(int)
        y_pred = y_pred.astype(int)
    if y_true.min() < 0 or y_true.max() >= n_classes or y_pred.min() < 0 or y_pred.max() >= n_classes:
        raise ValueError(
            f"标签越界：真实 [{y_true.min()},{y_true.max()}]，"
            f"预测 [{y_pred.min()},{y_pred.max()}]，n_classes={n_classes}"
        )

    cm = np.zeros((n_classes, n_classes), dtype=np.int64)
    # bincount 技巧：(i * n_classes + j) 展平索引，一次聚合
    idx = y_true * n_classes + y_pred
    counts = np.bincount(idx, minlength=n_classes * n_classes)
    cm = counts.reshape(n_classes, n_classes)
    return cm


def overall_accuracy(cm: np.ndarray) -> float:
    """OA = 对角和 / 总和；cm 已由 confusion_matrix 产生。"""
    total = cm.sum()
    if total == 0:
        raise ValueError("混淆矩阵总和为 0，无样本")
    return float(cm.diagonal().sum() / total)


def kappa(cm: np.ndarray) -> float:
    """
    Cohen's Kappa。
    Po = OA；Pe = 边缘分布乘积和（期望一致度）。
    """
    total = cm.sum()
    if total == 0:
        raise ValueError("混淆矩阵总和为 0")
    Po = cm.diagonal().sum() / total
    row_sums = cm.sum(axis=1) / total
    col_sums = cm.sum(axis=0) / total
    Pe = float(np.dot(row_sums, col_sums))
    if abs(1.0 - Pe) < 1e-12:
        # Pe==1 意味着完全按边缘分布预测，Kappa 退化定义
        return 1.0 if Po == 1.0 else 0.0
    k = (Po - Pe) / (1.0 - Pe)
    return float(k)


def per_class_prf(cm: np.ndarray) -> Tuple[np.ndarray, np.ndarray, np.ndarray]:
    """
    每类 Precision / Recall / F1。
    - Precision_i = TP_i / (TP_i + FP_i) —— 预测成 i 里面真的 i 的比例
    - Recall_i    = TP_i / (TP_i + FN_i) —— 真值 i 里被找出来的比例
    - F1_i = 2PR/(P+R)
    当分母为 0 时该指标返回 0（避免 NaN，由调用方视情况决定是否忽略该类）。
    """
    tp = cm.diagonal().astype(np.float64)
    fp = cm.sum(axis=0) - tp  # 列和 - 对角（预测成 i 但不是 i）
    fn = cm.sum(axis=1) - tp  # 行和 - 对角（是 i 但没被预测成 i）

    # 用 np.divide 的 where 参数做安全除法，避免 0/0 触发 RuntimeWarning
    prec = np.divide(tp, tp + fp, out=np.zeros_like(tp), where=(tp + fp) > 0)
    rec = np.divide(tp, tp + fn, out=np.zeros_like(tp), where=(tp + fn) > 0)
    denom = prec + rec
    f1 = np.divide(2 * prec * rec, denom, out=np.zeros_like(prec), where=denom > 0)
    return prec, rec, f1


def macro_f1(cm: np.ndarray) -> float:
    """各类 F1 简单平均（每类等权，不看样本量）。"""
    _, _, f1 = per_class_prf(cm)
    return float(f1.mean())


def compute_all_metrics(y_true: np.ndarray, y_pred: np.ndarray,
                        n_classes: int = 4) -> dict:
    """
    一键算出所有指标，返回 dict：
    {
        "cm": (n_classes, n_classes) int ndarray,
        "oa": float, "kappa": float,
        "per_class_precision": list[float], "per_class_recall": list[float],
        "per_class_f1": list[float], "macro_f1": float,
        "n_samples": int, "n_classes": int,
    }
    """
    cm = confusion_matrix(y_true, y_pred, n_classes)
    prec, rec, f1 = per_class_prf(cm)
    return {
        "cm": cm,
        "oa": overall_accuracy(cm),
        "kappa": kappa(cm),
        "per_class_precision": prec.tolist(),
        "per_class_recall": rec.tolist(),
        "per_class_f1": f1.tolist(),
        "macro_f1": macro_f1(cm),
        "n_samples": int(cm.sum()),
        "n_classes": int(n_classes),
    }


if __name__ == "__main__":
    # 手算 3×3 混淆矩阵验证 Kappa 和 F1
    # 真值:  [0,0,0,1,1,1,2,2,2]
    # 预测:  [0,0,1,1,1,2,0,2,2]
    y_t = np.array([0, 0, 0, 1, 1, 1, 2, 2, 2])
    y_p = np.array([0, 0, 1, 1, 1, 2, 0, 2, 2])
    cm = confusion_matrix(y_t, y_p, 3)
    expected = np.array([[2, 1, 0], [0, 2, 1], [1, 0, 2]])
    assert np.array_equal(cm, expected), f"混淆矩阵错：\n{cm}\n期望\n{expected}"

    res = compute_all_metrics(y_t, y_p, 3)
    assert abs(res["oa"] - 6.0 / 9.0) < 1e-6
    # Kappa 手算
    Po = 6 / 9
    Pe = (3 / 9 * 3 / 9 + 3 / 9 * 3 / 9 + 3 / 9 * 3 / 9)  # 每类都是 3/9
    expected_k = (Po - Pe) / (1 - Pe)
    assert abs(res["kappa"] - expected_k) < 1e-6
    print("metrics smoke OK: OA=%.4f Kappa=%.4f macroF1=%.4f" %
          (res["oa"], res["kappa"], res["macro_f1"]))
