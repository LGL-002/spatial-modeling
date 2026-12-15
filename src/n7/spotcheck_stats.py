"""N7 2021 期全图 200 点核查：精度统计（A 侧 v1）。

输入判读表（spotcheckJudge_2021_v1_A.csv）：
    预测列 rf_class_name；参考列 label_class_name（人工判读）。
    人工列未填时，允许以 ai_class_name 作临时口径出「初判」结果，并在输出中显著标注，
    不得把初判结果当成人工核查结论写进报告。

输出：
    spotcheckStats_2021_v1_A.json   总体与逐类指标、置信区间、口径来源
    spotcheckReport_2021_v1_A.csv   混淆矩阵（含行列合计）
    spotcheckReport_2021_v1_A.md    可直接粘入报告 §3.1 的结果段

统计设计：
    200 点是按 2021 期 RF 预测类别等额配额抽取的，样本量与面积占比不相等，
    因此默认 design='weighted'：用分类栅格各类面积占比加权（Olofsson et al., 2014），
    design='simple' 仅作逐点比例的对照。

运行：
    python src/n7/spotcheck_stats.py --source auto --design weighted
或：
    python src/n7/spotcheck_stats.py --source ai --design simple   # 临时口径，仅用于过程查看
"""

from __future__ import annotations

import argparse
import json
import logging
from pathlib import Path

import numpy as np
import pandas as pd

LOGGER = logging.getLogger(__name__)

ROOT = Path(__file__).resolve().parents[2]
CLASSES = (1, 2, 3, 4)
CLASS_NAMES = {1: "urban", 2: "vegetation", 3: "cropland", 4: "water"}
NAME_TO_CODE = {v: k for k, v in CLASS_NAMES.items()}
BOOTSTRAP_N = 10000
SEED = 42


def resolve_labels(df: pd.DataFrame, source: str = "auto") -> tuple[pd.Series, pd.Series, str]:
    """取预测与参考标签编码，返回 (pred, ref, 实际口径)。

    source='label' 只用人工判读列；'ai' 只用 AI 初判列；'auto' 优先人工列。
    参考列整列为空时报错，避免用缺标签的数据算出假精度。
    """
    if source not in {"label", "ai", "auto"}:
        raise ValueError(f"source 只能是 label/ai/auto，收到 {source}")
    if "rf_class_name" not in df.columns:
        raise ValueError("判读表缺 rf_class_name 列")
    # 表头被覆盖时（例如把 ai_* 表头粘到 K/L 列）必须显式报错，否则会静默退回 AI 口径
    if source in {"label", "auto"} and "label_class_name" not in df.columns:
        raise ValueError("判读表缺 label_class_name 列，请检查表头是否被覆盖")
    if source in {"ai", "auto"} and "ai_class_name" not in df.columns:
        raise ValueError("判读表缺 ai_class_name 列，请检查表头是否被覆盖")
    pred_names = df["rf_class_name"].astype(str).str.strip()
    if source == "label":
        ref_names, used = df.get("label_class_name", pd.Series([""] * len(df))), "label"
    elif source == "ai":
        ref_names, used = df.get("ai_class_name", pd.Series([""] * len(df))), "ai"
    else:
        label_col = df.get("label_class_name", pd.Series([""] * len(df))).astype(str).str.strip()
        used = "label" if (label_col != "").any() else "ai"
        ref_names = label_col if used == "label" else df.get("ai_class_name", pd.Series([""] * len(df)))
    ref_names = pd.Series(ref_names).astype(str).str.strip()
    for name, series in (("预测列", pred_names), ("参考列", ref_names)):
        bad = sorted(set(series) - set(NAME_TO_CODE))
        if bad:
            raise ValueError(f"{name}含非法类别名: {bad}")
        if (series == "").any():
            raise ValueError(f"{name}存在空值，共 {int((series == '').sum())} 行")
    return pred_names.map(NAME_TO_CODE), ref_names.map(NAME_TO_CODE), used


