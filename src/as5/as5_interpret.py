"""A-S5 1992 过渡带抽样框判读辅助模块。

职责：
- 读取成员B 的 A-S5 抽样框（80 点）并校验字段与坐标；
- 从 1992 期 Landsat 5 SR 影像提取逐点 6 波段光谱、NDVI/NDBI/MNDWI/NDWI、
  3x3 与 5x5 邻域统计，以及 14 维堆栈的 GLCM 纹理；
- 为每个点输出 15x15 假彩色特写与 31x31 SWIR 合成上下文切片；
- 生成 9 张 3x3 拼图，供成员A 逐点目视判读。

本模块只产出判读证据，不预设真值标签，不读取 CNN/ViT 预测列，避免判读偏倚。

运行冒烟：python -m src.as5.as5_interpret
"""

from __future__ import annotations

import logging
import math
from pathlib import Path

import numpy as np
import pandas as pd
import rasterio
from PIL import Image, ImageDraw, ImageFont

ROOT = Path(__file__).resolve().parents[2]
SR_PATH = ROOT / "data" / "processed" / "1992_L5_sr_v1_A.tif"
STACK_PATH = ROOT / "data" / "feature" / "1992_featureStack_v1_A.tif"
FRAME_PATH = ROOT / "result" / "as5" / "input" / "as5_sampling_frame_1992_v1_B.csv"
SAMPLE_PATH = ROOT / "data" / "sample" / "samples_1992_v1_B.csv"
OUT_DIR = ROOT / "result" / "as5"
CHIP_DIR = OUT_DIR / "chips"
WORKTABLE_PATH = OUT_DIR / "as5_worktable_1992_v1_A.csv"

SR_BANDS = ("BLUE", "GREEN", "RED", "NIR", "SWIR1", "SWIR2")
STACK_BANDS = (
    "BLUE", "GREEN", "RED", "NIR", "SWIR1", "SWIR2",
    "NDVI", "NDWI", "NDBI", "MNDWI",
    "GLCM_CON", "GLCM_ENT", "GLCM_HOM", "GLCM_VAR",
)
GLCM_NAMES = ("GLCM_CON", "GLCM_ENT", "GLCM_HOM", "GLCM_VAR")
REQUIRED_FRAME_COLUMNS = (
    "sample_id", "stratum", "pixel_row", "pixel_col",
    "x_32648", "y_32648",
)
VALID_STRATA = ("urban", "cropland", "other")
SUPPLEMENT_ID = "1992_0360"
CHIP_RADIUS = 7
CONTEXT_RADIUS = 30
CHIP_SIZE = 240
CROSS_LENGTH = 22


def _load_font(size: int) -> ImageFont.ImageFont:
    """优先使用系统无衬线字体，失败时退回 PIL 默认字体。"""
    for name in ("arial.ttf", "segoeui.ttf", "DejaVuSans.ttf"):
        try:
            return ImageFont.truetype(name, size)
        except OSError:
            continue
    return ImageFont.load_default()


_FONT_TITLE = _load_font(13)
_FONT_SMALL = _load_font(11)


def load_frame(path: str | Path = FRAME_PATH) -> pd.DataFrame:
    """读取抽样框并做字段、分层、坐标与重复编号校验。"""
    path = Path(path)
    if not path.exists():
        raise FileNotFoundError(f"抽样框不存在: {path}")
    frame = pd.read_csv(path, encoding="utf-8-sig")
    missing = [name for name in REQUIRED_FRAME_COLUMNS if name not in frame.columns]
    if missing:
        raise ValueError(f"抽样框缺少字段: {missing}")
    if frame.empty:
        raise ValueError("抽样框为空")
    if frame["sample_id"].duplicated().any():
        raise ValueError("抽样框 sample_id 重复")
    bad_strata = sorted(set(frame["stratum"]) - set(VALID_STRATA))
    if bad_strata:
        raise ValueError(f"分层非法: {bad_strata}")
    for col in ("pixel_row", "pixel_col"):
        values = pd.to_numeric(frame[col], errors="coerce")
        if values.isna().any() or not np.equal(np.mod(values, 1), 0).all():
            raise ValueError(f"{col} 必须为整数")
        frame[col] = values.astype(np.int64)
    for col in ("x_32648", "y_32648"):
        frame[col] = pd.to_numeric(frame[col], errors="coerce").astype(float)
        if not np.isfinite(frame[col]).all():
            raise ValueError(f"{col} 存在非有限值")
    return frame


