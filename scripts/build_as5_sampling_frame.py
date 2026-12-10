# scripts/build_as5_sampling_frame.py
# ============================================================
# A-S5 独立核查 · 生成 1992 过渡带抽样框（成员B 出框，交成员A 判读）
#
# 流程：
#   1. 用 N4 已交付的 CNN / ViT 权重对 1992 特征堆栈做 softmax 推理，
#      得到逐像元 prob_urban / prob_margin / 硬分类；
#   2. 构建过渡带候选池：
#        CNN 过渡 ∪ ViT 过渡（城镇概率∈[0.4,0.7] 或 margin<0.2）∪ 两模型分歧；
#      用行政边界裁剪、排除高置信水域；
#   3. 排除与 480 个样本点（含 144 valid）距离 <100 m 的候选像元；
#   4. 按 urban/cropland/other 分层，目标 30/30/20，点间最小间距 200 m
#      （不足则降级 150→100 m），random_state=42 可复现；
#   5. 写出概率栅格、过渡带掩膜、抽样框 CSV、候选池全量 CSV、速览图、ReadMe；
#   6. 复制到桌面数据包。
#
# 用法：
#   E:\MiniForge\envs\spatial-modeling\python.exe scripts/build_as5_sampling_frame.py
# ============================================================
from __future__ import annotations

import argparse
import json
import logging
import shutil
import sys
from pathlib import Path

import numpy as np

ROOT = Path(__file__).resolve().parents[1]
if str(ROOT) not in sys.path:
    sys.path.insert(0, str(ROOT))

import torch
from scipy.spatial import cKDTree

from src.dl.as5_frame import (
    STRATUM_CODES, assign_stratum, build_candidate_pool,
    disagreement_mask, exclude_near_points, sample_min_spacing,
    transition_mask,
)
from src.dl.data_patch import load_feature_stack
from src.dl.dataset import load_norm_stats
from src.dl.infer import (
    BOUNDARY_PATH, NORM_STATS_DIR, apply_boundary_mask,
    predict_probability_array,
)
from src.dl.runner import build_model

logger = logging.getLogger("as5")

PERIOD = "1992"
SAMPLES_VERSION = "v1_B"
SEED = 42
EXCLUDE_DIST = 100.0          # 与已有样本点的最小距离（米）
MIN_SPACING_TIERS = [200.0, 150.0, 100.0]
STRATUM_TARGETS = {"urban": 30, "cropland": 30, "other": 20}
URBAN_LO, URBAN_HI = 0.4, 0.7
MARGIN_THRESH = 0.2
WATER_CONF = 0.9              # 高置信水域排除阈值

# 类别索引（模型 0-based 输出 → 1-based class_code）
IDX_URBAN = 0   # class 1
IDX_WATER = 3   # class 4

WORKSPACE_OUT = ROOT / "result" / "as5" / "A-S5_sampling_frame_v1_B"
DESKTOP_OUT = Path.home() / "Desktop" / "A-S5_sampling_frame_v1_B"


def _reference_tif() -> Path:
    return ROOT / "data" / "feature" / f"{PERIOD}_featureStack_v1_A.tif"


def _weights_path(model: str) -> Path:
    return ROOT / "result" / "classify" / f"model_{model}_{PERIOD}_{SAMPLES_VERSION}.pt"


def _samples_path() -> Path:
    return ROOT / "data" / "sample" / "samples" / PERIOD / f"samples_{PERIOD}_{SAMPLES_VERSION}.csv"


def load_models():
    import torch
    out = {}
    for model in ("cnn", "vit"):
        m = build_model(model)
        m.load_state_dict(torch.load(_weights_path(model), map_location="cpu"))
        out[model] = m
        logger.info("加载权重 %s", _weights_path(model).name)
    return out


def write_float_raster(arr: np.ndarray, profile: dict, out_path: Path,
                       nodata: float = 0.0) -> None:
    import rasterio
    prof = profile.copy()
    prof.update(driver="GTiff", count=1, dtype="float32", nodata=nodata,
                compress="lzw")
    with rasterio.open(out_path, "w", **prof) as dst:
        dst.write(arr.astype("float32"), 1)


