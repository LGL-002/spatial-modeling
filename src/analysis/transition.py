# src/analysis/transition.py
# ============================================================
# N6 转移矩阵：1992→2021 地类转移（统一 30 m 网格、两期有效交集）。
# 输出 4×4 矩阵（km² 与像元），行=1992 真实类，列=2021 预测类。
# 要素词 transitionMatrix 为约定 §7.1 未列新词，按同构规则新增（ReadMe 待约定确认）。
# ============================================================
from __future__ import annotations

from pathlib import Path

import numpy as np

from src.analysis.common import (
    CLASS_CODES,
    CLASS_NAMES,
    NODATA,
    PIXEL_AREA_M2,
    RF_1992,
    RF_2021,
    load_class_pair,
)

ROOT = Path(__file__).resolve().parents[2]
OUT_DIR = ROOT / "result" / "analysis"


def transition_matrix(
    cls_1992: np.ndarray, cls_2021: np.ndarray, valid: np.ndarray
) -> np.ndarray:
    """在有效交集上统计 1992→2021 转移像元数矩阵（4×4，类序 1..4）。

    Args:
        cls_1992: 1992 类别（0=NoData）。
        cls_2021: 对齐后的 2021 类别。
        valid: 两期均有效掩膜。

    Returns:
        计数矩阵，行 i-1 = 1992 类 i，列 j-1 = 2021 类 j。
    """
    assert cls_1992.shape == cls_2021.shape == valid.shape, "三数组 shape 必须一致"
    assert cls_1992.ndim == 2, "需要二维数组"
    v = valid & (cls_1992 > NODATA) & (cls_2021 > NODATA)
    n = len(CLASS_CODES)
    mat = np.zeros((n, n), dtype=np.int64)
    a = cls_1992[v]
    b = cls_2021[v]
    assert a.size > 0, "有效交集为空"
    for i in CLASS_CODES:
        for j in CLASS_CODES:
            mat[i - 1, j - 1] = np.count_nonzero((a == i) & (b == j))
    assert mat.sum() == a.size, "矩阵合计必须等于有效像元数"
    return mat


def write_csv(mat: np.ndarray, out_csv: Path) -> None:
    """统一 4 列 CSV：16 个分项 + 4 行合计 + 4 列合计 + 总计（单位 km² / 像元）。"""
    n = mat.shape[0]
    km2 = mat * PIXEL_AREA_M2 / 1e6
    lines = [
        "# unit: km2 (cells of 30m x 30m), cells = count of 900 m2",
        "# grid: 1992 30m native; 2021 15m nearest-resampled to 1992 grid",
        "# valid: both periods > 0 (inside boundary, no NoData)",
        "row,col,km2,cells",
    ]
    for i, ci in enumerate(CLASS_CODES):
        for j, cj in enumerate(CLASS_CODES):
            lines.append(f"{CLASS_NAMES[ci]},{CLASS_NAMES[cj]},{km2[i, j]:.4f},{mat[i, j]}")
    for i, ci in enumerate(CLASS_CODES):
        lines.append(f"{CLASS_NAMES[ci]},ROW_TOTAL,{km2[i].sum():.4f},{int(mat[i].sum())}")
    for j, cj in enumerate(CLASS_CODES):
        lines.append(f"COL_TOTAL,{CLASS_NAMES[cj]},{km2[:, j].sum():.4f},{int(mat[:, j].sum())}")
    lines.append(f"COL_TOTAL,ROW_TOTAL,{km2.sum():.4f},{int(mat.sum())}")
    out_csv.parent.mkdir(parents=True, exist_ok=True)
    out_csv.write_text("\n".join(lines) + "\n", encoding="utf-8")


def run(
    path_1992: Path = RF_1992, path_2021: Path = RF_2021,
    out_csv: Path | None = None,
) -> np.ndarray:
    """读取两期分类 → 对齐 → 转移矩阵 → 写 CSV。

    Returns:
        计数矩阵（4×4）。
    """
    a92, a21, valid, _ = load_class_pair(path_1992, path_2021)
    mat = transition_matrix(a92, a21, valid)
    if out_csv is None:
        out_csv = OUT_DIR / "transitionMatrix_1992_2021_v1_B.csv"
    write_csv(mat, out_csv)
    return mat


def main() -> None:
    """冒烟：合成两期数据验证矩阵合计与转移方向。"""
    import tempfile

    a = np.full((4, 4), 2, dtype=np.uint8)
    b = np.full((4, 4), 1, dtype=np.uint8)
    valid = np.ones((4, 4), dtype=bool)
    a[0, 0] = 3
    b[0, 0] = 1
    mat = transition_matrix(a, b, valid)
    assert mat.shape == (4, 4) and mat.sum() == 16
    assert mat[1, 0] == 15, "植被→城镇应为 15"
    assert mat[2, 0] == 1, "耕地→城镇应为 1"
    with tempfile.TemporaryDirectory() as td:
        out = Path(td) / "t.csv"
        write_csv(mat, out)
        text = out.read_text(encoding="utf-8")
        assert "COL_TOTAL,ROW_TOTAL" in text
        assert text.count("\n") == 4 + 16 + 4 + 4 + 1  # 注释+表头+分项+行合计+列合计+总计


if __name__ == "__main__":
    main()