def load_supplement(path: str | Path = SAMPLE_PATH) -> pd.DataFrame:
    """读取 1992_0360（AI 辅助标签点）作为附加复核点。"""
    path = Path(path)
    if not path.exists():
        raise FileNotFoundError(f"样本文件不存在: {path}")
    samples = pd.read_csv(path)
    row = samples.loc[samples["point_id"].astype(str) == SUPPLEMENT_ID]
    if row.empty:
        raise ValueError(f"样本中未找到 {SUPPLEMENT_ID}")
    row = row.iloc[[0]].copy()
    row["sample_id"] = SUPPLEMENT_ID
    row["stratum"] = "supplement"
    return row[["sample_id", "stratum", "pixel_row", "pixel_col", "x_32648", "y_32648", "class_code", "split"]]


def safe_index(a: np.ndarray, b: np.ndarray) -> np.ndarray:
    """计算归一化指数，分母接近零时返回 NaN。"""
    denom = a + b
    out = np.full_like(a, np.nan, dtype=np.float64)
    valid = np.abs(denom) > 1e-6
    out[valid] = (a[valid] - b[valid]) / denom[valid]
    return out


def point_evidence(sr: np.ndarray, row: int, col: int) -> dict:
    """提取单点光谱、指数与 3x3/5x5 邻域统计。"""
    height, width = sr.shape[1], sr.shape[2]
    if not (0 <= row < height and 0 <= col < width):
        raise IndexError(f"像元越界: row={row}, col={col}")
    spectrum = sr[:, row, col].astype(np.float64)
    if not np.isfinite(spectrum).all() or (spectrum == -9999).any():
        raise ValueError(f"像元为 NoData: row={row}, col={col}")

    def window_stats(radius: int) -> dict:
        r0, r1 = max(0, row - radius), min(height, row + radius + 1)
        c0, c1 = max(0, col - radius), min(width, col + radius + 1)
        block = sr[:, r0:r1, c0:c1].astype(np.float64)
        if (block == -9999).any() or not np.isfinite(block).all():
            raise ValueError(f"邻域含 NoData: row={row}, col={col}, radius={radius}")
        ndvi = safe_index(block[3], block[2])
        ndbi = safe_index(block[4], block[3])
        red = block[2]
        return {
            f"n{radius * 2 + 1}_ndvi_mean": float(np.nanmean(ndvi)),
            f"n{radius * 2 + 1}_ndvi_std": float(np.nanstd(ndvi)),
            f"n{radius * 2 + 1}_ndbi_mean": float(np.nanmean(ndbi)),
            f"n{radius * 2 + 1}_ndbi_std": float(np.nanstd(ndbi)),
            f"n{radius * 2 + 1}_red_std": float(np.nanstd(red)),
        }

    blue, green, red, nir, swir1, swir2 = spectrum
    evidence = {
        "BLUE": blue, "GREEN": green, "RED": red,
        "NIR": nir, "SWIR1": swir1, "SWIR2": swir2,
        "NDVI": float(safe_index(np.array([nir]), np.array([red]))[0]),
        "NDBI": float(safe_index(np.array([swir1]), np.array([nir]))[0]),
        "MNDWI": float(safe_index(np.array([green]), np.array([swir1]))[0]),
        "NDWI": float(safe_index(np.array([green]), np.array([nir]))[0]),
        "bright": float(spectrum.mean()),
    }
    evidence.update(window_stats(1))
    evidence.update(window_stats(2))
    return evidence


def global_stretch(sr: np.ndarray) -> np.ndarray:
    """按波段 2%—98% 分位计算固定拉伸区间，保证拼图色调一致。"""
    stretch = np.zeros((sr.shape[0], 2), dtype=np.float64)
    for band in range(sr.shape[0]):
        values = sr[band][sr[band] != -9999]
        values = values[np.isfinite(values)]
        if values.size == 0:
            raise ValueError(f"波段 {band} 无有效像元")
        stretch[band] = np.percentile(values, [2, 98])
    return stretch


