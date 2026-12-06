"""A-S4 特征诊断模块。

职责：
- 分类别统计 14 维特征的均值、标准差与分位数；
- 计算类别两两 Jeffries-Matusita 距离；
- 列出高相关特征对；
- 对 1992 期城镇类做光谱签名专项检查。

运行冒烟：python src/models/s4_diagnose.py
"""

from __future__ import annotations

import numpy as np
import pandas as pd

from s4_dataset import CLASS_CODES, CLASS_NAMES


def _validate_xy(X: np.ndarray, y: np.ndarray) -> None:
    """校验 X 与 y 的维度、长度、类别编码与有限值。"""
    X = np.asarray(X)
    y = np.asarray(y)
    if X.ndim != 2:
        raise ValueError("X 必须是二维数组")
    if y.ndim != 1:
        raise ValueError("y 必须是一维数组")
    if X.shape[0] != y.shape[0]:
        raise ValueError(f"X 与 y 长度不一致: {X.shape[0]} vs {y.shape[0]}")
    if not np.isin(y, CLASS_CODES).all():
        raise ValueError("y 含非法类别编码")
    if not np.isfinite(X).all():
        raise ValueError("X 含 NaN 或 Inf")


def _validate_inputs(
    X: np.ndarray, y: np.ndarray, band_names: tuple[str, ...]
) -> None:
    """校验 X、y 与波段名的一致性。"""
    _validate_xy(X, y)
    if np.asarray(X).shape[1] != len(band_names):
        raise ValueError(
            f"特征维数与波段名数量不一致: {np.asarray(X).shape[1]} vs {len(band_names)}"
        )


def class_feature_stats(
    X: np.ndarray, y: np.ndarray, band_names: tuple[str, ...]
) -> pd.DataFrame:
    """返回长表：class_code、class_name、feature、mean、std、min、median、max。"""
    _validate_inputs(X, y, band_names)
    rows = []
    for code in CLASS_CODES:
        mask = y == code
        if not mask.any():
            continue
        subset = X[mask]
        for j, name in enumerate(band_names):
            values = subset[:, j]
            rows.append({
                "class_code": code,
                "class_name": CLASS_NAMES[code],
                "feature": name,
                "mean": float(np.mean(values)),
                "std": float(np.std(values, ddof=1)) if len(values) > 1 else 0.0,
                "min": float(np.min(values)),
                "median": float(np.median(values)),
                "max": float(np.max(values)),
            })
    return pd.DataFrame(rows)


def _jm_pair(xi: np.ndarray, xj: np.ndarray, ridge: float = 1e-6) -> float:
    """两类之间的 JM 距离，协方差加 ridge 保证可逆。"""
    d = xi.shape[1]
    mu_i = xi.mean(axis=0)
    mu_j = xj.mean(axis=0)
    ci = np.cov(xi, rowvar=False) + ridge * np.eye(d)
    cj = np.cov(xj, rowvar=False) + ridge * np.eye(d)
    s = 0.5 * (ci + cj)
    diff = mu_i - mu_j
    inv_s = np.linalg.pinv(s)
    term1 = 0.125 * float(diff @ inv_s @ diff)
    sign_s, logdet_s = np.linalg.slogdet(s)
    sign_i, logdet_i = np.linalg.slogdet(ci)
    sign_j, logdet_j = np.linalg.slogdet(cj)
    if sign_s <= 0 or sign_i <= 0 or sign_j <= 0:
        raise ValueError("协方差矩阵非正定，JM 距离无法计算")
    term2 = 0.5 * (logdet_s - 0.5 * (logdet_i + logdet_j))
    b = max(term1 + term2, 0.0)
    return float(np.sqrt(2.0 * (1.0 - np.exp(-b))))


def jm_matrix(
    X: np.ndarray, y: np.ndarray, ridge: float = 1e-6
) -> pd.DataFrame:
    """返回 4×4 JM 距离矩阵，行列均为 class_code。"""
    _validate_xy(X, y)
    codes = [code for code in CLASS_CODES if np.any(y == code)]
    mat = np.zeros((len(codes), len(codes)), dtype=float)
    for i, ci in enumerate(codes):
        for j in range(i + 1, len(codes)):
            cj = codes[j]
            value = _jm_pair(X[y == ci], X[y == cj], ridge=ridge)
            mat[i, j] = value
            mat[j, i] = value
    return pd.DataFrame(mat, index=codes, columns=codes)


def correlation_pairs(
    X: np.ndarray, band_names: tuple[str, ...], y: np.ndarray,
    threshold: float = 0.9,
) -> pd.DataFrame:
    """列出 |r| 不低于阈值的特征对。"""
    _validate_inputs(X, y, band_names)
    corr = np.corrcoef(X, rowvar=False)
    rows = []
    for i in range(len(band_names)):
        for j in range(i + 1, len(band_names)):
            r = float(corr[i, j])
            if abs(r) >= threshold:
                rows.append({
                    "feature_a": band_names[i],
                    "feature_b": band_names[j],
                    "r": r,
                })
    return pd.DataFrame(rows, columns=["feature_a", "feature_b", "r"]).sort_values(
        "r", key=lambda s: s.abs(), ascending=False, ignore_index=True
    )


def urban_signature(
    X: np.ndarray, y: np.ndarray, band_names: tuple[str, ...]
) -> dict:
    """城镇类与其余类在 NDVI、NDBI、MNDWI 上的签名对比。"""
    _validate_inputs(X, y, band_names)
    urban = y == 1
    other = ~urban
    result = {}
    for name in ("NDVI", "NDBI", "MNDWI"):
        if name not in band_names:
            continue
        j = band_names.index(name)
        result[name] = {
            "urban_mean": float(X[urban, j].mean()),
            "urban_median": float(np.median(X[urban, j])),
            "other_mean": float(X[other, j].mean()),
            "other_median": float(np.median(X[other, j])),
        }
    if "NDBI" in band_names:
        j = band_names.index("NDBI")
        result["NDBI_positive_ratio_urban"] = float((X[urban, j] > 0).mean())
        result["NDBI_positive_ratio_other"] = float((X[other, j] > 0).mean())
    result["n_urban"] = int(urban.sum())
    result["n_other"] = int(other.sum())
    return result


def diagnose_period(
    X: np.ndarray, y: np.ndarray, band_names: tuple[str, ...]
) -> dict:
    """一次返回统计表、JM 矩阵、高相关对与城镇签名。"""
    stats = class_feature_stats(X, y, band_names)
    jm = jm_matrix(X, y)
    corr = correlation_pairs(X, band_names, y)
    signature = urban_signature(X, y, band_names)
    return {"stats": stats, "jm": jm, "corr": corr, "urban": signature}


def _smoke() -> None:
    """纯断言冒烟：4 类 × 30 样本、14 维。"""
    rng = np.random.default_rng(42)
    X = rng.normal(size=(120, 14))
    y = np.repeat(np.array(CLASS_CODES), 30)
    X[y == 1, 6] += 0.5
    bands = tuple(f"F{i}" for i in range(14))
    out = diagnose_period(X, y, bands)
    assert out["stats"].shape == (4 * 14, 8)
    assert out["jm"].shape == (4, 4)
    assert np.allclose(np.diag(out["jm"]), 0.0)
    assert np.allclose(out["jm"].to_numpy(), out["jm"].to_numpy().T)
    assert (out["jm"].to_numpy() >= 0).all()
    assert (out["jm"].to_numpy() <= np.sqrt(2) + 1e-12).all()


if __name__ == "__main__":
    _smoke()