def confusion_table(pred: pd.Series, ref: pd.Series, classes: tuple[int, ...] = CLASSES) -> pd.DataFrame:
    """行=参考（判读真值），列=预测（RF 分类），格值为像元点数。"""
    mat = pd.crosstab(ref, pred, dropna=False).reindex(index=classes, columns=classes, fill_value=0)
    mat.index = [CLASS_NAMES[c] for c in classes]
    mat.columns = [CLASS_NAMES[c] for c in classes]
    return mat


def overall_accuracy(pred: pd.Series, ref: pd.Series) -> float:
    if len(ref) == 0:
        raise ValueError("样本为空，无法计算 OA")
    return float((np.asarray(pred) == np.asarray(ref)).mean())


def kappa_coefficient(pred: pd.Series, ref: pd.Series, classes: tuple[int, ...] = CLASSES) -> float:
    """Cohen's Kappa；边缘分布完全重合（pe=1）时返回 nan。"""
    mat = pd.crosstab(ref, pred).reindex(index=classes, columns=classes, fill_value=0).to_numpy()
    n = mat.sum()
    if n == 0:
        raise ValueError("样本为空，无法计算 Kappa")
    po = np.trace(mat) / n
    pe = float((mat.sum(axis=0) * mat.sum(axis=1)).sum()) / (n * n)
    if abs(1.0 - pe) < 1e-12:
        return float("nan")
    return float((po - pe) / (1.0 - pe))


def wilson_interval(successes: int, total: int, z: float = 1.959963984540054) -> tuple[float, float]:
    """二项比例的 Wilson 95% 置信区间；total 为 0 时返回 (nan, nan)。"""
    if total < 0 or successes < 0:
        raise ValueError("计数不能为负")
    if successes > total:
        raise ValueError("successes 不能大于 total")
    if total == 0:
        return float("nan"), float("nan")
    p = successes / total
    denom = 1.0 + z * z / total
    center = (p + z * z / (2 * total)) / denom
    half = z * np.sqrt(p * (1 - p) / total + z * z / (4 * total * total)) / denom
    return float(max(0.0, center - half)), float(min(1.0, center + half))


def per_class_stats(pred: pd.Series, ref: pd.Series, classes: tuple[int, ...] = CLASSES) -> pd.DataFrame:
    """逐类 PA/UA/F1 与 Wilson 区间。PA 分母为该参考类点数，UA 分母为该预测类点数。"""
    pred = np.asarray(pred)
    ref = np.asarray(ref)
    rows = []
    for code in classes:
        tp = int(((pred == code) & (ref == code)).sum())
        n_ref = int((ref == code).sum())
        n_pred = int((pred == code).sum())
        pa = tp / n_ref if n_ref else float("nan")
        ua = tp / n_pred if n_pred else float("nan")
        f1 = (2 * pa * ua / (pa + ua)) if n_ref and n_pred and (pa + ua) > 0 else float("nan")
        pa_lo, pa_hi = wilson_interval(tp, n_ref)
        ua_lo, ua_hi = wilson_interval(tp, n_pred)
        rows.append({
            "class_name": CLASS_NAMES[code],
            "n_ref": n_ref,
            "n_pred": n_pred,
            "tp": tp,
            "PA": pa,
            "PA_lo": pa_lo,
            "PA_hi": pa_hi,
            "UA": ua,
            "UA_lo": ua_lo,
            "UA_hi": ua_hi,
            "F1": f1,
        })
    return pd.DataFrame(rows)


def bootstrap_oa_ci(pred: pd.Series, ref: pd.Series, n_boot: int = BOOTSTRAP_N,
                    seed: int = SEED) -> tuple[float, float, float]:
    """OA 的分层无关 bootstrap 95% 区间，返回 (OA, 下限, 上限)。"""
    pred = np.asarray(pred)
    ref = np.asarray(ref)
    if len(ref) == 0:
        raise ValueError("样本为空，无法做 bootstrap")
    correct = (pred == ref).astype("float64")
    rng = np.random.default_rng(seed)
    idx = rng.integers(0, len(correct), size=(n_boot, len(correct)))
    oa_boot = correct[idx].mean(axis=1)
    lo, hi = np.percentile(oa_boot, [2.5, 97.5])
    return float(correct.mean()), float(lo), float(hi)