def scale_band(band: np.ndarray, limits: np.ndarray) -> np.ndarray:
    """将单波段线性拉伸到 0—1，无效值置黑。"""
    lo, hi = limits
    if hi <= lo:
        return np.zeros_like(band, dtype=np.float64)
    scaled = (band.astype(np.float64) - lo) / (hi - lo)
    scaled[~np.isfinite(scaled)] = 0.0
    return np.clip(scaled, 0, 1)


def _to_uint8(block: np.ndarray, stretch: np.ndarray, order: tuple[int, int, int]) -> np.ndarray:
    """按固定拉伸把三波段块转为 uint8 彩色图。"""
    channels = [
        np.round(scale_band(block[order[i]], stretch[order[i]]) * 255).astype(np.uint8)
        for i in range(3)
    ]
    return np.dstack(channels)


def render_chip(
    sr: np.ndarray,
    stretch: np.ndarray,
    row: int,
    col: int,
    title: str,
    subtitle: str,
    out_path: Path,
) -> None:
    """输出单点双面板切片：15x15 假彩色特写 + 31x31 SWIR 上下文。"""
    height, width = sr.shape[1], sr.shape[2]
    panels = []
    for radius, order in ((CHIP_RADIUS, (3, 2, 1)), (CONTEXT_RADIUS, (4, 3, 2))):
        r0, r1 = max(0, row - radius), min(height, row + radius + 1)
        c0, c1 = max(0, col - radius), min(width, col + radius + 1)
        block = sr[:, r0:r1, c0:c1]
        rgb = _to_uint8(block, stretch, order)
        panel = Image.fromarray(rgb, mode="RGB").resize(
            (CHIP_SIZE, CHIP_SIZE), resample=Image.Resampling.NEAREST
        )
        scale = CHIP_SIZE / (radius * 2 + 1)
        center_x = (col - c0 + 0.5) * scale
        center_y = (row - r0 + 0.5) * scale
        draw = ImageDraw.Draw(panel)
        for delta in (-CROSS_LENGTH, CROSS_LENGTH):
            draw.line((center_x, center_y + delta, center_x, center_y - delta), fill="black", width=3)
            draw.line((center_x + delta, center_y, center_x - delta, center_y), fill="black", width=3)
            draw.line((center_x, center_y + delta * 0.7, center_x, center_y - delta * 0.7), fill="white", width=1)
            draw.line((center_x + delta * 0.7, center_y, center_x - delta * 0.7, center_y), fill="white", width=1)
        half = scale * 1.5
        draw.rectangle(
            (center_x - half, center_y - half, center_x + half, center_y + half),
            outline="yellow", width=2,
        )
        label = "FCC 15x15 (450 m)" if radius == CHIP_RADIUS else "SWIR 61x61 (1.8 km)"
        panels.append((panel, label))

    canvas = Image.new("RGB", (CHIP_SIZE * 2 + 18, CHIP_SIZE + 52), "white")
    draw = ImageDraw.Draw(canvas)
    draw.text((6, 4), title, fill="black", font=_FONT_TITLE)
    draw.text((6, 20), subtitle, fill="black", font=_FONT_SMALL)
    for index, (panel, label) in enumerate(panels):
        x = 6 + index * (CHIP_SIZE + 6)
        canvas.paste(panel, (x, 36))
        draw.text((x + 4, 38), label, fill="yellow", font=_FONT_SMALL)
    canvas.save(out_path)


def build_worktable(
    frame: pd.DataFrame,
    supplement: pd.DataFrame,
    sr: np.ndarray,
    stack: np.ndarray,
) -> pd.DataFrame:
    """汇总逐点证据，不写入任何模型预测或真值标签。"""
    points = pd.concat([frame, supplement], ignore_index=True, sort=False)
    rows = []
    for _, point in points.iterrows():
        row = int(point["pixel_row"])
        col = int(point["pixel_col"])
        evidence = point_evidence(sr, row, col)
        glcm = stack[10:14, row, col].astype(np.float64)
        if (glcm == -9999).any():
            raise ValueError(f"GLCM 为 NoData: row={row}, col={col}")
        for name, value in zip(GLCM_NAMES, glcm):
            evidence[name] = float(value)
        evidence.update(
            {
                "sample_id": point["sample_id"],
                "stratum": point["stratum"],
                "pixel_row": row,
                "pixel_col": col,
                "x_32648": float(point["x_32648"]),
                "y_32648": float(point["y_32648"]),
            }
        )
        rows.append(evidence)
    table = pd.DataFrame(rows)
    front = ["sample_id", "stratum", "pixel_row", "pixel_col", "x_32648", "y_32648"]
    columns = front + [c for c in table.columns if c not in front]
    return table[columns]


