# src/sample/sampling.py
# ============================================================
# N2 样本工程 · 采样核心模块（成员B 唐磊）
# 依据：《数据与接口约定 v1》r5 §5/§6/§7、progress/guidance/N2-sample-guidance.md
#
# 全流程位置：
#   S1 本模块生成候选点（无标签） → S2 GEE WorldCover 打预标签（scripts/n2_gee_prelabel.py）
#   → S3 目视核检确定 class_code → 本模块配额筛选 + 7:3 划分 + 导出（S5）
#
# 关键口径（2026-11-22 成员B 决策）：
#   - 命名按约定 §7：samples_{period}_v1_B.{shp,csv}（要素在前，期次在后）
#   - class_name 用英文（与 src.dl.constants.CLASS_MAP 一致；指导 F-1 中文表述待 A 确认）
#   - 附加字段 point_id / pixel_row / pixel_col / x_32648 / y_32648 已获允许，交接时提醒 A
#   - 每类配额 120（train 84 / valid 36），候选点按 1.3 冗余生成
# ============================================================
from __future__ import annotations

from pathlib import Path
from typing import Optional, Tuple

import numpy as np
import pandas as pd
import geopandas as gpd

from src.dl.constants import CLASS_MAP, EPSG_CODE, RANDOM_STATE

# --- 期次与网格（约定 §二：1992 期 30 m、2021 期 15 m）---
PERIODS: Tuple[str, str] = ("1992", "2021")
RESOLUTION: dict[str, float] = {"1992": 30.0, "2021": 15.0}
# 采样点最小间距 ≥2 像元（约定 §6），按各期自身网格换算为米
MIN_DISTANCE: dict[str, float] = {p: 2.0 * r for p, r in RESOLUTION.items()}

NODATA: float = -9999.0            # 特征堆栈共掩膜无效值（readme_s3 §二）
QUOTA_PER_CLASS: int = 120         # 每类配额（D5）：train 84 / valid 36
SPLIT_TEST_SIZE: float = 0.3       # 7:3 分层划分（约定 §6）
MIN_VALID_PER_CLASS: int = 30      # 验证集每类下限（约定 §6）
VALID_CLASS_CODES: Tuple[int, ...] = (1, 2, 3, 4)

# 定稿样本集字段（shp 字段名均 ≤10 字符，符合 shapefile 限制）
SAMPLE_FIELDS: list[str] = [
    "point_id", "class_code", "class_name", "period", "split",
    "pixel_row", "pixel_col", "x_32648", "y_32648",
]


def validate_period(period: str) -> None:
    """期次合法性校验，非法即抛 ValueError。"""
    if period not in PERIODS:
        raise ValueError(f"period must be '1992' or '2021', got '{period}'")


# ============================================================
# 1. 有效掩膜：任一波段 = -9999 即排除（readme_s3 §二 共掩膜口径）
# ============================================================
def stack_valid_mask(stack: np.ndarray, nodata: float = NODATA) -> np.ndarray:
    """
    由特征堆栈计算有效掩膜。

    Args:
        stack: ndarray, shape (C, H, W)，14 维特征堆栈
        nodata: 无效值，默认 -9999

    Returns:
        mask: ndarray bool, shape (H, W)；True = 全部波段有效

    Raises:
        ValueError: stack 非三维
    """
    if stack.ndim != 3:
        raise ValueError(f"stack must be 3D (C,H,W), got shape {stack.shape}")
    # 任一波段命中 nodata 即整像元排除；NaN 同样视为无效（防御性）
    return ~((stack == nodata).any(axis=0) | np.isnan(stack).any(axis=0))


