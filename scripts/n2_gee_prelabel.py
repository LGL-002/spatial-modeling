# scripts/n2_gee_prelabel.py
# ============================================================
# N2-S2 · ESA WorldCover 辅助预标签（GEE 在线，须先开 VPN）
#
# 【运行前准备】
#   1. 打开 Clash Verge（代理已固定 127.0.0.1:7897）
#   2. PowerShell 设置进程代理（不入库）：
#        $env:HTTPS_PROXY = "http://127.0.0.1:7897"
#
# 【使用顺序】
#   第 1 步（人工核对数据集，AGENTS §六.6）：
#     python scripts/n2_gee_prelabel.py --inspect
#     → 对照打印结果与 GEE 数据目录页，核对下方 WC_DATASET / WC_BAND / WC_TO_CLASS
#       数据目录：https://developers.google.com/earth-engine/datasets/catalog/ESA_WorldCover_v200
#   第 2 步（打预标签 + 生成判读工作表）：
#     python scripts/n2_gee_prelabel.py --period 2021
#     python scripts/n2_gee_prelabel.py --period 1992
#
# 【两期口径差异（指导 §4 N2-S2）】
#   2021 期：WorldCover 预标签作为初始标签，final_label 预填，目视逐点确认/改判；
#   1992 期：无同期产品，wc_value 仅作空间分布引导，final_label 留空，全部人工目视定标签。
#
# 【输出】data/sample/review_{period}_v1_B.csv —— 判读工作表
#   列：cand_id, pixel_row, pixel_col, x_32648, y_32648,
#       wc_value(WorldCover 原始值), prelabel(映射类别 1-4，0=需人工),
#       final_label(判读定稿标签), note(改判原因，选填)
# ============================================================
import argparse
import sys
import urllib.request
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))

import pandas as pd  # noqa: E402

from src.gee.gee_init import init_ee  # noqa: E402
from src.sample.paths import (  # noqa: E402
    candidates_stem,
    review_path,
    sample_root,
    wc_raw_path,
)

# --- 需人工核对（AGENTS §六.6）：数据集 ID / 波段名 / 类别值映射 ---
WC_DATASET = "ESA/WorldCover/v200"   # 2021 期产品（v100 为 2020 期，勿混用）
WC_BAND = "Map"

# WorldCover 类别值 → 项目 class_code（1 城镇 / 2 植被 / 3 耕地 / 4 水域）
WC_TO_CLASS = {
    10: 2,   # Tree cover → 植被
    20: 2,   # Shrubland → 植被
    30: 2,   # Grassland → 植被
    40: 3,   # Cropland → 耕地
    50: 1,   # Built-up → 城镇用地
    60: 2,   # Bare / sparse vegetation → 植被（裸地目视时重点复核，可能应剔除）
    80: 4,   # Water bodies → 水域
    90: 4,   # Herbaceous wetland → 水域
}
WC_EXCLUDE = {70, 95, 100}  # 冰雪 / 红树林 / 苔藓地衣：研究区不出现；若出现 prelabel=0 必须人工

# 每类候选目标 = 配额 120 × 冗余 1.3（指导 §6 待确认④）
TARGET_PER_CLASS = 156

DEFAULT_OUT_DIR = Path("data/sample")


def worldcover_image(ee):
    """
    取 WorldCover 单幅影像。

    注意（2026-11-23 实测）：GEE 目录中 ESA/WorldCover/v200 是 ImageCollection
    （每个产品版本一幅），直接 ee.Image(...) 会报
    "Image.load: Asset 'ESA/WorldCover/v200' is not an Image"。
    官方示例写法即 ee.ImageCollection(...).first()。
    """
    return ee.ImageCollection(WC_DATASET).first()


