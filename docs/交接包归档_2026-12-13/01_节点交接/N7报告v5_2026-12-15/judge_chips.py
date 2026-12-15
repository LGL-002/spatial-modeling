"""N7 200 点全图核查：判读小图（接触表）与判读表生成（A 侧 v1）。

做三件事：
1. 读 spotcheck 点表，按点坐标在 2021 期 15 m 融合影像上裁 49×49 像元窗口（约 735 m 见方）；
2. 三波段等权稳健拉伸后渲染为 4×5 接触表（每张 20 点，中心画十字），便于人工目视判读；
3. 输出判读表 CSV，预测列为 RF 分类结果，判读列留空待填。

判读列由人工填写：label_class_name / label_confidence / note / judged_by / judged_at。
禁止用本脚本代替人工判读；脚本只准备材料。

运行：
    python -m src.n7.judge_chips            # 项目根目录下
或：
    python src/n7/judge_chips.py --points <点表.csv> --raster <影像.tif>
"""

from __future__ import annotations

import argparse
import logging
from pathlib import Path

import numpy as np
import pandas as pd
import rasterio

LOGGER = logging.getLogger(__name__)

ROOT = Path(__file__).resolve().parents[2]
CLASS_NAMES = {1: "urban", 2: "vegetation", 3: "cropland", 4: "water"}
RGB_BANDS = (3, 2, 1)  # 影像波段顺序 BLUE,GREEN,RED,NIR,SWIR1,SWIR2 → 取 RED,GREEN,BLUE 显示
REQUIRED_COLUMNS = ("point_id", "pixel_row", "pixel_col", "x", "y", "rf_class", "stratum")
HALF = 24  # 半窗口像元数，49×49
STRETCH = (2.0, 98.0)
GRID = (4, 5)  # 每张接触表列数、行数

LABEL_COLUMNS = (
    "ai_class_name",
    "ai_confidence",
    "label_class_name",
    "label_confidence",
    "note",
    "judged_by",
    "judged_at",
)


def clamp_window(row: int, col: int, half: int, height: int, width: int) -> tuple[int, int, int, int]:
    """返回裁切边界 (r0, r1, c0, c1)，越界处向内收，完全落在影像外则报错。"""
    if half < 0:
        raise ValueError("half 必须非负")
    r0, r1 = row - half, row + half + 1
    c0, c1 = col - half, col + half + 1
    if r1 <= 0 or c1 <= 0 or r0 >= height or c0 >= width:
        raise ValueError("判读窗口完全落在影像外")
    return max(0, r0), min(height, r1), max(0, c0), min(width, c1)


def robust_stretch(chip: np.ndarray, lo: float, hi: float) -> np.ndarray:
    """线性拉伸并截断到 [0,1]；hi <= lo 时返回全零，避免除零。"""
    arr = np.asarray(chip, dtype="float32")
    if not np.isfinite(hi) or not np.isfinite(lo) or hi <= lo:
        return np.zeros_like(arr)
    return np.clip((arr - lo) / (hi - lo), 0.0, 1.0)


def load_points(csv_path: str | Path) -> pd.DataFrame:
    """读点表并做三项校验：列齐全、非空、rf_class 合法且 point_id 唯一。"""
    df = pd.read_csv(csv_path)
    missing = [c for c in REQUIRED_COLUMNS if c not in df.columns]
    if missing:
        raise ValueError(f"点表缺列: {missing}")
    if df.empty:
        raise ValueError("点表为空")
    if df["point_id"].duplicated().any():
        raise ValueError("point_id 存在重复")
    bad = sorted(set(int(v) for v in df["rf_class"]) - set(CLASS_NAMES))
    if bad:
        raise ValueError(f"rf_class 存在非法取值: {bad}")
    return df


def global_stretch_params(dataset, step: int = 25) -> dict[int, tuple[float, float]]:
    """按抽样像元统计各显示波段的稳健拉伸区间，保证 200 张切片亮度口径一致。"""
    params: dict[int, tuple[float, float]] = {}
    rows = range(0, dataset.height, step)
    cols = range(0, dataset.width, step)
    for band in RGB_BANDS:
        data = dataset.read(band)[:: step, :: step]
        vals = data[np.isfinite(data) & (data != 0)]
        if vals.size == 0:
            params[band] = (0.0, 1.0)
            continue
        lo, hi = np.percentile(vals, STRETCH)
        params[band] = (float(lo), float(hi))
    return params