def load_feature_mask(tif_path: str | Path,
                      boundary_path: Optional[str | Path] = None
                      ) -> Tuple[np.ndarray, object, object]:
    """
    读取真实特征堆栈并计算有效掩膜，可与区界求交。

    Args:
        tif_path: 特征堆栈路径（data/feature/{period}_featureStack_v1_A.tif）
        boundary_path: 区界 shp 路径；传入则掩膜 ∩ 区界 v1

    Returns:
        (mask, transform, crs)：bool 掩膜、仿射变换、坐标系
    """
    import rasterio
    from rasterio.features import geometry_mask

    with rasterio.open(tif_path) as src:
        stack = src.read()
        transform = src.transform
        crs = src.crs
        nodata = src.nodata if src.nodata is not None else NODATA

    mask = stack_valid_mask(stack, nodata)

    if boundary_path is not None:
        boundary = gpd.read_file(boundary_path)
        if boundary.crs is not None and crs is not None and boundary.crs != crs:
            boundary = boundary.to_crs(crs)
        in_boundary = geometry_mask(
            boundary.geometry, out_shape=mask.shape,
            transform=transform, invert=True,  # invert=True：面内为 True
        )
        mask &= in_boundary

    return mask, transform, crs


# ============================================================
# 2. 候选点生成：有效像元内随机抽点 + 最小间距过滤（cKDTree 思路的 numpy 实现）
# ============================================================
def generate_candidates(mask: np.ndarray, transform,
                        n_candidates: int, min_distance: float,
                        seed: int = RANDOM_STATE,
                        existing_xy: Optional[np.ndarray] = None
                        ) -> gpd.GeoDataFrame:
    """
    在有效掩膜内生成候选采样点（无标签），并做最小间距过滤。

    算法：有效像元无放回随机抽 n_candidates 个 → 按随机顺序贪心保留，
    与所有已保留点及 existing_xy 的欧氏距离均 ≥ min_distance 才接受。

    Args:
        mask: bool (H, W)，True = 有效像元
        transform: 仿射变换（rasterio/affine Affine）
        n_candidates: 候选点目标数量（间距过滤后可能更少，属正常）
        min_distance: 最小间距（米），必须 > 0；1992 期 60、2021 期 30
        seed: 随机种子，默认 42
        existing_xy: (M, 2) 已有点的投影坐标，补采样时用于避让旧点

    Returns:
        GeoDataFrame（EPSG:32648），列：pixel_row, pixel_col, x_32648, y_32648, geometry

    Raises:
        ValueError: 掩膜全无效、min_distance ≤ 0、n_candidates ≤ 0
    """
    if mask.ndim != 2:
        raise ValueError(f"mask must be 2D (H,W), got shape {mask.shape}")
    if min_distance <= 0:
        raise ValueError(f"min_distance must be > 0, got {min_distance}")
    if n_candidates <= 0:
        raise ValueError(f"n_candidates must be > 0, got {n_candidates}")

    rows, cols = np.nonzero(mask)
    n_valid = len(rows)
    if n_valid == 0:
        raise ValueError("有效掩膜为空：无可用像元，无法采样")

    rng = np.random.RandomState(seed)
    n_pick = min(n_candidates, n_valid)
    idx = rng.choice(n_valid, size=n_pick, replace=False)
    rows, cols = rows[idx], cols[idx]

    # 像元中心 → 投影坐标（UTM 无旋转，直接仿射换算）
    xs = transform.c + (cols + 0.5) * transform.a + (rows + 0.5) * transform.b
    ys = transform.f + (cols + 0.5) * transform.d + (rows + 0.5) * transform.e

    existing = None
    if existing_xy is not None:
        existing = np.asarray(existing_xy, dtype="float64").reshape(-1, 2)

    # 预分配，避免循环内反复 vstack
    kept_rows = np.empty(n_pick, dtype="int64")
    kept_cols = np.empty(n_pick, dtype="int64")
    kept_xy = np.empty((n_pick, 2), dtype="float64")
    k = 0
    for r, c, x, y in zip(rows, cols, xs, ys):
        p = np.array([x, y])
        if existing is not None and len(existing) > 0:
            d = np.sqrt(((existing - p) ** 2).sum(axis=1)).min()
            if d < min_distance:
                continue
        if k > 0:
            d = np.sqrt(((kept_xy[:k] - p) ** 2).sum(axis=1)).min()
            if d < min_distance:
                continue
        kept_rows[k], kept_cols[k] = r, c
        kept_xy[k] = p
        k += 1

    return gpd.GeoDataFrame(
        {
            "pixel_row": kept_rows[:k],
            "pixel_col": kept_cols[:k],
            "x_32648": kept_xy[:k, 0],
            "y_32648": kept_xy[:k, 1],
        },
        geometry=gpd.points_from_xy(kept_xy[:k, 0], kept_xy[:k, 1]),
        crs=f"EPSG:{EPSG_CODE}",
    )