def class_area_weights(raster_path: Path, classes: tuple[int, ...] = CLASSES) -> dict[int, float]:
    """按分类栅格统计各类面积占比 W_i，供分层抽样的加权估计使用。

    栅格中的 0 与 nodata 视为研究区外或未分类，只在 1—4 类之间归一化；
    抽样按预测类别等额配额，因此必须用面积占比加权，简单比例会偏高或偏低。
    """
    import rasterio

    with rasterio.open(raster_path) as ds:
        arr = ds.read(1)
    counts = {c: int((arr == c).sum()) for c in classes}
    total = sum(counts.values())
    if total == 0:
        raise ValueError("分类栅格中没有 1—4 类像元，无法计算面积权重")
    return {c: counts[c] / total for c in classes}


def _stratum_counts(pred: np.ndarray, ref: np.ndarray, classes: tuple[int, ...]) -> np.ndarray:
    """按预测类别分层的计数矩阵，行=参考类、列=预测类。"""
    cnt = np.zeros((len(classes), len(classes)), dtype="float64")
    for i, ci in enumerate(classes):
        in_i = pred == ci
        n_i = int(in_i.sum())
        if n_i == 0:
            raise ValueError(f"预测类 {CLASS_NAMES[ci]} 在样本中没有点，无法加权")
        for j, cj in enumerate(classes):
            cnt[j, i] = int((in_i & (ref == cj)).sum())
    return cnt


def _weighted_metrics(cnt: np.ndarray, weights: dict[int, float],
                      classes: tuple[int, ...]) -> dict:
    """由分层计数矩阵与面积权重算加权 OA/Kappa/PA，返回中间量。"""
    w = np.array([weights[c] for c in classes], dtype="float64")
    n_i = cnt.sum(axis=0)
    if np.any(n_i <= 0) or np.any(w <= 0):
        raise ValueError("存在样本为空或面积为零的类别，无法加权")
    if np.any(n_i < 2):
        raise ValueError("存在样本量小于 2 的类别层，无法估计方差")
    u = np.diag(cnt) / n_i
    oa = float((w * u).sum())
    var = float((w ** 2 * u * (1 - u) / (n_i - 1)).sum())
    p_ref = (w * cnt / n_i).sum(axis=1)          # 各参考类的面积占比估计
    pa = np.divide(w * u, p_ref, out=np.full_like(u, np.nan), where=p_ref > 0)
    pe = float((p_ref * w).sum())
    kappa = float("nan") if abs(1.0 - pe) < 1e-12 else float((oa - pe) / (1.0 - pe))
    return {"oa": oa, "oa_se": float(np.sqrt(var)), "kappa": kappa, "ua": u,
            "pa": pa, "n_stratum": n_i}