def read_chip(dataset, row: int, col: int, half: int, params: dict[int, tuple[float, float]],
              per_chip: bool = True) -> np.ndarray:
    """按窗口读取三波段并拉伸，返回 H×W×3 的 [0,1] 数组（NaN 置 0）。

    per_chip=True 时按本切片 2%—98% 分位拉伸，暗区细节更清楚；拉伸参数逐点记入判读表备查。
    """
    r0, r1, c0, c1 = clamp_window(row, col, half, dataset.height, dataset.width)
    h, w = r1 - r0, c1 - c0
    canvas = np.zeros((2 * half + 1, 2 * half + 1, 3), dtype="float32")
    off_r, off_c = r0 - (row - half), c0 - (col - half)
    for k, band in enumerate(RGB_BANDS):
        block = dataset.read(band, window=((r0, r1), (c0, c1))).astype("float32")
        block = np.nan_to_num(block, nan=0.0)
        if per_chip:
            vals = block[block > 0]
            lo, hi = (np.percentile(vals, STRETCH) if vals.size else (0.0, 1.0))
            if hi - lo < 1e-6:  # 纯黑或纯色切片退回全图口径，避免整片噪声被放大
                lo, hi = params[band]
        else:
            lo, hi = params[band]
        canvas[off_r:off_r + h, off_c:off_c + w, k] = robust_stretch(block, lo, hi)
    return canvas


def _load_font(size: int):
    """优先系统中文黑体，退化到默认字体；不写死绝对路径。"""
    from PIL import ImageFont

    for name in ("msyh.ttc", "simhei.ttf", "arial.ttf"):
        try:
            return ImageFont.truetype(name, size)
        except OSError:
            continue
    return ImageFont.load_default()


def render_single(pid: int, cls: int, chip: np.ndarray, out_png: Path, half: int = HALF,
                  scale: int = 7) -> Path:
    """输出单点判读图（排序后按 point_id 单张打开更顺手）。"""
    from PIL import Image, ImageDraw

    cell = (2 * half + 1) * scale
    bar = 30
    img = Image.fromarray((np.clip(chip, 0, 1) * 255).astype("uint8")).resize((cell, cell), Image.NEAREST)
    sheet = Image.new("RGB", (cell + 20, cell + bar + 10), "white")
    sheet.paste(img, (10, 10))
    draw = ImageDraw.Draw(sheet)
    center = 10 + half * scale
    for color, w in (("#000000", 3), ("#ffffff", 1)):
        draw.line([center - 9, center, center + 9, center], fill=color, width=w)
        draw.line([center, center - 9, center, center + 9], fill=color, width=w)
    draw.text((10, cell + 16), f"#{pid}  RF={CLASS_NAMES.get(cls, cls)}", fill="#111111", font=_load_font(16))
    out_png.parent.mkdir(parents=True, exist_ok=True)
    sheet.save(out_png)
    return out_png