# ============================================================
# 3. 配额筛选：预标签/判读标签后，按类随机抽足配额
# ============================================================
def stratified_quota_select(gdf: gpd.GeoDataFrame, label_col: str,
                            quota: int = QUOTA_PER_CLASS,
                            seed: int = RANDOM_STATE) -> gpd.GeoDataFrame:
    """
    按标签列分层随机抽取每类 quota 个点。

    Raises:
        ValueError: 标签含 1—4 以外的值；某类候选数量不足 quota（需补采样或补判读）
    """
    labels = gdf[label_col]
    bad = ~labels.isin(VALID_CLASS_CODES)
    if bad.any():
        raise ValueError(
            f"{label_col} 含非法类别值 {sorted(labels[bad].unique())}，应为 1—4"
        )

    rng = np.random.RandomState(seed)
    parts = []
    for code in VALID_CLASS_CODES:
        sub = gdf[gdf[label_col] == code]
        if len(sub) < quota:
            raise ValueError(
                f"类别 {code}（{CLASS_MAP[code]}）候选不足："
                f"需 {quota}，实有 {len(sub)}，请定向补采样或补判读"
            )
        choose = rng.choice(len(sub), size=quota, replace=False)
        parts.append(sub.iloc[choose])

    out = gpd.GeoDataFrame(pd.concat(parts), crs=gdf.crs)
    return out.reset_index(drop=True)


# ============================================================
# 4. 每期独立 7:3 分层划分（约定 §6：stratify=class_code，random_state=42）
# ============================================================
def split_train_valid(gdf: gpd.GeoDataFrame,
                      test_size: float = SPLIT_TEST_SIZE,
                      seed: int = RANDOM_STATE,
                      min_valid_per_class: int = MIN_VALID_PER_CLASS
                      ) -> gpd.GeoDataFrame:
    """
    按 class_code 分层 7:3 划分，新增 split 列（train/valid）。

    每期独立调用；若 gdf 含多个 period 直接拒绝，防止跨期混分。

    Raises:
        ValueError: 跨期输入、class_code 非法、某类 valid 数量低于下限
    """
    from sklearn.model_selection import train_test_split

    if "period" in gdf.columns and gdf["period"].nunique() > 1:
        raise ValueError("样本划分必须每期独立进行：检测到多个 period 值")
    if not gdf["class_code"].isin(VALID_CLASS_CODES).all():
        raise ValueError("class_code 含非法类别值，应为 1—4")

    idx = np.arange(len(gdf))
    train_idx, valid_idx = train_test_split(
        idx, test_size=test_size, random_state=seed,
        stratify=gdf["class_code"],
    )

    split_arr = np.full(len(gdf), "train", dtype=object)
    split_arr[valid_idx] = "valid"
    out = gdf.copy()
    out["split"] = split_arr

    valid_counts = out.loc[out["split"] == "valid", "class_code"].value_counts()
    for code in VALID_CLASS_CODES:
        n = int(valid_counts.get(code, 0))
        if n < min_valid_per_class:
            raise ValueError(
                f"类别 {code}（{CLASS_MAP[code]}）验证集 {n} 个，"
                f"低于每类下限 {min_valid_per_class}"
            )
    return out


# ============================================================
# 5. 字段定稿与导出（命名按约定 §7：samples_{period}_v1_B）
# ============================================================
def finalize_sample_fields(gdf: gpd.GeoDataFrame, period: str) -> gpd.GeoDataFrame:
    """
    组装定稿字段：point_id / class_code / class_name(英文) / period(整型) / split 等。

    Raises:
        ValueError: period 非法、class_code 非法、缺 split 列
    """
    validate_period(period)
    if "split" not in gdf.columns:
        raise ValueError("缺少 split 列：请先调用 split_train_valid")
    if not gdf["class_code"].isin(VALID_CLASS_CODES).all():
        raise ValueError("class_code 含非法类别值，应为 1—4")

    out = gdf.copy()
    out["period"] = int(period)
    out["class_name"] = out["class_code"].map(CLASS_MAP)
    out.insert(0, "point_id", [f"{period}_{i + 1:04d}" for i in range(len(out))])
    return out[SAMPLE_FIELDS + [out.geometry.name]]