def inspect_dataset() -> None:
    """打印 WorldCover 数据集信息，供人工核对（不修改任何文件）。"""
    ee = init_ee()
    coll = ee.ImageCollection(WC_DATASET)
    wc = worldcover_image(ee)

    print("=" * 60)
    print("WorldCover 数据集核对（请与 GEE 数据目录页逐项对照）")
    print("=" * 60)
    print(f"数据集 ID：{WC_DATASET}")
    print(f"产品类型：ImageCollection（实测确认，取 .first() 使用）")
    print(f"影像数量：{coll.size().getInfo()}")
    print(f"波段列表：{wc.bandNames().getInfo()}")
    print(f"投影信息：{wc.projection().getInfo()}")

    # 用 2021 候选点范围做值域抽查，确认类别值落在预期集合内
    df = pd.read_csv(candidates_stem(sample_root(), "2021").with_suffix(".csv"))
    region = ee.Geometry.Rectangle(
        [df["x_32648"].min(), df["y_32648"].min(),
         df["x_32648"].max(), df["y_32648"].max()],
        proj="EPSG:32648", geodesic=False,
    )
    stats = wc.select(WC_BAND).reduceRegion(
        reducer=ee.Reducer.minMax(), geometry=region,
        scale=100, bestEffort=True,
    ).getInfo()
    print(f"研究区值域抽查：{stats}")
    print("\n请核对：① ID 是否指向 2021 期产品；② 波段名是否为 Map；")
    print("③ 类别值映射表 WC_TO_CLASS 是否与数据目录的 Class Table 一致。")
    print("核对无误后再执行 --period 打预标签。")


def local_water_prior(period: str, df: pd.DataFrame,
                      threshold: float = 0.0) -> pd.Series:
    """
    用本地特征堆栈的 MNDWI 波段，在候选点像元上取水域先验（1=水域）。

    存在意义（2026-11-23 实测）：WorldCover 是 2021 年产品，对 1992 年水系不可靠；
    1992 期候选点中 MNDWI>0 的有 273 个，而 WorldCover 只认出 124 个水域。
    """
    import rasterio

    tif = Path(f"data/feature/{period}_featureStack_v1_A.tif")
    assert tif.exists(), f"特征堆栈缺失：{tif}"
    with rasterio.open(tif) as src:
        descs = [(d or "").upper() for d in src.descriptions]
        idx = descs.index("MNDWI") + 1 if "MNDWI" in descs else 10
        band = src.read(idx)
    vals = band[df["pixel_row"].to_numpy(), df["pixel_col"].to_numpy()]
    return pd.Series((vals > threshold).astype("int64"), index=df.index)