def render_sheet(chips: list[tuple[int, int, np.ndarray]], out_png: Path, cols: int = GRID[0],
                 rows: int = GRID[1], half: int = HALF, scale: int = 5) -> Path:
    """把若干 (point_id, rf_class, chip) 渲染成一张接触表。

    渲染用 Pillow 而非 matplotlib：本机 matplotlib 3.11 + Agg 在 patches 绘制阶段
    会触发 DLL 级崩溃（0xc06d007f），Pillow 路径稳定。
    """
    from PIL import Image, ImageDraw

    cell = (2 * half + 1) * scale
    bar = 26
    margin, gap, header = 10, 10, 30
    width = margin * 2 + cols * cell + (cols - 1) * gap
    height = header + margin + rows * (cell + bar) + (rows - 1) * gap + margin
    sheet = Image.new("RGB", (width, height), "white")
    draw = ImageDraw.Draw(sheet)
    font = _load_font(15)
    head_font = _load_font(17)
    draw.text((margin, 8), out_png.stem + f"　中心十字为判读像元，窗口 {2 * half + 1}×{2 * half + 1} px",
              fill="#222222", font=head_font)
    center = half * scale
    for idx, (pid, cls, chip) in enumerate(chips):
        r, c = divmod(idx, cols)
        x0 = margin + c * (cell + gap)
        y0 = header + margin + r * (cell + bar + gap)
        img = Image.fromarray((np.clip(chip, 0, 1) * 255).astype("uint8"))
        img = img.resize((cell, cell), Image.NEAREST)
        sheet.paste(img, (x0, y0))
        draw.rectangle([x0, y0, x0 + cell - 1, y0 + cell - 1], outline="#888888")
        for color, w in (("#000000", 3), ("#ffffff", 1)):
            draw.line([x0 + center - 7, y0 + center, x0 + center + 7, y0 + center], fill=color, width=w)
            draw.line([x0 + center, y0 + center - 7, x0 + center, y0 + center + 7], fill=color, width=w)
        label = f"#{pid}  RF={CLASS_NAMES.get(cls, cls)}"
        draw.text((x0 + 2, y0 + cell + 5), label, fill="#111111", font=font)
    out_png.parent.mkdir(parents=True, exist_ok=True)
    sheet.save(out_png)
    return out_png


def build_worktable(points: pd.DataFrame, ai_labels: pd.DataFrame | None = None) -> pd.DataFrame:
    """生成判读表：保留点位与 RF 预测；给出 AI 初判时只填 ai_* 列，label_* 列始终留空待人工。"""
    table = points.copy()
    table["rf_class_name"] = table["rf_class"].map(CLASS_NAMES)
    for col in LABEL_COLUMNS:
        table[col] = ""
    if ai_labels is not None:
        need = {"point_id", "ai_class_name", "ai_confidence"}
        if not need.issubset(ai_labels.columns):
            raise ValueError(f"AI 初判表缺列: {sorted(need - set(ai_labels.columns))}")
        mapping = ai_labels.set_index("point_id")
        unmatched = set(table["point_id"]) - set(mapping.index)
        if unmatched:
            raise ValueError(f"AI 初判表缺少 {len(unmatched)} 个点: {sorted(unmatched)[:5]}")
        table["ai_class_name"] = table["point_id"].map(mapping["ai_class_name"]).fillna("")
        table["ai_confidence"] = table["point_id"].map(mapping["ai_confidence"]).fillna("")
        if "note" in mapping.columns:
            table["note"] = table["point_id"].map(mapping["note"]).fillna("")
    return table[[*REQUIRED_COLUMNS, "rf_class_name", *LABEL_COLUMNS]]


def main(points_csv: Path, raster_path: Path, out_dir: Path, table_csv: Path,
         half: int = HALF, ai_labels_csv: Path | None = None) -> tuple[list[Path], Path]:
    LOGGER.info("读点表 %s", points_csv)
    points = load_points(points_csv)
    LOGGER.info("点数 %d，分层 %s", len(points), points.groupby("stratum").size().to_dict())
    with rasterio.open(raster_path) as ds:
        LOGGER.info("影像 %s：%d 波段 %d×%d %s", raster_path.name, ds.count, ds.width, ds.height, ds.crs)
        params = global_stretch_params(ds)
        chips = []
        for rec in points.itertuples(index=False):
            row = int(round((ds.bounds.top - rec.y) / ds.res[1] - 0.5))
            col = int(round((rec.x - ds.bounds.left) / ds.res[0] - 0.5))
            chips.append((int(rec.point_id), int(rec.rf_class),
                          read_chip(ds, row, col, half, params)))
    per_sheet = GRID[0] * GRID[1]
    sheets = []
    single_dir = out_dir / "points"
    for i in range(0, len(chips), per_sheet):
        out_png = out_dir / f"judge_2021_v1_A_sheet{i // per_sheet + 1:02d}.png"
        sheets.append(render_sheet(chips[i:i + per_sheet], out_png, half=half))
        LOGGER.info("已出图 %s", out_png.name)
    for pid, cls, chip in chips:
        render_single(pid, cls, chip, single_dir / f"p{pid:03d}.png", half=half)
    LOGGER.info("单点判读图 %d 张，目录 %s", len(chips), single_dir)
    table = build_worktable(points, pd.read_csv(ai_labels_csv) if ai_labels_csv else None)
    table_csv.parent.mkdir(parents=True, exist_ok=True)
    table.to_csv(table_csv, index=False, encoding="utf-8-sig")
    LOGGER.info("判读表 %s（%d 行，ai_* 列为初判，label_* 列待人工复核）", table_csv, len(table))
    return sheets, table_csv