def weighted_summary(df: pd.DataFrame, weights: dict[int, float], source: str = "auto",
                     n_boot: int = BOOTSTRAP_N, seed: int = SEED) -> dict:
    """按预测类别面积加权的精度估计（Olofsson et al., 2014 分层抽样口径）。"""
    pred, ref, used = resolve_labels(df, source)
    pred_arr, ref_arr = np.asarray(pred), np.asarray(ref)
    classes = CLASSES
    cnt = _stratum_counts(pred_arr, ref_arr, classes)
    base = _weighted_metrics(cnt, weights, classes)

    rng = np.random.default_rng(seed)
    idx_by = {c: np.flatnonzero(pred_arr == c) for c in classes}
    boot_oa = np.empty(n_boot)
    boot_pa = np.empty((n_boot, len(classes)))
    boot_ua = np.empty((n_boot, len(classes)))
    for b in range(n_boot):
        sampled = np.zeros_like(cnt)
        for i, c in enumerate(classes):
            idx = idx_by[c]
            pick = rng.choice(idx, size=idx.size, replace=True)
            for j, cj in enumerate(classes):
                sampled[j, i] = int((ref_arr[pick] == cj).sum())
        m = _weighted_metrics(sampled, weights, classes)
        boot_oa[b] = m["oa"]
        boot_pa[b] = m["pa"]
        boot_ua[b] = m["ua"]

    per_class = []
    for k, code in enumerate(classes):
        pa, ua = float(base["pa"][k]), float(base["ua"][k])
        pa_lo, pa_hi = np.percentile(boot_pa[:, k], [2.5, 97.5])
        ua_lo, ua_hi = np.percentile(boot_ua[:, k], [2.5, 97.5])
        f1 = (2 * pa * ua / (pa + ua)) if (pa + ua) > 0 else float("nan")
        per_class.append({
            "class_name": CLASS_NAMES[code],
            "weight": round(float(weights[code]), 6),
            "n_stratum": int(base["n_stratum"][k]),
            "n_ref": int((ref_arr == code).sum()),
            "tp": int(cnt[k, k]),
            "PA": round(pa, 6), "PA_lo": round(float(pa_lo), 6), "PA_hi": round(float(pa_hi), 6),
            "UA": round(ua, 6), "UA_lo": round(float(ua_lo), 6), "UA_hi": round(float(ua_hi), 6),
            "F1": round(f1, 6),
        })
    oa_lo, oa_hi = np.percentile(boot_oa, [2.5, 97.5])
    z = 1.959963984540054
    return {
        "source_used": used,
        "design": "stratified_area_weighted",
        "n_points": int(len(ref_arr)),
        "oa": round(base["oa"], 6),
        "oa_se": round(base["oa_se"], 6),
        "oa_normal_95ci": [round(max(0.0, base["oa"] - z * base["oa_se"]), 6),
                           round(min(1.0, base["oa"] + z * base["oa_se"]), 6)],
        "oa_bootstrap_95ci": [round(float(oa_lo), 6), round(float(oa_hi), 6)],
        "kappa": round(base["kappa"], 6),
        "meets_threshold": bool(base["oa"] > 0.75 and base["kappa"] > 0.70),
        "per_class": per_class,
        "weights": {CLASS_NAMES[c]: round(float(weights[c]), 6) for c in classes},
        "confusion_counts": cnt.astype(int).tolist(),
        "bootstrap": {"n": n_boot, "seed": seed},
    }


def summarize(df: pd.DataFrame, source: str = "auto") -> dict:
    """汇总一次核查结果；source_used 记录口径（label=人工判读 / ai=AI 初判）。"""
    pred, ref, used = resolve_labels(df, source)
    mat = confusion_table(pred, ref)
    oa = overall_accuracy(pred, ref)
    kappa = kappa_coefficient(pred, ref)
    oa_lo, oa_hi = wilson_interval(int((np.asarray(pred) == np.asarray(ref)).sum()), len(ref))
    _, boot_lo, boot_hi = bootstrap_oa_ci(pred, ref)
    per_class = per_class_stats(pred, ref)
    return {
        "source_used": used,
        "n_points": int(len(ref)),
        "oa": oa,
        "oa_wilson_95ci": [oa_lo, oa_hi],
        "oa_bootstrap_95ci": [boot_lo, boot_hi],
        "kappa": kappa,
        "meets_threshold": bool(oa > 0.75 and kappa > 0.70),
        "per_class": per_class.round(6).to_dict(orient="records"),
        "confusion": mat.to_dict(),
        "bootstrap": {"n": BOOTSTRAP_N, "seed": SEED},
    }