def write_mask_raster(bands: np.ndarray, profile: dict, out_path: Path) -> None:
    """bands: (n_bands, H, W) uint8。"""
    import rasterio
    prof = profile.copy()
    prof.update(driver="GTiff", count=bands.shape[0], dtype="uint8",
                nodata=0, compress="lzw")
    with rasterio.open(out_path, "w", **prof) as dst:
        dst.write(bands.astype("uint8"))


def build_valid_mask(reference_tif: Path, shape: tuple[int, int]) -> np.ndarray:
    ones = np.ones(shape, dtype="uint8")
    return apply_boundary_mask(ones, reference_tif, BOUNDARY_PATH) > 0


def main():
    parser = argparse.ArgumentParser(description="A-S5 过渡带抽样框生成")
    parser.add_argument("--period", default=PERIOD)
    parser.add_argument("--desktop-out", default=str(DESKTOP_OUT))
    parser.add_argument("--workspace-out", default=str(WORKSPACE_OUT))
    parser.add_argument("--batch-size", type=int, default=512)
    args = parser.parse_args()

    period = str(args.period)
    out_dir = Path(args.workspace_out)
    out_dir.mkdir(parents=True, exist_ok=True)
    desktop = Path(args.desktop_out)

    reference_tif = _reference_tif()
    if not reference_tif.exists():
        raise FileNotFoundError(f"特征堆栈不存在：{reference_tif}")

    # 1) 概率面推理
    logger.info("读取特征堆栈 %s", reference_tif)
    stack = load_feature_stack(period)
    norm_stats = load_norm_stats(
        NORM_STATS_DIR / f"norm_stats_{period}.json", period, NORM_STATS_DIR,
    )
    from src.dl.infer import normalize_stack
    norm_stack = normalize_stack(stack, norm_stats)

    import rasterio
    with rasterio.open(reference_tif) as src:
        profile = src.profile.copy()
        transform = src.transform

    H, W = norm_stack.shape[1], norm_stack.shape[2]
    valid = build_valid_mask(reference_tif, (H, W))
    logger.info("有效像元（边界内）: %d", int(valid.sum()))

    models = load_models()
    device = torch.device("cuda" if torch.cuda.is_available() else "cpu")
    surfaces = {}
    for name, model in models.items():
        prob, margin, pred = predict_probability_array(
            model, norm_stack, batch_size=args.batch_size, device=device,
        )
        # 边界外清零（与分类图同口径）
        prob[:, ~valid] = 0.0
        margin[~valid] = 0.0
        pred[~valid] = 0
        surfaces[name] = (prob, margin, pred)
        logger.info("%s 概率面完成: pred 类别分布=%s",
                    name, {int(k): int(v) for k, v in
                           zip(*np.unique(pred[valid], return_counts=True))})

    prob_cnn, margin_cnn, pred_cnn = surfaces["cnn"]
    prob_vit, margin_vit, pred_vit = surfaces["vit"]
    pUrban_cnn = prob_cnn[IDX_URBAN]
    pUrban_vit = prob_vit[IDX_URBAN]
    pWater_cnn = prob_cnn[IDX_WATER]
    pWater_vit = prob_vit[IDX_WATER]

    # 2) 过渡带候选池
    cnn_trans = transition_mask(pUrban_cnn, margin_cnn, valid=valid,
                                urban_lo=URBAN_LO, urban_hi=URBAN_HI,
                                margin_thresh=MARGIN_THRESH)
    vit_trans = transition_mask(pUrban_vit, margin_vit, valid=valid,
                                urban_lo=URBAN_LO, urban_hi=URBAN_HI,
                                margin_thresh=MARGIN_THRESH)
    disagree = disagreement_mask(pred_cnn, pred_vit, valid=valid)
    water_highconf = ((pWater_cnn > WATER_CONF) | (pWater_vit > WATER_CONF)) & valid
    candidate, source = build_candidate_pool(
        cnn_trans, vit_trans, disagree, valid, water_highconf=water_highconf,
    )
    logger.info("候选池像元数: %d（cnn_trans=%d, vit_trans=%d, disagree=%d, 排除高置信水域后）",
                int(candidate.sum()), int(cnn_trans.sum()),
                int(vit_trans.sum()), int(disagree.sum()))

    # 3) 候选像元 → 坐标
    rows, cols = np.where(candidate)
    xs, ys = rasterio.transform.xy(transform, rows, cols)
    coords = np.column_stack([np.asarray(xs), np.asarray(ys)])  # (K,2)
    stratum_map = assign_stratum(pred_cnn, pred_vit, candidate=candidate)
    strata = stratum_map[rows, cols]

    # 4) 排除距 480 样本点 <100m
    import pandas as pd
    sdf = pd.read_csv(_samples_path())
    forbidden = sdf[["x_32648", "y_32648"]].to_numpy(dtype=float)
    tree = cKDTree(forbidden)
    # distance_upper_bound 内找不到邻居时返回 inf → inf 表示距所有样本点 ≥100m，应保留
    dist_to_nearest, _ = tree.query(coords, k=1, distance_upper_bound=EXCLUDE_DIST)
    keep = np.isinf(dist_to_nearest)
    # 纯函数（cdist）二次校验：cKDTree 与 cdist 口径必须一致，否则不落盘
    keep_check = exclude_near_points(coords, forbidden, EXCLUDE_DIST)
    if not np.array_equal(keep, keep_check):
        raise RuntimeError(
            f"cKDTree 与 cdist 排除结果不一致：cKDTree 保留 {int(keep.sum())}，"
            f"cdist 保留 {int(keep_check.sum())}，停止落盘")
    logger.info("排除 <100m 后保留: %d / %d（cKDTree 与 cdist 一致）",
                int(keep.sum()), len(keep))

    rows_k, cols_k, coords_k, strata_k = (rows[keep], cols[keep],
                                          coords[keep], strata[keep])
    src_k = source[rows_k, cols_k]

    # 5) 分层抽样（层内 min_spacing=200m 起逐级降级；跨层额外加 100m 全局下限，
    #    保证任意两选中点 ≥100m，与样本排除口径一致）
    GLOBAL_MIN_SPACING = 100.0
    code2name = {v: k for k, v in STRATUM_CODES.items()}
    selected_rows, selected_cols = [], []
    chosen_coords = []  # 累计已选坐标，用于跨层间距约束
    per_stratum_meta = {}
    for name, target in STRATUM_TARGETS.items():
        code = STRATUM_CODES[name]
        idx = np.where(strata_k == code)[0]
        if len(idx) == 0:
            per_stratum_meta[name] = {"target": target, "pool": 0,
                                      "selected": 0, "spacing": None}
            logger.warning("分层 %s 候选池为空，无法抽样", name)
            continue
        sub_all = coords_k[idx]
        # 跨层间距：剔除距已选点 < GLOBAL_MIN_SPACING 的候选
        if chosen_coords:
            cc = np.asarray(chosen_coords)
            d_glob, _ = cKDTree(cc).query(
                sub_all, k=1, distance_upper_bound=GLOBAL_MIN_SPACING)
            glob_keep = np.isinf(d_glob)
            idx = idx[glob_keep]
            sub = sub_all[glob_keep]
        else:
            sub = sub_all
        pool_size = int(len(idx))
        if pool_size == 0:
            per_stratum_meta[name] = {"target": target, "pool": pool_size,
                                      "selected": 0, "spacing": None}
            logger.warning("分层 %s 跨层间距约束后候选池为空", name)
            continue
        chosen = np.array([], dtype=int)
        used_spacing = None
        for sp in MIN_SPACING_TIERS:
            cand = sample_min_spacing(sub, target, sp, seed=SEED)
            if len(cand) >= target:
                chosen, used_spacing = cand[:target], sp
                break
            if len(cand) > len(chosen):
                chosen, used_spacing = cand, sp
        sel_global = idx[chosen]
        chosen_coords.extend(coords_k[sel_global].tolist())
        selected_rows.extend(rows_k[sel_global].tolist())
        selected_cols.extend(cols_k[sel_global].tolist())
        per_stratum_meta[name] = {"target": target, "pool": pool_size,
                                  "selected": int(len(chosen)),
                                  "spacing": used_spacing}
        logger.info("分层 %s: pool=%d 选 %d（层内间距 %s m）",
                    name, pool_size, len(chosen), used_spacing)

    sel_rows = np.array(selected_rows, dtype=int)
    sel_cols = np.array(selected_cols, dtype=int)
    n_sel = len(sel_rows)
    logger.info("抽样框总数: %d（目标 80）", n_sel)

    # 6) 写产物
    # 概率栅格
    write_float_raster(pUrban_cnn, profile, out_dir / f"prob_urban_cnn_{period}.tif")
    write_float_raster(pUrban_vit, profile, out_dir / f"prob_urban_vit_{period}.tif")
    write_float_raster(margin_cnn, profile, out_dir / f"prob_margin_cnn_{period}.tif")
    write_float_raster(margin_vit, profile, out_dir / f"prob_margin_vit_{period}.tif")
    # 过渡带掩膜：3 波段 [cnn_trans, vit_trans, disagree]
    mask_bands = np.stack([cnn_trans.astype("uint8"),
                           vit_trans.astype("uint8"),
                           disagree.astype("uint8")], axis=0)
    mask_bands[:, ~valid] = 0
    write_mask_raster(mask_bands, profile,
                      out_dir / f"transition_mask_{period}.tif")

    # 候选池全量 CSV
    pool_df = pd.DataFrame({
        "pool_id": np.arange(len(rows_k)),
        "stratum": [code2name[int(s)] for s in strata_k],
        "pixel_row": rows_k, "pixel_col": cols_k,
        "x_32648": coords_k[:, 0], "y_32648": coords_k[:, 1],
        "cnn_pred": pred_cnn[rows_k, cols_k],
        "vit_pred": pred_vit[rows_k, cols_k],
        "cnn_prob_urban": pUrban_cnn[rows_k, cols_k],
        "vit_prob_urban": pUrban_vit[rows_k, cols_k],
        "cnn_margin": margin_cnn[rows_k, cols_k],
        "vit_margin": margin_vit[rows_k, cols_k],
        "source": src_k,
    })
    pool_path = out_dir / f"as5_candidate_pool_{period}_{SAMPLES_VERSION}.csv"
    pool_df.to_csv(pool_path, index=False, encoding="utf-8-sig")

    # 抽样框 CSV
    sel_x, sel_y = rasterio.transform.xy(transform, sel_rows, sel_cols)
    rc_to_stratum = {(int(r), int(c)): int(s)
                     for r, c, s in zip(rows_k, cols_k, strata_k)}
    frame_df = pd.DataFrame({
        "sample_id": [f"as5_{period}_{i:03d}" for i in range(n_sel)],
        "stratum": [code2name[rc_to_stratum[(int(r), int(c))]]
                    for r, c in zip(sel_rows, sel_cols)],
        "pixel_row": sel_rows, "pixel_col": sel_cols,
        "x_32648": np.asarray(sel_x), "y_32648": np.asarray(sel_y),
        "cnn_pred": pred_cnn[sel_rows, sel_cols],
        "vit_pred": pred_vit[sel_rows, sel_cols],
        "cnn_prob_urban": pUrban_cnn[sel_rows, sel_cols],
        "vit_prob_urban": pUrban_vit[sel_rows, sel_cols],
        "cnn_margin": margin_cnn[sel_rows, sel_cols],
        "vit_margin": margin_vit[sel_rows, sel_cols],
    })
    frame_path = out_dir / f"as5_sampling_frame_{period}_{SAMPLES_VERSION}.csv"
    frame_df.to_csv(frame_path, index=False, encoding="utf-8-sig")

    # 速览图
    try:
        import matplotlib
        matplotlib.use("Agg")
        import matplotlib.pyplot as plt
        fig, ax = plt.subplots(figsize=(10, 9))
        show = np.zeros((H, W), dtype="uint8")
        show[cnn_trans] = 1
        show[vit_trans] = 2
        show[disagree] = 3
        show[~valid] = 0
        ax.imshow(show, cmap="tab10", interpolation="nearest")
        color_map = {"urban": "red", "cropland": "orange", "other": "blue"}
        for name in STRATUM_TARGETS:
            m = frame_df["stratum"] == name
            ax.scatter(frame_df.loc[m, "pixel_col"], frame_df.loc[m, "pixel_row"],
                       s=18, c=color_map[name], label=f"{name} ({m.sum()})",
                       edgecolors="white", linewidths=0.3)
        ax.scatter(sdf["pixel_col"], sdf["pixel_row"], s=4, c="lightgrey",
                   alpha=0.4, label=f"existing 480 (excluded ≤{EXCLUDE_DIST:.0f}m)")
        ax.set_title(f"A-S5 {period} transition-zone sampling frame (n={n_sel})")
        ax.legend(loc="lower right", fontsize=8)
        ax.axis("off")
        fig.tight_layout()
        fig.savefig(out_dir / f"quicklook_{period}.png", dpi=150)
        plt.close(fig)
    except Exception as e:  # noqa: BLE001 — 速览图失败不阻塞主交付
        logger.warning("速览图生成失败（不影响栅格/CSV）：%s", e)

    # 汇总 JSON
    sel_xy = np.column_stack([np.asarray(sel_x), np.asarray(sel_y)])
    if len(sel_xy) > 1:
        _d, _ = cKDTree(sel_xy).query(sel_xy, k=2)
        global_min_spacing = float(_d[:, 1].min())
    else:
        global_min_spacing = None
    summary = {
        "period": period,
        "samples_version": SAMPLES_VERSION,
        "seed": SEED,
        "exclude_dist_m": EXCLUDE_DIST,
        "min_spacing_tiers_m": MIN_SPACING_TIERS,
        "global_min_spacing_m": global_min_spacing,
        "stratum_targets": STRATUM_TARGETS,
        "urban_prob_band": [URBAN_LO, URBAN_HI],
        "margin_thresh": MARGIN_THRESH,
        "water_conf_thresh": WATER_CONF,
        "valid_pixels": int(valid.sum()),
        "candidate_pixels": int(candidate.sum()),
        "candidate_after_exclusion": int(keep.sum()),
        "selected_total": n_sel,
        "per_stratum": per_stratum_meta,
        "agreement_check_keep_consistent": bool((keep == keep_check).all()),
    }
    (out_dir / f"as5_summary_{period}_{SAMPLES_VERSION}.json").write_text(
        json.dumps(summary, ensure_ascii=False, indent=2), encoding="utf-8")

    # ReadMe
    readme = _render_readme(summary, period)
    (out_dir / "README.txt").write_text(readme, encoding="utf-8")

    # 7) 复制到桌面
    if desktop.exists():
        shutil.rmtree(desktop)
    shutil.copytree(out_dir, desktop)
    logger.info("数据包已复制到桌面：%s", desktop)
    print(json.dumps(summary, ensure_ascii=False, indent=2))


