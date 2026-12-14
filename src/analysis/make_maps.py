# src/analysis/make_maps.py
# ============================================================
# N6 专题图：两期地类图、街道扩张强度分级图、CVA 变化热点图。
# 要素词 map_ 见约定 §7.1；与表格一致性由 render 时读取同一 CSV 保证（约定 §十）。
# matplotlib 后端固定 Agg（无显示环境可复现），中文字体 Microsoft YaHei。
# ============================================================
from __future__ import annotations

from pathlib import Path

import matplotlib

matplotlib.use("Agg")

import matplotlib.pyplot as plt
import numpy as np
import rasterio
from matplotlib.colors import BoundaryNorm, ListedColormap

from src.analysis.common import (
    CLASS_CODES,
    CLASS_NAMES,
    RF_1992,
    RF_2021,
    ROOT,
    TOWN_SHP,
    load_class_pair,
    rasterize_towns,
)

OUT_DIR = ROOT / "result" / "map"
CLASS_COLORS = {1: "#D73027", 2: "#1A9850", 3: "#FEE08B", 4: "#4575B4"}  # 城镇红 植被绿 耕地黄 水域蓝
CLASS_CN = {1: "城镇用地", 2: "植被", 3: "耕地", 4: "水域"}
LEVELS_CN = ["缩减", "低速", "中速", "高速"]

plt.rcParams["font.sans-serif"] = ["Microsoft YaHei", "SimHei"]
plt.rcParams["axes.unicode_minus"] = False


def class_cmap() -> tuple[ListedColormap, BoundaryNorm]:
    """四类离散色带（0=NoData 灰）。"""
    colors = ["#FFFFFF"] + [CLASS_COLORS[c] for c in CLASS_CODES]
    cmap = ListedColormap(colors)
    norm = BoundaryNorm([-0.5, 0.5, 1.5, 2.5, 3.5, 4.5], cmap.N)
    return cmap, norm


def plot_class_map(
    cls: np.ndarray, title: str, out_png: Path, transform=None
) -> Path:
    """单期地类图（四类 + NoData 灰底）。"""
    assert cls.ndim == 2, "需要二维类别数组"
    cmap, norm = class_cmap()
    fig, ax = plt.subplots(figsize=(7, 6.5))
    im = ax.imshow(cls, cmap=cmap, norm=norm, interpolation="nearest")
    ax.set_title(title, fontsize=13)
    ax.set_xticks([])
    ax.set_yticks([])
    handles = [
        plt.Rectangle((0, 0), 1, 1, facecolor=CLASS_COLORS[c], edgecolor="black", lw=0.4)
        for c in CLASS_CODES
    ]
    ax.legend(handles, [CLASS_CN[c] for c in CLASS_CODES], loc="lower right", fontsize=9, framealpha=0.9)
    fig.tight_layout()
    out_png.parent.mkdir(parents=True, exist_ok=True)
    fig.savefig(out_png, dpi=200)
    plt.close(fig)
    assert out_png.exists() and out_png.stat().st_size > 0, "图未写出"
    return out_png


def plot_expansion_map(
    town_grid: np.ndarray, values: np.ndarray, town_names: list[str],
    out_png: Path, n_bins: int = 4
) -> Path:
    """街道扩张强度分级图。

    Args:
        town_grid: 街道序号栅格（0=区外）。
        values: 每街道强度（与 town_names 等长，索引 0 对应序号 1）。
        town_names: 街道名列表。
    """
    assert town_grid.ndim == 2 and len(town_names) > 0, "输入无效"
    assert len(values) == len(town_names), "强度值与街道名必须等长"
    assert int(town_grid.max()) == len(town_names), "街道名与序号不匹配"
    disp = np.where(town_grid > 0, np.asarray(values, dtype=np.float64)[town_grid - 1], np.nan)
    vals = disp[np.isfinite(disp) & (disp >= 0)]
    assert vals.size > 0, "无街道强度值"
    bins = [float(np.nanmin(disp)) - 1e-9]
    bins += list(np.quantile(vals, np.linspace(0, 1, n_bins + 1)[1:-1]))
    bins += [float(np.nanmax(disp)) + 1e-9]
    bins = sorted(set(bins))
    cmap = ListedColormap(["#4575B4", "#FFFFBF", "#FEE08B", "#FC8D59", "#D73027"][: len(bins) - 1])
    norm = BoundaryNorm(bins, cmap.N)
    fig, ax = plt.subplots(figsize=(8, 7))
    ax.imshow(disp, cmap=cmap, norm=norm, interpolation="nearest")
    ax.set_title("街道建设用地扩张强度分级（1992→2021，年均扩张率）", fontsize=13)
    ax.set_xticks([])
    ax.set_yticks([])
    cbar = fig.colorbar(plt.cm.ScalarMappable(norm=norm, cmap=cmap), ax=ax, shrink=0.75)
    cbar.set_label("强度分级（蓝=缩减 → 红=高速）", fontsize=9)
    # 街道名标注（网格质心）
    for idx, name in enumerate(town_names, start=1):
        ys, xs = np.nonzero(town_grid == idx)
        if ys.size == 0:
            continue
        ax.text(xs.mean(), ys.mean(), name, ha="center", va="center", fontsize=8, color="black")
    fig.tight_layout()
    out_png.parent.mkdir(parents=True, exist_ok=True)
    fig.savefig(out_png, dpi=200)
    plt.close(fig)
    assert out_png.exists() and out_png.stat().st_size > 0, "图未写出"
    return out_png


