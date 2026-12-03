# scripts/n2t_build_texture_samples.py
# ============================================================
# 生成 v2 纹理分层样本集（samples_{period}_v2_B），v1 保持只读。
# 输出：
#   data/sample/samples/{period}/samples_{period}_v2_B.{shp,csv,...}
#   result/experiment/texture_sampling/samples_audit/{period}/texture_strata_v2_B.csv
#   result/experiment/texture_sampling/samples_audit/{period}/overlap_v1_v2.csv
# ============================================================
from __future__ import annotations

import json
import logging
import sys
from pathlib import Path

import numpy as np
import pandas as pd

ROOT = Path(__file__).resolve().parents[1]
if str(ROOT) not in sys.path:
    sys.path.insert(0, str(ROOT))

from src.sample.texture_sampling import build_texture_sample_set
from src.sample.sampling import split_train_valid
from src.dl.constants import CLASS_MAP, RANDOM_STATE, EPSG_CODE

logging.basicConfig(level=logging.INFO, format="%(asctime)s %(message)s")
logger = logging.getLogger(__name__)

SAMPLE_FIELDS = [
    "point_id", "class_code", "class_name", "period", "split",
    "pixel_row", "pixel_col", "x_32648", "y_32648",
]
EXPERIMENT_DIR = Path("result/experiment/texture_sampling")


def _assert_not_v1(path: Path) -> None:
    """防止误覆盖 v1：v2 写入前断言目标路径不是 v1 文件。"""
    if "_v1_B" in path.name:
        raise RuntimeError(f"拒绝覆盖 v1 样本：{path}")


def build_one_period(period: str, quota: int = 120, seed: int = RANDOM_STATE):
    logger.info("=== 构建 %s 期 v2 纹理分层样本 ===", period)

    # 1) 抽样
    df, audits = build_texture_sample_set(period, quota_per_class=quota, random_state=seed)
    df = df.reset_index(drop=True)

    # 2) 7:3 分层划分（与 v1 同一函数、同一 seed）
    df = split_train_valid(df, seed=seed)

    # 3) 定稿字段
    df = df.copy()
    df["period"] = int(period)
    df["class_name"] = df["class_code"].map(CLASS_MAP)
    df["point_id"] = [f"{period}_v2_{i + 1:04d}" for i in range(len(df))]
    missing = [c for c in SAMPLE_FIELDS if c not in df.columns]
    if missing:
        raise KeyError(f"缺字段：{missing}")

    # 4) 导出 shp + csv（v1 不动）
    out_dir = Path(f"data/sample/samples/{period}")
    out_dir.mkdir(parents=True, exist_ok=True)
    stem = f"samples_{period}_v2_B"
    shp_path = out_dir / f"{stem}.shp"
    csv_path = out_dir / f"{stem}.csv"
    _assert_not_v1(shp_path)
    _assert_not_v1(csv_path)

    import geopandas as gpd
    from shapely.geometry import Point

    gdf = gpd.GeoDataFrame(
        df[SAMPLE_FIELDS].copy(),
        geometry=[Point(xy) for xy in zip(df["x_32648"], df["y_32648"])],
        crs=f"EPSG:{EPSG_CODE}",
    )
    gdf.to_file(shp_path, encoding="utf-8")
    df[SAMPLE_FIELDS].to_csv(csv_path, index=False, encoding="utf-8")

    # 5) 审计表（纹理值 + 层号）
    audit_dir = EXPERIMENT_DIR / "samples_audit" / period
    audit_dir.mkdir(parents=True, exist_ok=True)
    audit_cols = ["point_id", "class_code", "split", "pixel_row", "pixel_col",
                  "tex_hom", "tex_stratum"]
    df[audit_cols].to_csv(audit_dir / f"texture_strata_{period}_v2_B.csv",
                          index=False, encoding="utf-8")

    # 6) 分层配额审计 JSON
    with open(audit_dir / "strata_quota.json", "w", encoding="utf-8") as f:
        json.dump(audits, f, indent=2, ensure_ascii=False)

    # 7) 与 v1 重叠审计（按 pixel_row, pixel_col 匹配）
    v1_csv = out_dir / f"samples_{period}_v1_B.csv"
    if not v1_csv.exists():
        logger.warning("v1 样本不存在，跳过重叠审计：%s", v1_csv)
        overlap_rows = []
    else:
        v1 = pd.read_csv(v1_csv, encoding="utf-8-sig")
        v1_keys = set(zip(v1["pixel_row"].astype(int), v1["pixel_col"].astype(int)))
        v2_keys = set(zip(df["pixel_row"].astype(int), df["pixel_col"].astype(int)))
        rows = []
        for cc in sorted(df["class_code"].unique()):
            k1 = set(zip(v1.loc[v1["class_code"] == cc, "pixel_row"].astype(int),
                         v1.loc[v1["class_code"] == cc, "pixel_col"].astype(int)))
            k2 = set(zip(df.loc[df["class_code"] == cc, "pixel_row"].astype(int),
                         df.loc[df["class_code"] == cc, "pixel_col"].astype(int)))
            inter = len(k1 & k2)
            union = len(k1 | k2)
            rows.append({
                "period": period, "class_code": int(cc),
                "n_v1": len(k1), "n_v2": len(k2),
                "overlap": inter,
                "jaccard": round(inter / union, 4) if union else None,
                "overlap_rate_of_v1": round(inter / len(k1), 4) if k1 else None,
            })
        overlap_rows = rows
        # 全期汇总
        inter = len(v1_keys & v2_keys)
        union = len(v1_keys | v2_keys)
        overlap_rows.append({
            "period": period, "class_code": "ALL",
            "n_v1": len(v1_keys), "n_v2": len(v2_keys),
            "overlap": inter,
            "jaccard": round(inter / union, 4) if union else None,
            "overlap_rate_of_v1": round(inter / len(v1_keys), 4) if v1_keys else None,
        })
        pd.DataFrame(overlap_rows).to_csv(
            audit_dir / "overlap_v1_v2.csv", index=False, encoding="utf-8")

    logger.info("%s 完成：%d 点，train=%d valid=%d",
                period, len(df),
                int((df["split"] == "train").sum()),
                int((df["split"] == "valid").sum()))
    for row in overlap_rows:
        if row["class_code"] == "ALL":
            logger.info("  v1/v2 全期重叠：%d/%d（Jaccard=%.3f，占 v1 %.1f%%）",
                        row["overlap"], row["n_v1"], row["jaccard"],
                        row["overlap_rate_of_v1"] * 100)
    return df, audits, overlap_rows


def main():
    all_overlap = []
    for period in ("1992", "2021"):
        _, _, rows = build_one_period(period)
        all_overlap.extend(rows)
    if all_overlap:
        out = EXPERIMENT_DIR / "samples_audit" / "overlap_v1_v2_all.csv"
        out.parent.mkdir(parents=True, exist_ok=True)
        pd.DataFrame(all_overlap).to_csv(out, index=False, encoding="utf-8")
        logger.info("汇总重叠表：%s", out)


if __name__ == "__main__":
    main()
    # 重建数据后自动刷新可追溯清单，保证 SHA256 与文件一致
    import subprocess
    subprocess.run(
        [sys.executable, str(ROOT / "scripts" / "n2t_dataset_manifest.py")],
        check=True,
    )
