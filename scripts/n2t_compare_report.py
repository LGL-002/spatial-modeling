# scripts/n2t_compare_report.py
# ============================================================
# 汇总 4 组对照实验：summary.csv/md、bootstrap CI、公共点 McNemar、对比图
# ============================================================
from __future__ import annotations

import json
import sys
from pathlib import Path

import numpy as np
import pandas as pd

ROOT = Path(__file__).resolve().parents[1]
if str(ROOT) not in sys.path:
    sys.path.insert(0, str(ROOT))

from src.dl.constants import CLASS_MAP, PATCH_SIZE, N_CHANNELS
from src.dl.dataset import load_norm_stats, apply_minmax
from src.dl.data_patch import load_feature_stack, load_samples_full
from src.dl.metrics import compute_all_metrics
from src.dl.models.cnn import SimpleCNN
from src.sample.texture_sampling import read_review_pool

EXPERIMENT_DIR = Path("result/experiment/texture_sampling")
GROUPS = ["baseline_random", "texture_stratified"]
PERIODS = ["1992", "2021"]
FIG_DIR = EXPERIMENT_DIR / "figures"


def _bootstrap_ci(y_true, y_pred, n_boot=1000, seed=42):
    """分层 bootstrap：按真实类别分层重采样，返回 OA/Kappa 的 95% CI。"""
    rng = np.random.RandomState(seed)
    y_true = np.asarray(y_true)
    y_pred = np.asarray(y_pred)
    classes = np.unique(y_true)
    idx_by_class = [np.where(y_true == c)[0] for c in classes]
    oas, kappas = [], []
    for _ in range(n_boot):
        idx = np.concatenate([rng.choice(ix, size=len(ix), replace=True) for ix in idx_by_class])
        m = compute_all_metrics(y_true[idx], y_pred[idx], len(CLASS_MAP))
        oas.append(m["oa"])
        kappas.append(m["kappa"])
    return {
        "oa_ci_low": float(np.percentile(oas, 2.5)),
        "oa_ci_high": float(np.percentile(oas, 97.5)),
        "kappa_ci_low": float(np.percentile(kappas, 2.5)),
        "kappa_ci_high": float(np.percentile(kappas, 97.5)),
    }


def _draw_curves():
    import matplotlib
    matplotlib.use("Agg")
    import matplotlib.pyplot as plt
    FIG_DIR.mkdir(parents=True, exist_ok=True)

    for period in PERIODS:
        fig, ax = plt.subplots(figsize=(6, 4), dpi=150)
        for g in GROUPS:
            h = pd.read_csv(EXPERIMENT_DIR / period / g / "history.csv", encoding="utf-8-sig")
            ax.plot(h["epoch"], h["val_loss"], label=f"{g} val", linewidth=1.4)
        ax.set_xlabel("epoch")
        ax.set_ylabel("val loss")
        ax.set_title(f"{period} validation loss")
        ax.grid(alpha=0.3)
        ax.legend(fontsize=8)
        fig.tight_layout()
        fig.savefig(FIG_DIR / f"loss_{period}.png")
        plt.close(fig)


def _draw_bars(summary: pd.DataFrame):
    import matplotlib
    matplotlib.use("Agg")
    import matplotlib.pyplot as plt
    FIG_DIR.mkdir(parents=True, exist_ok=True)

    metrics = ["oa", "kappa"]
    for metric in metrics:
        fig, ax = plt.subplots(figsize=(5.5, 4), dpi=150)
        width = 0.35
        x = np.arange(len(PERIODS))
        for i, g in enumerate(GROUPS):
            vals = [float(summary[(summary.period == p) & (summary.group == g)][metric].iloc[0])
                    for p in PERIODS]
            lo = [float(summary[(summary.period == p) & (summary.group == g)][f"{metric}_ci_low"].iloc[0])
                  for p in PERIODS]
            hi = [float(summary[(summary.period == p) & (summary.group == g)][f"{metric}_ci_high"].iloc[0])
                  for p in PERIODS]
            err = [np.array(vals) - np.array(lo), np.array(hi) - np.array(vals)]
            ax.bar(x + (i - 0.5) * width, vals, width, label=g, yerr=err, capsize=3)
        ax.set_xticks(x)
        ax.set_xticklabels(PERIODS)
        ax.set_ylabel(metric.upper())
        ax.set_title(f"{metric.upper()} comparison (95% CI)")
        ax.set_ylim(0, 1.05)
        ax.grid(axis="y", alpha=0.3)
        ax.legend(fontsize=8)
        fig.tight_layout()
        fig.savefig(FIG_DIR / f"{metric}_bar.png")
        plt.close(fig)

    # 速度与显存
    fig, axes = plt.subplots(1, 2, figsize=(8, 3.5), dpi=150)
    for ax, col, title in [(axes[0], "patches_per_sec", "Inference speed (patch/s)"),
                           (axes[1], "peak_memory_allocated_mb", "Peak GPU memory (MB)")]:
        width = 0.35
        x = np.arange(len(PERIODS))
        for i, g in enumerate(GROUPS):
            vals = [float(summary[(summary.period == p) & (summary.group == g)][col].iloc[0])
                    for p in PERIODS]
            ax.bar(x + (i - 0.5) * width, vals, width, label=g)
        ax.set_xticks(x)
        ax.set_xticklabels(PERIODS)
        ax.set_title(title, fontsize=9)
        ax.grid(axis="y", alpha=0.3)
        ax.legend(fontsize=7)
    fig.tight_layout()
    fig.savefig(FIG_DIR / "speed_memory.png")
    plt.close(fig)