def export_samples(gdf: gpd.GeoDataFrame, period: str,
                   out_dir: str | Path = "data/sample"
                   ) -> Tuple[Path, Path]:
    """
    导出定稿样本集：交接主件 .shp + 同内容 .csv 副本（D9 双格式，供脚本消费）。

    Returns:
        (shp_path, csv_path)
    """
    validate_period(period)
    # 定稿样本统一放在 <样本根>/samples/<期次>/，与候选点中间件分离
    out_dir = Path(out_dir) / "samples" / period
    out_dir.mkdir(parents=True, exist_ok=True)

    stem = f"samples_{period}_v1_B"
    shp_path = out_dir / f"{stem}.shp"
    csv_path = out_dir / f"{stem}.csv"

    gdf.to_file(shp_path, encoding="utf-8")
    gdf.drop(columns=gdf.geometry.name).to_csv(
        csv_path, index=False, encoding="utf-8"
    )
    return shp_path, csv_path


# ============================================================
# 冒烟自检（纯断言、无输出、不写文件；完整用例见 tests/test_sampling.py）
# ============================================================
if __name__ == "__main__":
    from affine import Affine
    from scipy.spatial.distance import pdist

    # 合成 80×100 掩膜（顶部 5 行无效，模拟区界/云边缘）
    mask = np.ones((80, 100), dtype=bool)
    mask[:5, :] = False
    transform = Affine(30.0, 0.0, 500000.0, 0.0, -30.0, 4100000.0)

    cand = generate_candidates(mask, transform, n_candidates=300, min_distance=60.0)
    assert len(cand) > 0, "候选点不应为空"
    assert mask[cand["pixel_row"].to_numpy(), cand["pixel_col"].to_numpy()].all(), \
        "候选点必须全部落在有效掩膜内"
    xy = cand[["x_32648", "y_32648"]].to_numpy()
    if len(cand) > 1:
        assert pdist(xy).min() >= 60.0, "最小间距必须 ≥60 m"
    assert cand.crs.to_epsg() == EPSG_CODE, "候选点坐标系应为 EPSG:32648"

    # 同种子可复现
    cand2 = generate_candidates(mask, transform, n_candidates=300, min_distance=60.0)
    assert cand[["pixel_row", "pixel_col"]].equals(
        cand2[["pixel_row", "pixel_col"]]), "同种子结果必须可复现"

    # 模拟预标签 → 配额 → 划分 → 定稿字段
    cand["prelabel"] = np.tile([1, 2, 3, 4], len(cand) // 4 + 1)[:len(cand)]
    sel = stratified_quota_select(cand, "prelabel", quota=20)
    assert len(sel) == 80, "4 类 ×20 应为 80 点"
    sel["class_code"] = sel["prelabel"].astype("int64")

    spl = split_train_valid(sel, min_valid_per_class=3)
    assert set(spl["split"].unique()) == {"train", "valid"}, "split 只能取 train/valid"
    for code in VALID_CLASS_CODES:
        sub = spl[spl["class_code"] == code]
        assert (sub["split"] == "train").sum() == 14, "20/类 7:3 应为 train 14"
        assert (sub["split"] == "valid").sum() == 6, "20/类 7:3 应为 valid 6"

    fin = finalize_sample_fields(spl, "1992")
    assert (fin["period"] == 1992).all(), "period 应为整型 1992"
    assert fin["point_id"].is_unique, "point_id 必须唯一"
    assert set(fin["class_name"]) <= set(CLASS_MAP.values()), "class_name 应为英文映射"
    assert list(fin.columns[:-1]) == SAMPLE_FIELDS, "定稿字段顺序不符"