def render_markdown(summary: dict, source_used: str) -> str:
    """生成可直接贴进报告 §3.1 的结果段；AI 初判口径必须显式声明。"""
    tag = "人工判读" if source_used == "label" else "AI 初判（未经人工复核，不得作为核查结论）"
    weighted = summary.get("design") == "stratified_area_weighted"
    lines = [
        f"### 2021 期全图独立核查（200 点，口径：{tag}）",
        "",
        "- 样本：按 2021 期 RF 分类结果分层随机 200 点（urban 62 / vegetation 63 / "
        "cropland 45 / water 30，seed=42），样本量与面积占比不相等",
    ]
    if weighted:
        wt = summary["weights"]
        lines += [
            f"- 估计口径：按各类图斑面积占比加权（Olofsson et al., 2014 分层估计）；"
            f"权重 urban {wt['urban']:.4f} / vegetation {wt['vegetation']:.4f} / "
            f"cropland {wt['cropland']:.4f} / water {wt['water']:.4f}",
            f"- OA = {summary['oa']:.4f}（解析标准误 {summary['oa_se']:.4f}，"
            f"正态近似 95% CI {summary['oa_normal_95ci'][0]:.4f}–{summary['oa_normal_95ci'][1]:.4f}；"
            f"分层 bootstrap 95% CI {summary['oa_bootstrap_95ci'][0]:.4f}–{summary['oa_bootstrap_95ci'][1]:.4f}）",
        ]
    else:
        lines.append(
            f"- OA = {summary['oa']:.4f}（Wilson 95% CI {summary['oa_wilson_95ci'][0]:.4f}–{summary['oa_wilson_95ci'][1]:.4f}；"
            f"bootstrap 95% CI {summary['oa_bootstrap_95ci'][0]:.4f}–{summary['oa_bootstrap_95ci'][1]:.4f}）")
    lines += [
        f"- Kappa = {summary['kappa']:.4f}；达标线（OA>75% 且 Kappa>0.70）："
        f"{'达标' if summary['meets_threshold'] else '未达标'}",
        "",
    ]
    if weighted:
        lines += [
            "| 类别 | 面积权重 | 层内样本 | 正确数 | PA | PA 95% CI | UA | UA 95% CI | F1 |",
            "| --- | ---: | ---: | ---: | ---: | --- | ---: | --- | ---: |",
        ]
        for row in summary["per_class"]:
            lines.append(
                f"| {row['class_name']} | {row['weight']:.4f} | {row['n_stratum']} | {row['tp']} | "
                f"{row['PA']:.4f} | {row['PA_lo']:.3f}–{row['PA_hi']:.3f} | {row['UA']:.4f} | "
                f"{row['UA_lo']:.3f}–{row['UA_hi']:.3f} | {row['F1']:.4f} |")
        lines += ["", "注：PA/UA 为统一加权口径，置信区间由层内重抽样的 bootstrap 给出；"
                      "Kappa 由加权混淆矩阵按同一权重算得。"]
    else:
        header = ("| 类别 | 参考点数 | 预测点数 | 正确数 | PA | PA 95% CI | UA | UA 95% CI | F1 |")
        lines += [header, "| --- | ---: | ---: | ---: | ---: | --- | ---: | --- | ---: |"]
        for row in summary["per_class"]:
            lines.append(
                f"| {row['class_name']} | {row['n_ref']} | {row['n_pred']} | {row['tp']} | {row['PA']:.4f} | "
                f"{row['PA_lo']:.3f}–{row['PA_hi']:.3f} | {row['UA']:.4f} | {row['UA_lo']:.3f}–{row['UA_hi']:.3f} | "
                f"{row['F1']:.4f} |")
    return "\n".join(lines) + "\n"


def main(table_csv: Path, out_dir: Path, source: str = "auto", design: str = "weighted",
         raster: Path | None = None) -> dict:
    """design='weighted' 按面积加权（正式口径）；'simple' 保留逐点比例作对照。"""
    df = pd.read_csv(table_csv)
    LOGGER.info("判读表 %s：%d 行", table_csv.name, len(df))
    suffix = "" if design == "weighted" else "_simple"
    if design == "weighted":
        if raster is None:
            raster = ROOT / "result/classify/classify_2021_rf_v1_A.tif"
        weights = class_area_weights(raster)
        LOGGER.info("面积权重 %s", {CLASS_NAMES[c]: round(v, 4) for c, v in weights.items()})
        summary = weighted_summary(df, weights, source)
    elif design == "simple":
        summary = summarize(df, source)
    else:
        raise ValueError(f"design 只能是 weighted/simple，收到 {design}")
    LOGGER.info("口径=%s 设计=%s OA=%.4f Kappa=%.4f", summary["source_used"], design,
                summary["oa"], summary["kappa"])
    out_dir.mkdir(parents=True, exist_ok=True)
    (out_dir / f"spotcheckStats_2021_v1_A{suffix}.json").write_text(
        json.dumps(summary, ensure_ascii=False, indent=2), encoding="utf-8")
    pred, ref, _ = resolve_labels(df, source)
    if design == "weighted":
        mat = confusion_table(pred, ref)
        w = summary["weights"]
        cnt = np.array(summary["confusion_counts"], dtype="float64")
        n_i = cnt.sum(axis=0)
        weighted_mat = pd.DataFrame(cnt / n_i * np.array([w[CLASS_NAMES[c]] for c in CLASSES]),
                                   index=mat.index, columns=mat.columns).round(6)
        weighted_mat.to_csv(out_dir / f"spotcheckReport_2021_v1_A{suffix}.csv", encoding="utf-8-sig")
    else:
        confusion_table(pred, ref).to_csv(
            out_dir / f"spotcheckReport_2021_v1_A{suffix}.csv", encoding="utf-8-sig")
    (out_dir / f"spotcheckReport_2021_v1_A{suffix}.md").write_text(
        render_markdown(summary, summary["source_used"]), encoding="utf-8")
    LOGGER.info("输出已写入 %s", out_dir)
    return summary


