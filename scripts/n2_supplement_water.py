# scripts/n2_supplement_water.py
# ============================================================
# N2-S1 补采样 · 水域定向补点（本地执行，无需网络）
#
# 背景（2026-11-23）：两期随机候选点各约 3000 个，落在水域的仅 33 / 40 个，
# 远低于每类 156 的候选目标（配额 120 × 冗余 1.3）。水域在龙泉驿面积占比约 1%，
# 靠加大随机池补点会浪费大量非水域判读量，故改为定向补点。
#
# 方法：用特征堆栈自带的 MNDWI（第 10 波段）> 0 作为水域像元掩膜，
#       在掩膜内随机生成候选点，并与已有点做最小间距避让（≥2 像元）。
#
# 用法：
#   python scripts/n2_supplement_water.py                 # 两期各补 240 个水域候选
#   python scripts/n2_supplement_water.py --n 300         # 指定补点数量
#
# 输出：追加写回 data/sample/candidates/{period}/candidates_{period}_v1_B.{shp,csv}
#       补点后需重跑 n2_gee_prelabel.py --period {1992,2021} 刷新判读工作表。
# ============================================================
import argparse
import logging
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))

import numpy as np  # noqa: E402
import pandas as pd  # noqa: E402
import geopandas as gpd  # noqa: E402
import rasterio  # noqa: E402
from rasterio.features import geometry_mask  # noqa: E402

from src.sample.paths import candidates_stem, sample_root  # noqa: E402
from src.sample.sampling import (  # noqa: E402
    MIN_DISTANCE,
    PERIODS,
    generate_candidates,
    stack_valid_mask,
)

LOG_DIR = Path("log")
DEFAULT_OUT_DIR = Path("data/sample")
BOUNDARY = Path("data/raw/longquanyi_boundary_v1.shp")


def build_water_mask(tif: Path, boundary: Path,
                     threshold: float = 0.0):
    """
    构建水域掩膜 = 14 波段有效掩膜 ∩ 区界 ∩ (MNDWI > threshold)。

    波段名优先取 GeoTIFF 内写好的描述（readme_s3 §三），
    没有 MNDWI 时退回 NDWI，再退回第 10 波段（约定 4.2 顺序）。

    Returns:
        (water_mask, transform, band_name)
    """
    with rasterio.open(tif) as src:
        stack = src.read()
        transform, crs = src.transform, src.crs
        descs = [(d or "").upper() for d in src.descriptions]

    base = stack_valid_mask(stack)
    if "MNDWI" in descs:
        band_name = "MNDWI"
        band = stack[descs.index("MNDWI")]
    elif "NDWI" in descs:
        band_name = "NDWI"
        band = stack[descs.index("NDWI")]
    else:
        band_name = "BAND10(默认NDWI位)"
        band = stack[9]

    water = base & (band > threshold)

    bnd = gpd.read_file(boundary)
    if bnd.crs is not None and crs is not None and bnd.crs != crs:
        bnd = bnd.to_crs(crs)
    inside = geometry_mask(bnd.geometry, out_shape=water.shape,
                          transform=transform, invert=True)
    return water & inside, transform, band_name


def supplement(period: str, n_extra: int, sample_dir: Path) -> None:
    tif = Path(f"data/feature/{period}_featureStack_v1_A.tif")
    assert tif.exists(), f"特征堆栈缺失：{tif}"
    assert BOUNDARY.exists(), f"区界缺失：{BOUNDARY}"

    stem = candidates_stem(sample_dir, period)
    assert Path(f"{stem}.shp").exists(), (
        f"候选点缺失：{stem}.shp，先跑 n2_generate_candidates.py --out-dir {sample_dir}")
    old = gpd.read_file(f"{stem}.shp")

    water, transform, band_name = build_water_mask(tif, BOUNDARY)
    log.info("[%s] 水域掩膜（%s>0）像元 %d（占有效像元 %.2f%%）",
             period, band_name, water.sum(), water.sum() / max(1, int(water.size)) * 100)

    existing_xy = old[["x_32648", "y_32648"]].to_numpy()
    extra = generate_candidates(
        water, transform, n_candidates=n_extra,
        min_distance=MIN_DISTANCE[period], existing_xy=existing_xy,
    )
    if len(extra) < n_extra * 0.8:
        log.warning("[%s] 补点仅 %d 个（目标 %d）：水域像元稀疏或间距约束过紧",
                    period, len(extra), n_extra)

    start = len(old) + 1
    extra.insert(0, "cand_id",
                 [f"{period}_{i:05d}" for i in range(start, start + len(extra))])
    merged = gpd.GeoDataFrame(
        pd.concat([old, extra], ignore_index=True), crs=old.crs)
    merged = merged.sort_values("cand_id", kind="stable").reset_index(drop=True)

    merged.to_file(f"{stem}.shp", encoding="utf-8")
    merged.drop(columns=merged.geometry.name).to_csv(
        f"{stem}.csv", index=False, encoding="utf-8")

    log.info("[%s] 补点 %d 个 → 候选点总数 %d；已写回 %s.shp/.csv",
             period, len(extra), len(merged), stem)
    log.info("[%s] 下一步：重跑 n2_gee_prelabel.py --period %s 刷新判读工作表",
             period, period)


def main() -> None:
    parser = argparse.ArgumentParser(description="N2-S1 水域定向补点")
    parser.add_argument("--n", type=int, default=240, help="每期补点数量（默认 240）")
    parser.add_argument("--out-dir", default=str(DEFAULT_OUT_DIR),
                        help="样本根目录；读写其 candidates/<期次>/。"
                             "演示时指向副本目录，避免覆盖成品")
    args = parser.parse_args()

    global log
    sample_dir = sample_root(args.out_dir)
    LOG_DIR.mkdir(exist_ok=True)
    logging.basicConfig(
        level=logging.INFO,
        format="%(asctime)s %(levelname)s %(message)s",
        handlers=[
            logging.FileHandler(LOG_DIR / "n2_supplement_water_v1_B.log", encoding="utf-8"),
            logging.StreamHandler(),
        ],
    )
    log = logging.getLogger("n2_supplement")

    for period in PERIODS:
        supplement(period, args.n, sample_dir)


if __name__ == "__main__":
    main()