def _predict_points(period: str, points: pd.DataFrame, model_path: Path, norm_stats: dict):
    """对任意点集做推理，返回 (y_true_0based, y_pred_0based)。"""
    import torch

    stack = load_feature_stack(period)
    vmin = np.asarray(norm_stats["vmin"], dtype=np.float32).reshape(-1, 1, 1)
    vmax = np.asarray(norm_stats["vmax"], dtype=np.float32).reshape(-1, 1, 1)
    half = PATCH_SIZE // 2
    C, H, W = stack.shape

    patches = []
    for _, r in points.iterrows():
        cy, cx = int(r["pixel_row"]), int(r["pixel_col"])
        p = np.full((C, PATCH_SIZE, PATCH_SIZE), np.nan, dtype=np.float32)
        for i, dy in enumerate(range(-half, half + 1)):
            for j, dx in enumerate(range(-half, half + 1)):
                y, x = cy + dy, cx + dx
                if 0 <= y < H and 0 <= x < W:
                    p[:, i, j] = stack[:, y, x]
        invalid = (~np.isfinite(p)) | (p <= -9000)
        p = np.where(invalid, vmin, p)
        p = apply_minmax(p, vmin.reshape(-1), vmax.reshape(-1))
        patches.append(p)

    x = torch.from_numpy(np.stack(patches)).float()
    model = SimpleCNN(N_CHANNELS, len(CLASS_MAP))
    model.load_state_dict(torch.load(model_path, map_location="cpu"))
    model.eval()
    with torch.no_grad():
        pred = model(x).argmax(dim=1).numpy().astype(int)
    y_true = points["class_code"].to_numpy().astype(int) - 1
    return y_true, pred


def _public_points(period: str) -> pd.DataFrame:
    """两套样本都未使用的判读点：review - v1 - v2。"""
    pool = read_review_pool(period).rename(columns={"final_label": "class_code"})
    keys = set(zip(pool["pixel_row"].astype(int), pool["pixel_col"].astype(int)))

    v1 = load_samples_full(period, "v1_B")
    v2 = load_samples_full(period, "v2_B")
    used = set(zip(v1["pixel_row"].astype(int), v1["pixel_col"].astype(int)))
    used |= set(zip(v2["pixel_row"].astype(int), v2["pixel_col"].astype(int)))

    pool["_key"] = list(zip(pool["pixel_row"].astype(int), pool["pixel_col"].astype(int)))
    public = pool[~pool["_key"].isin(used)].drop(columns="_key").reset_index(drop=True)
    return public