def _cli() -> None:
    parser = argparse.ArgumentParser(description="N7 2021 期全图 200 点核查精度统计")
    parser.add_argument("--table", default=str(ROOT / "result/accuracy/spotcheckJudge_2021_v1_A.csv"))
    parser.add_argument("--out-dir", default=str(ROOT / "result/accuracy"))
    parser.add_argument("--source", default="auto", choices=("auto", "label", "ai"))
    parser.add_argument("--design", default="weighted", choices=("weighted", "simple"))
    parser.add_argument("--raster", default=str(ROOT / "result/classify/classify_2021_rf_v1_A.tif"))
    args = parser.parse_args()
    logging.basicConfig(level=logging.INFO, format="%(levelname)s %(message)s")
    main(Path(args.table), Path(args.out_dir), args.source, args.design, Path(args.raster))


if __name__ == "__main__":
    if len(__import__("sys").argv) > 1:
        _cli()
    else:  # 纯断言冒烟块
        p = pd.Series([1, 2, 3, 4])
        r = pd.Series([1, 2, 3, 4])
        assert overall_accuracy(p, r) == 1.0 and kappa_coefficient(p, r) == 1.0
        assert wilson_interval(5, 10)[0] < 0.24 < 0.76 < wilson_interval(5, 10)[1]
        assert per_class_stats(p, r).loc[0, "UA"] == 1.0
        frame = pd.DataFrame({"rf_class_name": ["urban", "water"],
                              "label_class_name": ["urban", "water"],
                              "ai_class_name": ["urban", "vegetation"]})
        pred, ref, used = resolve_labels(frame, "auto")
        assert used == "label" and list(pred) == [1, 4] and list(ref) == [1, 4]
        try:
            resolve_labels(pd.DataFrame({"rf_class_name": ["urban"], "label_class_name": ["village"]}), "label")
            raise AssertionError("非法类别名应抛 ValueError")
        except ValueError:
            pass
        # 加权口径冒烟：四层齐全、权重与层内命中率已知时核对加权 OA
        frame = pd.DataFrame({
            "rf_class_name": ["urban"] * 2 + ["vegetation"] * 2 + ["cropland"] * 2 + ["water"] * 2,
            "label_class_name": ["urban", "urban", "vegetation", "cropland",
                                 "cropland", "cropland", "water", "vegetation"]})
        w = {1: 0.4, 2: 0.3, 3: 0.2, 4: 0.1}
        got = weighted_summary(frame, w, "label", n_boot=200)
        assert abs(got["oa"] - 0.8) < 1e-9
        assert got["per_class"][0]["UA"] == 1.0 and abs(got["per_class"][1]["UA"] - 0.5) < 1e-12
        try:
            weighted_summary(frame, {1: 0.4, 2: 0.0, 3: 0.5, 4: 0.1}, "label", n_boot=50)
            raise AssertionError("面积为零的类别应抛 ValueError")
        except ValueError:
            pass
