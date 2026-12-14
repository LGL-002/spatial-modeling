# src/analysis/street_stats.py
# ============================================================
# N6 街道统计：按街道单元统计 1992/2021 建设用地（类1）面积、占比、增量与增速。
# 口径：两期统一 30 m 网格、两期有效交集；两期占比用同一分母（街道交集总面积）。
# 街道边界 v2 为 N6 唯一口径（N1 回执）。
# ============================================================
from __future__ import annotations

from pathlib import Path

import numpy as np

from src.analysis.common import (
    NODATA,
    PIXEL_AREA_M2,
    RF_1992,
    RF_2021,
    YEARS_SPAN,
    load_class_pair,
    rasterize_towns,
)

ROOT = Path(__file__).resolve().parents[2]
OUT_DIR = ROOT / "result" / "analysis"
URBAN = 1

CSV_HEADER = (
    "street_name,street_id,valid_cells,area_km2,"
    "urban_km2_1992,urban_km2_2021,urban_share_1992,urban_share_2021,"
    "delta_km2,growth_rate_29y"
)


def street_urban_stats(
    cls_1992: np.ndarray,
    cls_2021: np.ndarray,
    valid: np.ndarray,
    town_grid: np.ndarray,
    town_names: list[str],
) -> list[dict]:
    """按街道统计两期建设用地。

    Args:
        cls_1992 / cls_2021: 两期类别（2021 已对齐到 1992 网格）。
        valid: 两期均有效掩膜。
        town_grid: 街道序号栅格（0=区外），与类别同 shape。
        town_names: 街道名列表（索引 0 对应序号 1）。

    Returns:
        每街道 dict 列表，附字段与顺序见 CSV_HEADER。
    """
    assert cls_1992.shape == cls_2021.shape == valid.shape == town_grid.shape, "shape 必须一致"
    assert len(town_names) > 0, "街道名为空"
    stats: list[dict] = []
    for idx, name in enumerate(town_names, start=1):
        m = valid & (town_grid == idx)
        cells = int(np.count_nonzero(m))
        assert cells > 0, f"街道 {name} 无有效交集像元"
        u92 = int(np.count_nonzero(m & (cls_1992 == URBAN)))
        u21 = int(np.count_nonzero(m & (cls_2021 == URBAN)))
        area = cells * PIXEL_AREA_M2 / 1e6
        a92, a21 = u92 * PIXEL_AREA_M2 / 1e6, u21 * PIXEL_AREA_M2 / 1e6
        share92 = u92 / cells
        share21 = u21 / cells
        growth = (a21 - a92) / a92 if a92 > 0 else float("nan")
        stats.append({
            "street_name": name, "street_id": idx, "valid_cells": cells,
            "area_km2": round(area, 4),
            "urban_km2_1992": round(a92, 4), "urban_km2_2021": round(a21, 4),
            "urban_share_1992": round(share92, 6), "urban_share_2021": round(share21, 6),
            "delta_km2": round(a21 - a92, 4), "growth_rate_29y": growth,
        })
    return stats


def totals_row(stats: list[dict]) -> dict:
    """全区合计行（面积相加、占比按合计重算）。"""
    cells = sum(s["valid_cells"] for s in stats)
    a92 = sum(s["urban_km2_1992"] for s in stats)
    a21 = sum(s["urban_km2_2021"] for s in stats)
    area = cells * PIXEL_AREA_M2 / 1e6
    return {
        "street_name": "ALL", "street_id": 0, "valid_cells": cells,
        "area_km2": round(area, 4),
        "urban_km2_1992": round(a92, 4), "urban_km2_2021": round(a21, 4),
        "urban_share_1992": round(a92 / area, 6), "urban_share_2021": round(a21 / area, 6),
        "delta_km2": round(a21 - a92, 4),
        "growth_rate_29y": (a21 - a92) / a92 if a92 > 0 else float("nan"),
    }


def write_csv(stats: list[dict], out_csv: Path) -> None:
    """统计列表（含合计行）写 CSV。"""
    lines = [CSV_HEADER]
    for s in stats + [totals_row(stats)]:
        growth = s["growth_rate_29y"]
        growth_s = "" if np.isnan(growth) else f"{growth:.4f}"
        lines.append(
            f"{s['street_name']},{s['street_id']},{s['valid_cells']},{s['area_km2']},"
            f"{s['urban_km2_1992']},{s['urban_km2_2021']},"
            f"{s['urban_share_1992']:.6f},{s['urban_share_2021']:.6f},"
            f"{s['delta_km2']},{growth_s}"
        )
    out_csv.parent.mkdir(parents=True, exist_ok=True)
    out_csv.write_text("\n".join(lines) + "\n", encoding="utf-8")


def run(
    path_1992: Path = RF_1992, path_2021: Path = RF_2021,
    out_csv: Path | None = None,
) -> list[dict]:
    """主入口：对齐 → 街道栅格化 → 统计 → 写 CSV（含合计行）。"""
    a92, a21, valid, transform = load_class_pair(path_1992, path_2021)
    town_grid, towns = rasterize_towns(shape=a92.shape, transform=transform)
    stats = street_urban_stats(a92, a21, valid, town_grid, list(towns["name"]))
    if out_csv is None:
        out_csv = OUT_DIR / "streetStats_1992_2021_v1_B.csv"
    write_csv(stats, out_csv)
    return stats


def main() -> None:
    """冒烟：合成数据验证街道统计与合计守恒。"""
    cls92 = np.full((4, 4), 2, dtype=np.uint8)
    cls21 = np.full((4, 4), 2, dtype=np.uint8)
    cls92[:2, :] = 1
    cls21[:, :3] = 1
    valid = np.ones((4, 4), dtype=bool)
    grid = np.concatenate([np.full((4, 2), 1), np.full((4, 2), 2)], axis=1).astype(np.int16)
    stats = street_urban_stats(cls92, cls21, valid, grid, ["甲街道", "乙街道"])
    assert len(stats) == 2
    assert stats[0]["urban_km2_1992"] > 0 and stats[0]["delta_km2"] != 0
    tot = totals_row(stats)
    assert abs(tot["urban_km2_1992"] - sum(s["urban_km2_1992"] for s in stats)) < 1e-9
    assert tot["valid_cells"] == 16


if __name__ == "__main__":
    main()