def main():
    rows = []
    for period in PERIODS:
        for g in GROUPS:
            d = EXPERIMENT_DIR / period / g
            m = json.load(open(d / "metrics.json", encoding="utf-8"))
            s = json.load(open(d / "speed.json", encoding="utf-8"))
            pred = pd.read_csv(d / "predictions.csv", encoding="utf-8-sig")
            ci = _bootstrap_ci(pred["y_true"], pred["y_pred"])
            rows.append({
                "period": period, "group": g,
                "samples_version": m["samples_version"],
                "n_train": m["n_train"], "n_valid": m["n_valid"],
                "oa": m["oa"], "kappa": m["kappa"], "macro_f1": m["macro_f1"],
                "f1_urban": m["per_class_f1"][0], "f1_vegetation": m["per_class_f1"][1],
                "f1_cropland": m["per_class_f1"][2], "f1_water": m["per_class_f1"][3],
                "best_epoch": m["best_epoch"], "train_time_sec": m["train_time_sec"],
                "n_params": m["n_params"],
                "patches_per_sec": s.get("patches_per_sec"),
                "ms_per_patch": s.get("ms_per_patch"),
                "peak_memory_allocated_mb": s.get("peak_memory_allocated_mb"),
                "peak_memory_reserved_mb": s.get("peak_memory_reserved_mb"),
                **ci,
            })
    summary = pd.DataFrame(rows)
    summary.to_csv(EXPERIMENT_DIR / "summary.csv", index=False, encoding="utf-8-sig")

    # 公共点评估（两模型都未见过的点）
    public_rows = []
    for period in PERIODS:
        pub = _public_points(period)
        if pub.empty:
            continue
        stats = load_norm_stats(EXPERIMENT_DIR / f"norm_stats_{period}.json", period, EXPERIMENT_DIR)
        yt_b, yp_b = _predict_points(period, pub, EXPERIMENT_DIR / period / "baseline_random" / "model_best.pt", stats)
        yt_t, yp_t = _predict_points(period, pub, EXPERIMENT_DIR / period / "texture_stratified" / "model_best.pt", stats)
        # McNemar：b=A对B错，c=A错B对
        b = int(((yp_b == yt_b) & (yp_t != yt_t)).sum())
        c = int(((yp_b != yt_b) & (yp_t == yt_t)).sum())
        p_value = None
        if b + c > 0:
            from scipy.stats import binomtest
            p_value = binomtest(min(b, c), b + c, 0.5).pvalue
        public_rows.append({
            "period": period, "n_public": len(pub),
            "n_per_class": int(pub["class_code"].value_counts().min()),
            "oa_baseline": float((yp_b == yt_b).mean()),
            "oa_texture": float((yp_t == yt_t).mean()),
            "mcnemar_b": b, "mcnemar_c": c,
            "mcnemar_p": p_value,
        })
    public = pd.DataFrame(public_rows)
    if not public.empty:
        public.to_csv(EXPERIMENT_DIR / "public_points_mcnemar.csv", index=False, encoding="utf-8-sig")

    _draw_curves()
    _draw_bars(summary)

    # summary.md
    lines = ["# 对照实验汇总", ""]
    lines.append("## 精度")
    lines.append("")
    lines.append("| 期次 | 组 | OA | 95% CI | Kappa | 95% CI | macro-F1 |")
    lines.append("|---|---|---|---|---|---|---|")
    for _, r in summary.iterrows():
        lines.append(
            f"| {r.period} | {r.group} | {r.oa:.4f} | "
            f"[{r.oa_ci_low:.4f}, {r.oa_ci_high:.4f}] | {r.kappa:.4f} | "
            f"[{r.kappa_ci_low:.4f}, {r.kappa_ci_high:.4f}] | {r.macro_f1:.4f} |"
        )
    lines += ["", "## 每类 F1", "", "| 期次 | 组 | urban | vegetation | cropland | water |", "|---|---|---|---|---|---|"]
    for _, r in summary.iterrows():
        lines.append(f"| {r.period} | {r.group} | {r.f1_urban:.3f} | {r.f1_vegetation:.3f} | "
                     f"{r.f1_cropland:.3f} | {r.f1_water:.3f} |")
    lines += ["", "## 效率", "", "| 期次 | 组 | patch/s | ms/patch | 峰值显存 MB | 训练时长 s | best epoch |",
              "|---|---|---|---|---|---|---|"]
    for _, r in summary.iterrows():
        lines.append(f"| {r.period} | {r.group} | {r.patches_per_sec:.1f} | {r.ms_per_patch:.3f} | "
                     f"{r.peak_memory_allocated_mb:.1f} | {r.train_time_sec:.1f} | {r.best_epoch} |")
    if not public.empty:
        lines += ["", "## 公共点评估（两套样本都未使用的判读点）", "",
                  "| 期次 | 公共点数 | 每类最少 | OA baseline | OA texture | McNemar b | c | p |",
                  "|---|---|---|---|---|---|---|---|"]
        for _, r in public.iterrows():
            p = "—" if pd.isna(r.mcnemar_p) else f"{r.mcnemar_p:.4f}"
            lines.append(f"| {r.period} | {r.n_public} | {r.n_per_class} | {r.oa_baseline:.4f} | "
                         f"{r.oa_texture:.4f} | {r.mcnemar_b} | {r.mcnemar_c} | {p} |")
    lines += ["", "## 说明", "",
              "- 两套样本的验证点不同，不能直接配对 McNemar；上表 McNemar 仅基于“两套都未使用”的公共点。",
              "- 公共点数量少，p 值只能作为方向性参考，不单独作为显著性结论。",
              "- v1/v2 重叠率约 75%，精度差异应按“采样规则的边际影响”解释。"]
    (EXPERIMENT_DIR / "summary.md").write_text("\n".join(lines), encoding="utf-8")
    print(summary[["period", "group", "oa", "kappa", "macro_f1"]].to_string(index=False))
    if not public.empty:
        print(public.to_string(index=False))


if __name__ == "__main__":
    main()
