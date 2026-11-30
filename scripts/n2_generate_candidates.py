# scripts/n2_generate_candidates.py
# ============================================================
# N2-S1 · 两期候选采样点生成（本地执行，无需网络）
#
# 用法：
#   python scripts/n2_generate_candidates.py            # 两期各 3000 候选点
#   python scripts/n2_generate_candidates.py --n 4000   # 加大候选池
#
# 输入（只读，不得改动）：
#   data/feature/{period}_featureStack_v1_A.tif  —— 14 维特征堆栈，nodata=-9999 共掩膜
#   data/raw/longquanyi_boundary_v1.shp          —— 区界 v1
# 输出（写入 data/sample/）：
#   candidates/{period}/candidates_{period}_v1_B.shp / .csv —— 候选点（无标签），供 S2 WorldCover 预标签
#   字段：cand_id, pixel_row, pixel_col, x_32648, y_32648
#
# 口径：最小间距 ≥2 像元（1992 期 60 m / 2021 期 30 m），seed=42；
#       候选池按 4 类 ×120 配额 ×1.3 冗余 ≈ 624 的约 5 倍生成，
#       防止 WorldCover 预标签后城镇/水域等少数类候选不足。
# ============================================================
import argparse
import logging
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))

import geopandas as gpd  # noqa: E402

from src.sample.paths import candidates_stem, sample_root  # noqa: E402
from src.sample.sampling import (  # noqa: E402
    MIN_DISTANCE,
    PERIODS,
    generate_candidates,
    load_feature_mask,
)

LOG_DIR = Path("log")
DEFAULT_OUT_DIR = Path("data/sample")


def main() -> None:
    parser = argparse.ArgumentParser(description="N2-S1 两期候选采样点生成")
    parser.add_argument("--n", type=int, default=3000, help="每期候选点目标数量")
    parser.add_argument("--out-dir", default=str(DEFAULT_OUT_DIR),
                        help="样本根目录；候选点写入其 candidates/<期次>/。"
                             "演示时指向副本目录，避免覆盖定稿成品")
    args = parser.parse_args()

    sample_dir = sample_root(args.out_dir)
    LOG_DIR.mkdir(exist_ok=True)
    sample_dir.mkdir(parents=True, exist_ok=True)
    logging.basicConfig(
        level=logging.INFO,
        format="%(asctime)s %(levelname)s %(message)s",
        handlers=[
            logging.FileHandler(LOG_DIR / "n2_candidates_v1_B.log", encoding="utf-8"),
            logging.StreamHandler(),
        ],
    )
    log = logging.getLogger("n2_candidates")

    boundary = Path("data/raw/longquanyi_boundary_v1.shp")
    assert boundary.exists(), f"区界缺失：{boundary}"

    for period in PERIODS:
        tif = Path(f"data/feature/{period}_featureStack_v1_A.tif")
        assert tif.exists(), f"特征堆栈缺失：{tif}"

        mask, transform, crs = load_feature_mask(tif, boundary)
        log.info("[%s] 掩膜 %s，有效像元 %d（%.2f%%），分辨率 %.0f m",
                 period, mask.shape, mask.sum(), mask.mean() * 100, abs(transform.a))

        cand = generate_candidates(
            mask, transform, n_candidates=args.n,
            min_distance=MIN_DISTANCE[period],  # ≥2 像元
        )
        cand.insert(0, "cand_id", [f"{period}_{i + 1:05d}" for i in range(len(cand))])
        log.info("[%s] 候选点 %d 个（目标 %d，最小间距 %.0f m）",
                 period, len(cand), args.n, MIN_DISTANCE[period])

        stem = candidates_stem(sample_dir, period)
        stem.parent.mkdir(parents=True, exist_ok=True)
        cand.to_file(f"{stem}.shp", encoding="utf-8")
        cand.drop(columns=cand.geometry.name).to_csv(
            f"{stem}.csv", index=False, encoding="utf-8")
        log.info("[%s] 已写出 %s.shp / .csv", period, stem)

        # 自检：点全部落在有效掩膜内、坐标系正确
        assert mask[cand["pixel_row"].to_numpy(), cand["pixel_col"].to_numpy()].all()
        assert cand.crs.to_epsg() == 32648
        assert isinstance(cand, gpd.GeoDataFrame)

    log.info("两期候选点生成完成。下一步：S2 运行 scripts/n2_gee_prelabel.py（需开 VPN）")


if __name__ == "__main__":
    main()