def render_overview_tiles(
    sr: np.ndarray,
    stretch: np.ndarray,
    table: pd.DataFrame,
    scale: int = 2,
) -> list[Path]:
    """输出 2x2 分幅全貌图，叠加 80 点位置，供判读时参照地物格局。"""
    full = _to_uint8(sr, stretch, (4, 3, 2))
    image = Image.fromarray(full, mode="RGB").resize(
        (sr.shape[2] * scale, sr.shape[1] * scale),
        resample=Image.Resampling.NEAREST,
    )
    draw = ImageDraw.Draw(image)
    colors = {"urban": (255, 40, 40), "cropland": (255, 170, 0), "other": (60, 120, 255), "supplement": (0, 255, 255)}
    for _, row in table.iterrows():
        x = (float(row["pixel_col"]) + 0.5) * scale
        y = (float(row["pixel_row"]) + 0.5) * scale
        color = colors.get(str(row["stratum"]), (255, 255, 255))
        radius = 7
        draw.ellipse((x - radius, y - radius, x + radius, y + radius), outline="black", width=3)
        draw.ellipse((x - radius, y - radius, x + radius, y + radius), outline=color, width=2)
        label = str(row["sample_id"]).replace("as5_1992_", "")
        draw.text((x + 9, y - 7), label, fill="white", font=_FONT_SMALL, stroke_width=2, stroke_fill="black")

    width, height = image.size
    half_w, half_h = width // 2, height // 2
    margin = 60
    boxes = {
        "q1_nw": (0, 0, half_w + margin, half_h + margin),
        "q2_ne": (half_w - margin, 0, width, half_h + margin),
        "q3_sw": (0, half_h - margin, half_w + margin, height),
        "q4_se": (half_w - margin, half_h - margin, width, height),
    }
    paths = []
    for name, box in boxes.items():
        tile = image.crop(box)
        out_path = OUT_DIR / f"as5_overview_1992_v1_A_{name}.png"
        tile.save(out_path)
        paths.append(out_path)
    image.close()
    return paths


def build_contact_sheets(
    table: pd.DataFrame,
    sr: np.ndarray,
    stretch: np.ndarray,
    per_sheet: int = 9,
) -> list[Path]:
    """把单点切片拼成 3x3 拼图，便于逐页目视判读。"""
    chip_paths = []
    for _, row in table.iterrows():
        out_path = CHIP_DIR / f"{row['sample_id']}.png"
        subtitle = (
            f"NDVI={row['NDVI']:.3f} NDBI={row['NDBI']:.3f} MNDWI={row['MNDWI']:.3f} "
            f"3x3sd={row['n3_ndvi_std']:.3f}"
        )
        title = f"{row['sample_id']}  {row['stratum']}  r{int(row['pixel_row'])} c{int(row['pixel_col'])}"
        render_chip(
            sr, stretch,
            int(row["pixel_row"]), int(row["pixel_col"]),
            title, subtitle, out_path,
        )
        chip_paths.append(out_path)

    sheets = []
    columns, rows_per_sheet = 3, math.ceil(per_sheet / 3)
    for start in range(0, len(chip_paths), per_sheet):
        batch = chip_paths[start:start + per_sheet]
        images = [Image.open(path).convert("RGB") for path in batch]
        cell_w = max(image.width for image in images)
        cell_h = max(image.height for image in images)
        sheet = Image.new(
            "RGB",
            (columns * cell_w + (columns + 1) * 8,
             rows_per_sheet * cell_h + (rows_per_sheet + 1) * 8 + 28),
            "white",
        )
        draw = ImageDraw.Draw(sheet)
        sheet_index = start // per_sheet + 1
        draw.text(
            (8, 8),
            f"A-S5 1992 interpretation contact sheet {sheet_index}",
            fill="black", font=_FONT_TITLE,
        )
        for index, image in enumerate(images):
            grid_row, grid_col = divmod(index, columns)
            x = 8 + grid_col * (cell_w + 8)
            y = 36 + grid_row * (cell_h + 8)
            sheet.paste(image, (x, y))
        out_path = OUT_DIR / f"as5_contact_1992_v1_A_p{sheet_index}.png"
        sheet.save(out_path)
        sheets.append(out_path)
        for image in images:
            image.close()
    return sheets


