# src/analysis/expansion_index.py
# ============================================================
# N6 扩张指数：街道与全区建设用地扩张强度。
#   强度（年均扩张率） = ΔA_urban(km²) /（基准期街道面积 km² × 29 年）
#   辅助列：占全区扩张总量比重 = ΔA_street / Σ ΔA_all（保留符号）
# 敏感性（N3 签收约定）：对两期分类图做 3×3 邻域众数滤波后重算，
#   同表给出 raw / smoothed 两列并报告区间与差异来源。
# 要素词 expansionIndex 见约定 §7.1。
# ============================================================
from __future__ import annotations

from pathlib import Path

import numpy as np

from src.analysis.common import (
    PIXEL_AREA_M2,
    RF_1992,
    RF_2021,
    YEARS_SPAN,
    load_class_pair,
    mode_filter_3x3,
    rasterize_towns,
)
from src.analysis.street_stats import street_urban_stats

ROOT = Path(__file__).resolve().parents[2]
OUT_DIR = ROOT / "result" / "analysis"


def expansion_rows(stats: list[dict]) -> list[dict]:
    """由街道统计计算扩张强度与占比（含全区行）。

    强度 = delta_km2 / (area_km2 × 29)；占比分母为各街道 delta 之和。
    """
    assert len(stats) > 0, "街道统计为空"
    total_delta = sum(s["delta_km2"] for s in stats)
    rows = []
    for s in stats:
        intensity = s["delta_km2"] / (s["area_km2"] * YEARS_SPAN)
        share = s["delta_km2"] / total_delta if total_delta != 0 else float("nan")
        rows.append({
            "street_name": s["street_name"],
            "area_km2": s["area_km2"],
            "delta_km2": s["delta_km2"],
            "intensity_per_year": intensity,
            "share_of_total_delta": share,
        })
    return rows


def write_csv(raw: list[dict], smooth: list[dict], out_csv: Path) -> None:
    """raw 与滤波两套强度并排写 CSV（同街道逐行对齐，附区间列）。"""
    assert len(raw) == len(smooth), "raw 与 smoothed 行数必须一致"
    lines = [
        "street_name,area_km2,delta_km2_raw,delta_km2_smooth,delta_interval,"
        "intensity_raw,intensity_smooth,intensity_interval,"
        "share_raw,share_smooth",
    ]
    for r, s in zip(raw, smooth):
        d_lo, d_hi = sorted((r["delta_km2"], s["delta_km2"]))
        i_lo, i_hi = sorted((r["intensity_per_year"], s["intensity_per_year"]))
        share_s = "" if np.isnan(s["share_of_total_delta"]) else f"{s['share_of_total_delta']:.6f}"
        lines.append(
            f"{r['street_name']},{r['area_km2']:.4f},"
            f"{r['delta_km2']:.4f},{s['delta_km2']:.4f},{d_lo:.4f}~{d_hi:.4f},"
            f"{r['intensity_per_year']:.6f},{s['intensity_per_year']:.6f},"
            f"{i_lo:.6f}~{i_hi:.6f},"
            f"{r['share_of_total_delta']:.6f},{share_s}"
        )
    out_csv.parent.mkdir(parents=True, exist_ok=True)
    out_csv.write_text("\n".join(lines) + "\n", encoding="utf-8")


def run(
    path_1992: Path = RF_1992, path_2021: Path = RF_2021,
    out_csv: Path | None = None, filter_smooth: bool = True,
) -> tuple[list[dict], list[dict]]:
    """主入口：raw 与（可选）邻域众数滤波两套街道扩张强度，写并排 CSV。

    Returns:
        (raw_rows, smooth_rows)；未开滤波时 smooth 为空列表。
    """
    a92, a21, valid, transform = load_class_pair(path_1992, path_2021)
    town_grid, towns = rasterize_towns(shape=a92.shape, transform=transform)
    names = list(towns["name"])
    raw_stats = street_urban_stats(a92, a21, valid, town_grid, names)
    raw = expansion_rows(raw_stats)
    smooth: list[dict] = []
    if filter_smooth:
        s92 = mode_filter_3x3(a92)
        s21 = mode_filter_3x3(a21)
        sm_stats = street_urban_stats(s92, s21, valid, town_grid, names)
        smooth = expansion_rows(sm_stats)
    if out_csv is None:
        out_csv = OUT_DIR / "expansionIndex_1992_2021_v1_B.csv"
    if smooth:
        write_csv(raw, smooth, out_csv)
    else:
        write_csv(raw, raw, out_csv)
    return raw, smooth


def main() -> None:
    """冒烟：合成统计验证强度与占比公式。"""
    stats = [
        {"street_name": "甲", "area_km2": 100.0, "delta_km2": 29.0},
        {"street_name": "乙", "area_km2": 100.0, "delta_km2": -14.5},
    ]
    rows = expansion_rows(stats)
    assert abs(rows[0]["intensity_per_year"] - 0.01) < 1e-12, "强度应为 29/(100×29)=0.01"
    assert abs(rows[0]["share_of_total_delta"] - 2.0) < 1e-12, "占比 = 29/14.5 = 2.0"
    assert abs(rows[1]["share_of_total_delta"] + 1.0) < 1e-12, "负增长街道占比 -1.0"
    assert YEARS_SPAN == 29


if __name__ == "__main__":
    main()