def _render_readme(summary: dict, period: str) -> str:
    ps = summary["per_stratum"]
    lines = [
        f"A-S5 独立核查 · {period} 过渡带抽样框 v1_B",
        "=" * 56,
        f"生成方：成员B（唐磊）  日期：2026-12-07  随机种子：{summary['seed']}",
        "",
        "一、目的",
        f"  为 {period} 城镇—耕地过渡带的精度争议提供独立核查样本，交成员A 判读后",
        "  计算城镇 UA/PA 及 Wilson 95% 置信区间，与现有结果并列报告。",
        "",
        "二、抽样框构建口径（全部可复现）",
        f"  - 概率面来源：N4 已交付的 CNN / ViT 权重对 {period} 14 维特征堆栈做",
        "    softmax 推理（与 N4 分类同源、同归一化统计、同边界裁剪）。",
        f"  - 过渡带候选 = CNN 过渡 ∪ ViT 过渡 ∪ 两模型硬分类分歧；其中“过渡”定义为",
        f"    城镇概率 ∈ [{summary['urban_prob_band'][0]}, {summary['urban_prob_band'][1]}]",
        f"    或 top1−top2 置信间隔 < {summary['margin_thresh']}。",
        f"  - 排除：边界外像元；高置信水域（任一模型 P(water) > {summary['water_conf_thresh']}）；",
        f"    与 480 个样本点（含 144 valid）距离 < {summary['exclude_dist_m']} m 的像元",
        "    （不复用原验证点）。",
        f"  - 分层：urban（任一模型预测城镇）/ cropland（任一预测耕地且无城镇）/ other。",
        f"  - 抽样：点间最小间距 {summary['min_spacing_tiers_m']} m（逐级降级），目标",
        f"    {summary['stratum_targets']}，random_state={summary['seed']}。",
        "",
        "三、产物清单",
        "  as5_sampling_frame_1992_v1_B.csv   — 80 个待判读点（主交付物）",
        "  as5_candidate_pool_1992_v1_B.csv   — 过渡带候选全集（A 可二次抽样）",
        "  as5_summary_1992_v1_B.json         — 数量与参数汇总",
        "  prob_urban_cnn_1992.tif            — CNN 城镇概率面（float32）",
        "  prob_urban_vit_1992.tif            — ViT 城镇概率面（float32）",
        "  prob_margin_cnn_1992.tif           — CNN 置信间隔（越小越不确定）",
        "  prob_margin_vit_1992.tif           — ViT 置信间隔",
        "  transition_mask_1992.tif           — 3 波段：[CNN过渡, ViT过渡, 分歧]",
        "  quicklook_1992.png                 — 抽样框速览图",
        "",
        "四、抽样框 CSV 字段说明",
        "  sample_id       唯一编号 as5_1992_NNN",
        "  stratum         urban / cropland / other",
        "  pixel_row/col   像元行列（对应特征堆栈）",
        "  x_32648/y_32648 投影坐标（EPSG:32648，米）",
        "  cnn_pred/vit_pred        两模型 1-based 预测（1城镇 2植被 3耕地 4水域）",
        "  cnn_prob_urban/vit_prob_urban  城镇 softmax 概率",
        "  cnn_margin/vit_margin    置信间隔 top1−top2",
        "",
        "五、数量汇总",
        f"  有效像元: {summary['valid_pixels']}",
        f"  候选池: {summary['candidate_pixels']} → 排除 <{summary['exclude_dist_m']}m 后 {summary['candidate_after_exclusion']}",
        f"  抽样框总数: {summary['selected_total']}",
        f"  urban:    目标 {ps['urban']['target']} / 池 {ps['urban']['pool']} / 选中 {ps['urban']['selected']}（间距 {ps['urban']['spacing']} m）",
        f"  cropland: 目标 {ps['cropland']['target']} / 池 {ps['cropland']['pool']} / 选中 {ps['cropland']['selected']}（间距 {ps['cropland']['spacing']} m）",
        f"  other:    目标 {ps['other']['target']} / 池 {ps['other']['pool']} / 选中 {ps['other']['selected']}（间距 {ps['other']['spacing']} m）",
        "",
        "六、成员A 使用说明",
        "  1. 仅对 as5_sampling_frame_1992_v1_B.csv 的 80 点做独立人工判读",
        "     （建议结合 Google Earth 历史影像 / 1992 原始影像）；",
        "  2. 不要参考 cnn_pred / vit_pred / 概率列做判读（避免偏倚），判读完成后再比对；",
        "  3. 输出城镇 UA/PA 与 Wilson 95% CI，与现有 71.4%（N3 RF）并列；",
        "  4. 若 A 需调整样本量，可用 as5_candidate_pool_1992_v1_B.csv 同口径二次抽样。",
        "",
        "七、约束与边界（已遵守）",
        "  - 未改动 N1 特征堆栈、N2 样本 v1_B 等锁定数据；",
        "  - 未用验证集调参；概率面仅用于定位过渡带，不参与模型训练；",
        "  - samples_v2_B 纹理样本未混入；",
        "  - 桌面数据包与工作区 result/as5/ 内容一致。",
    ]
    return "\n".join(lines) + "\n"


if __name__ == "__main__":
    logging.basicConfig(level=logging.INFO, format="%(asctime)s %(levelname)s %(message)s")
    main()