def plot_change_map(change: np.ndarray, out_png: Path) -> Path:
    """CVA 变化图斑图（变化红 / 未变化浅灰 / 交集外 NoData 白）。"""
    assert change.ndim == 2 and set(np.unique(change)).issubset({0, 1, 255}), "仅 0/1/255"
    cmap = ListedColormap(["#F0F0F0", "#D73027", "#FFFFFF"])
    norm = BoundaryNorm([-0.5, 0.5, 1.5, 255.5], 3)
    fig, ax = plt.subplots(figsize=(7, 6.5))
    ax.imshow(change, cmap=cmap, norm=norm, interpolation="nearest")
    ax.set_title("CVA 变化检测图斑（1992→2021，阈值=变化强度 90 分位）", fontsize=13)
    ax.set_xticks([])
    ax.set_yticks([])
    handles = [
        plt.Rectangle((0, 0), 1, 1, facecolor="#D73027", edgecolor="black", lw=0.4),
        plt.Rectangle((0, 0), 1, 1, facecolor="#F0F0F0", edgecolor="black", lw=0.4),
        plt.Rectangle((0, 0), 1, 1, facecolor="#FFFFFF", edgecolor="black", lw=0.4),
    ]
    ax.legend(handles, ["变化", "未变化", "交集外 NoData"],
              loc="lower right", fontsize=9, framealpha=0.9)
    fig.tight_layout()
    out_png.parent.mkdir(parents=True, exist_ok=True)
    fig.savefig(out_png, dpi=200)
    plt.close(fig)
    assert out_png.exists() and out_png.stat().st_size > 0, "图未写出"
    return out_png


def run_all(
    expansion_csv: Path | None = None, change_tif: Path | None = None
) -> list[Path]:
    """生成四张专题图，返回输出路径列表。

    扩张强度分级图读取 streetStats CSV 的 delta 与 area 就地计算（与表同源）。
    """
    a92, a21, valid, transform = load_class_pair(RF_1992, RF_2021)
    town_grid, towns = rasterize_towns(shape=a92.shape, transform=transform)
    paths: list[Path] = []
    paths.append(plot_class_map(a92, "1992 年土地利用分类（RF v1_A，30 m）",
                                OUT_DIR / "map_classify_1992_v1_B.png"))
    paths.append(plot_class_map(a21, "2021 年土地利用分类（RF v1_A，30 m 对齐）",
                                OUT_DIR / "map_classify_2021_v1_B.png"))
    # 街道强度（与 street_stats/expansion_index 同一公式）
    from src.analysis.street_stats import street_urban_stats
    from src.analysis.expansion_index import expansion_rows
    stats = street_urban_stats(a92, a21, valid, town_grid, list(towns["name"]))
    rows = expansion_rows(stats)
    values = np.array([r["intensity_per_year"] for r in rows], dtype=np.float64)
    assert len(towns) == len(rows)
    paths.append(plot_expansion_map(town_grid, values, list(towns["name"]),
                                    OUT_DIR / "map_expansion_v1_B.png"))
    if change_tif is None:
        change_tif = ROOT / "result" / "analysis" / "cvaChange_1992_2021_v1_B.tif"
    assert change_tif.exists(), f"CVA 结果未生成: {change_tif}"
    with rasterio.open(change_tif) as ds:
        change = ds.read(1)
    paths.append(plot_change_map(change, OUT_DIR / "map_cva_change_v1_B.png"))
    return paths


def main() -> None:
    """冒烟：合成数据出图（无真实数据依赖，Agg 后端）。"""
    import tempfile

    cls = np.zeros((6, 6), dtype=np.uint8)
    cls[1:5, 1:5] = 1
    cls[0, :] = 3
    with tempfile.TemporaryDirectory() as td:
        p = plot_class_map(cls, "smoke", Path(td) / "t.png")
        assert p.exists()
        ch = np.zeros((6, 6), dtype=np.uint8)
        ch[2:4, 2:4] = 1
        p2 = plot_change_map(ch, Path(td) / "c.png")
        assert p2.exists()
    cmap, norm = class_cmap()
    assert cmap.N == 5 and norm(4) == 4.0
    assert set(CLASS_COLORS) == set(CLASS_CODES) and len(CLASS_CN) == 4


if __name__ == "__main__":
    main()