def main() -> None:
    """生成证据表、单点切片与拼图，并用断言校验产物。"""
    logging.basicConfig(level=logging.INFO, format="%(levelname)s %(message)s")
    OUT_DIR.mkdir(parents=True, exist_ok=True)
    CHIP_DIR.mkdir(parents=True, exist_ok=True)

    frame = load_frame()
    supplement = load_supplement()

    with rasterio.open(SR_PATH) as sr_ds:
        sr = sr_ds.read().astype(np.float64)
        if sr_ds.count != 6 or sr_ds.crs.to_epsg() != 32648:
            raise ValueError(f"1992 SR 影像元数据异常: count={sr_ds.count}, crs={sr_ds.crs}")
        if sr_ds.nodata is not None:
            sr[sr == sr_ds.nodata] = -9999
        transform = sr_ds.transform
        bounds = sr_ds.bounds

    with rasterio.open(STACK_PATH) as stack_ds:
        stack = stack_ds.read().astype(np.float64)
        if stack_ds.count != 14 or tuple(stack_ds.descriptions) != STACK_BANDS:
            raise ValueError("特征堆栈波段数与顺序不符合约定")
        if stack_ds.width != sr.shape[2] or stack_ds.height != sr.shape[1]:
            raise ValueError("特征堆栈与 1992 SR 影像尺寸不一致")

    for _, point in pd.concat([frame, supplement], ignore_index=True).iterrows():
        row, col = int(point["pixel_row"]), int(point["pixel_col"])
        if not (0 <= row < sr.shape[1] and 0 <= col < sr.shape[2]):
            raise ValueError(f"点越界: {point['sample_id']} ({row}, {col})")
        expected_x, expected_y = transform * (col + 0.5, row + 0.5)
        if abs(expected_x - float(point["x_32648"])) > 1e-3 or abs(expected_y - float(point["y_32648"])) > 1e-3:
            raise ValueError(f"点坐标与像元中心不一致: {point['sample_id']}")
        if not (bounds.left <= expected_x <= bounds.right and bounds.bottom <= expected_y <= bounds.top):
            raise ValueError(f"点坐标越界: {point['sample_id']}")

    table = build_worktable(frame, supplement, sr, stack)
    if len(table) != len(frame) + len(supplement):
        raise ValueError("证据表行数与输入不一致")
    if table[["NDVI", "NDBI", "MNDWI"]].isna().any().any():
        raise ValueError("证据表存在空指数")

    stretch = global_stretch(sr)
    sheets = build_contact_sheets(table, sr, stretch)
    overviews = render_overview_tiles(sr, stretch, table)

    if WORKTABLE_PATH.exists():
        WORKTABLE_PATH.unlink()
    table.to_csv(WORKTABLE_PATH, index=False, encoding="utf-8")
    if not WORKTABLE_PATH.exists() or WORKTABLE_PATH.stat().st_size == 0:
        raise AssertionError("证据表未成功写出")
    if len(sheets) < 1 or not all(path.exists() for path in sheets):
        raise AssertionError("拼图未成功写出")
    if len(overviews) != 4 or not all(path.exists() for path in overviews):
        raise AssertionError("分幅全貌图未成功写出")
    assert table["sample_id"].is_unique
    logging.info(
        "证据表 %s 行；单点切片 %s 张；拼图 %s 张；分幅图 %s 张",
        len(table), len(table), len(sheets), len(overviews),
    )


if __name__ == "__main__":
    main()