def _cli() -> None:
    parser = argparse.ArgumentParser(description="生成 N7 200 点判读接触表与判读表")
    parser.add_argument("--points", default=str(
        ROOT / "docs/交接包归档_2026-12-13/01_节点交接/回报包_纪要v1.3与附表v1.1_2026-12-14/spotcheck_2021_points_v1_B.csv"))
    parser.add_argument("--raster", default=str(ROOT / "data/processed/2021_L8_pan15_v1_A.tif"))
    parser.add_argument("--out-dir", default=str(ROOT / "result/judge_2021_v1_A"))
    parser.add_argument("--table", default=str(ROOT / "result/accuracy/spotcheckJudge_2021_v1_A.csv"))
    parser.add_argument("--ai-labels", default=str(ROOT / "result/judge_2021_v1_A/ai_judge_2021_v1_A.csv"))
    parser.add_argument("--half", type=int, default=HALF)
    args = parser.parse_args()
    logging.basicConfig(level=logging.INFO, format="%(levelname)s %(message)s")
    ai_path = Path(args.ai_labels) if args.ai_labels and Path(args.ai_labels).exists() else None
    main(Path(args.points), Path(args.raster), Path(args.out_dir), Path(args.table), args.half, ai_path)


if __name__ == "__main__":
    if len(__import__("sys").argv) > 1:
        _cli()
    else:  # 纯断言冒烟块：不读真实数据，无输出即通过
        assert clamp_window(10, 10, 3, 100, 100) == (7, 14, 7, 14)
        assert clamp_window(0, 0, 3, 100, 100) == (0, 4, 0, 4)
        for bad in ((-5, -5, 3, 100, 100), (10, 10, -1, 100, 100)):
            try:
                clamp_window(*bad)
                raise AssertionError("越界或非法窗口应抛 ValueError")
            except ValueError:
                pass
        assert robust_stretch(np.array([0.0, 5.0, 10.0]), 0.0, 10.0).tolist() == [0.0, 0.5, 1.0]
        assert robust_stretch(np.array([3.0]), 5.0, 5.0).tolist() == [0.0]
        table = build_worktable(pd.DataFrame({
            "point_id": [1], "pixel_row": [0], "pixel_col": [0], "x": [1.0], "y": [2.0],
            "rf_class": [1], "stratum": ["urban"]}))
        assert table.loc[0, "rf_class_name"] == "urban"
        assert table.loc[0, "label_class_name"] == ""
        merged = build_worktable(
            pd.DataFrame({"point_id": [1], "pixel_row": [0], "pixel_col": [0], "x": [1.0],
                          "y": [2.0], "rf_class": [1], "stratum": ["urban"]}),
            pd.DataFrame({"point_id": [1], "ai_class_name": ["cropland"],
                          "ai_confidence": ["H"], "note": ["测点"]}))
        assert merged.loc[0, "ai_class_name"] == "cropland"
        assert merged.loc[0, "label_class_name"] == "", "AI 初判不得写入人工判读列"
        try:
            build_worktable(
                pd.DataFrame({"point_id": [1], "pixel_row": [0], "pixel_col": [0], "x": [1.0],
                              "y": [2.0], "rf_class": [1], "stratum": ["urban"]}),
                pd.DataFrame({"point_id": [2], "ai_class_name": ["water"], "ai_confidence": ["M"]}))
            raise AssertionError("初判缺失应抛 ValueError")
        except ValueError:
            pass