def prelabel(period: str, root: Path) -> None:
    """GEE sampleRegions 打 WorldCover 值 → 映射预标签 → 输出判读工作表。"""
    assert period in ("1992", "2021"), "period 只能取 1992/2021"
    candidates_stem(root, period).parent.mkdir(parents=True, exist_ok=True)
    ee = init_ee()

    cand_path = candidates_stem(root, period).with_suffix(".csv")
    assert cand_path.exists(), f"候选点缺失：{cand_path}，先跑 n2_generate_candidates.py"
    df = pd.read_csv(cand_path)
    print(f"[{period}] 候选点 {len(df)} 个，构造 GEE FeatureCollection…")

    features = [
        ee.Feature(
            ee.Geometry.Point([float(r.x_32648), float(r.y_32648)],
                              proj="EPSG:32648"),
            {"cand_id": r.cand_id, "pixel_row": int(r.pixel_row),
             "pixel_col": int(r.pixel_col)},
        )
        for r in df.itertuples()
    ]
    fc = ee.FeatureCollection(features)

    wc = worldcover_image(ee).select(WC_BAND)
    sampled = wc.sampleRegions(collection=fc, scale=10, tileScale=4)

    # getDownloadURL 直取 CSV（B 侧闭环已验证，2026-11-19）
    selectors = ["cand_id", "pixel_row", "pixel_col", WC_BAND]
    url = sampled.getDownloadURL(filetype="CSV", selectors=selectors)
    raw_path = wc_raw_path(root, period)
    print(f"[{period}] 下载预标签结果 → {raw_path}")
    urllib.request.urlretrieve(url, raw_path)

    wc_df = pd.read_csv(raw_path)
    merged = df.merge(wc_df[["cand_id", WC_BAND]], on="cand_id", how="left")
    assert len(merged) == len(df), "预标签回贴后行数不一致"
    merged = merged.rename(columns={WC_BAND: "wc_value"})
    merged["wc_value"] = merged["wc_value"].fillna(-1).astype(int)

    # 映射：未取值(-1)/排除类 → 0（必须人工判读）
    merged["prelabel"] = merged["wc_value"].map(
        lambda v: 0 if (v in WC_EXCLUDE or v < 0) else WC_TO_CLASS.get(v, 0)
    )

    # 本地 MNDWI 水域先验；1992 期用它覆盖 WorldCover 的错标（WorldCover 为 2021 年产品）
    merged["water_prior"] = local_water_prior(period, merged)
    if period == "1992":
        override = merged["water_prior"] == 1
        merged.loc[override, "prelabel"] = 4
        print(f"[{period}] MNDWI>0 水域先验覆盖 {int(override.sum())} 个点 → 归入水域候选")

    print(f"\n[{period}] 预标签分布（目标每类 ≥{TARGET_PER_CLASS}）：")
    for code, name in [(1, "urban"), (2, "vegetation"), (3, "cropland"), (4, "water")]:
        n = int((merged["prelabel"] == code).sum())
        flag = "✅" if n >= TARGET_PER_CLASS else "⚠️ 不足，需定向补采样"
        print(f"  类别 {code} {name:<10} {n:>5} 个  {flag}")
    n_zero = int((merged["prelabel"] == 0).sum())
    print(f"  待人工（0）   {n_zero:>5} 个（wc 未取值/排除类/未映射）")

    # 判读工作表：按 prelabel 排序，便于逐类集中判读；
    # 每类判满 TARGET_PER_CLASS 即可，无需判完全部候选（减量设计）
    # 2021 期预标签作为初始标签；1992 期 WorldCover 仅引导，final_label 全部留空待目视
    merged["final_label"] = merged["prelabel"] if period == "2021" else ""
    merged["note"] = ""
    review = merged.sort_values(["prelabel", "cand_id"])[
        ["cand_id", "pixel_row", "pixel_col", "x_32648", "y_32648",
         "wc_value", "water_prior", "prelabel", "final_label", "note"]
    ]
    review_file = review_path(root, period)
    review.to_csv(review_file, index=False, encoding="utf-8-sig")
    print(f"\n[{period}] 判读工作表 → {review_file}")
    print("下一步（S3 目视核检）：")
    print(f"  1. GEE Code Editor 上传 {candidates_stem(root, period)}.shp 为 Asset")
    print(f"  2. 粘贴运行 scripts/n2_visual_check.js（设 PERIOD=\"{period}\"，改 ASSET_CAND）")
    print("  3. 逐点判读并在工作表填 final_label；每类判满 156 个有效候选即可停")
    print("  4. 两期判读完成后交回，执行 JM 检验 + 配额 + 7:3 划分 + 导出定稿")


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description="N2-S2 WorldCover 辅助预标签")
    parser.add_argument("--inspect", action="store_true", help="仅核对数据集信息")
    parser.add_argument("--period", choices=["1992", "2021"], help="打预标签的期次")
    parser.add_argument("--out-dir", default=str(DEFAULT_OUT_DIR),
                        help="样本根目录：读写其 candidates/<期次>/ 与根下 review。"
                             "演示时指向副本目录，避免覆盖成品")
    args = parser.parse_args()

    if args.inspect:
        inspect_dataset()
    elif args.period:
        prelabel(args.period, sample_root(args.out_dir))
    else:
        parser.print_help()
