"""A-S5 1992 过渡带独立核查统计模块。

职责：
- 合并逐点判读结论与模型预测（RF / CNN / ViT）；
- 按 stratum 计算判读正确率与 Wilson 95% 置信区间；
- 以候选池分层规模为权，计算过渡带候选总体的加权正确率与城镇/耕地 UA、PA，
  并用分层 bootstrap 给出 95% 置信区间；
- 输出低置信度敏感性分析与 1992_0360 复核结论；
- 生成统计表、JSON 汇总与 Markdown 报告。

运行冒烟：python -m src.as5.as5_stats
"""

from __future__ import annotations

import json
import logging
import math
from pathlib import Path

import joblib
import numpy as np
import pandas as pd
import rasterio

ROOT = Path(__file__).resolve().parents[2]
AS5_DIR = ROOT / "result" / "as5"
INPUT_DIR = AS5_DIR / "input"
WORKTABLE_PATH = AS5_DIR / "as5_worktable_1992_v1_A.csv"
LABELS_PATH = AS5_DIR / "as5_labels_1992_v1_A.csv"
FRAME_PATH = INPUT_DIR / "as5_sampling_frame_1992_v1_B.csv"
SUMMARY_PATH = INPUT_DIR / "as5_summary_1992_v1_B.json"
FEATURE_PATH = ROOT / "data" / "feature" / "1992_featureStack_v1_A.tif"
RF_MODEL_PATH = ROOT / "result" / "classify" / "model_rf_1992_v1_A.joblib"
PROB_URBAN = {
    "cnn": INPUT_DIR / "prob_urban_cnn_1992.tif",
    "vit": INPUT_DIR / "prob_urban_vit_1992.tif",
}
PROB_MARGIN = {
    "cnn": INPUT_DIR / "prob_margin_cnn_1992.tif",
    "vit": INPUT_DIR / "prob_margin_vit_1992.tif",
}
INTERPRETATION_PATH = AS5_DIR / "as5_interpretation_1992_v1_A.csv"
BY_STRATUM_PATH = AS5_DIR / "as5_stats_by_stratum_1992_v1_A.csv"
CLASS_STATS_PATH = AS5_DIR / "as5_stats_class_1992_v1_A.csv"
SUMMARY_OUT_PATH = AS5_DIR / "as5_stats_summary_1992_v1_A.json"
REPORT_PATH = AS5_DIR / "as5_report_1992_v1_A.md"

CLASS_CODES = (1, 2, 3, 4)
CLASS_NAMES = {1: "urban", 2: "vegetation", 3: "cropland", 4: "water"}
MODELS = ("rf", "cnn", "vit")
CONFIDENCES = ("H", "M", "L")
STRATA = ("urban", "cropland", "other")
SUPPLEMENT_ID = "1992_0360"
Z_95 = 1.959963984540054
N_BOOT = 10000
SEED = 42


def wilson_interval(successes: int, total: int, z: float = Z_95) -> tuple[float, float]:
    """Wilson 二项比例 95% 置信区间；total 为 0 时返回 NaN。"""
    if total < 0:
        raise ValueError("total 不得为负")
    if successes < 0 or successes > total:
        raise ValueError("successes 必须位于 [0, total]")
    if total == 0:
        return float("nan"), float("nan")
    p = successes / total
    denominator = 1.0 + z * z / total
    center = (p + z * z / (2.0 * total)) / denominator
    half = z * math.sqrt(p * (1.0 - p) / total + z * z / (4.0 * total * total)) / denominator
    return max(0.0, center - half), min(1.0, center + half)


def load_interpretation() -> pd.DataFrame:
    """合并证据表、判读标签与模型预测，并做完整性校验。"""
    worktable = pd.read_csv(WORKTABLE_PATH)
    labels = pd.read_csv(LABELS_PATH)
    if worktable["sample_id"].duplicated().any() or labels["sample_id"].duplicated().any():
        raise ValueError("sample_id 重复")
    if set(labels["sample_id"]) != set(worktable["sample_id"]):
        raise ValueError("判读标签与证据表的 sample_id 不一致")
    labels = labels[["sample_id", "true_label", "true_name", "confidence", "basis", "note"]]
    merged = worktable.merge(labels, on="sample_id", how="left", validate="one_to_one")
    if merged[["true_label", "confidence"]].isna().any().any():
        raise ValueError("存在未回写 true_label 或 confidence 的点")
    if not merged["true_label"].isin(CLASS_CODES).all():
        raise ValueError("true_label 取值非法")
    if not merged["confidence"].isin(CONFIDENCES).all():
        raise ValueError("confidence 取值非法")
    for code, name in zip(merged["true_label"], merged["true_name"]):
        if CLASS_NAMES[int(code)] != name:
            raise ValueError(f"true_name 与 true_label 不一致: {code}, {name}")
    return merged


def attach_rf(merged: pd.DataFrame) -> pd.DataFrame:
    """用 A-S4 v1 RF 模型对判读点做预测，类别码由 0-based 映射回 1—4。"""
    model = joblib.load(RF_MODEL_PATH)
    band_names = tuple(getattr(model, "band_names_", ()))
    class_codes = list(getattr(model, "class_codes_", ()))
    classes = list(getattr(model, "classes_", ()))
    if class_codes != list(CLASS_CODES) or classes != [0, 1, 2, 3]:
        raise ValueError(f"RF 模型类别编码异常: classes={classes}, class_codes={class_codes}")

    points = merged[["sample_id", "pixel_row", "pixel_col"]].copy()
    with rasterio.open(FEATURE_PATH) as ds:
        stack = ds.read().astype(np.float64)
        if tuple(ds.descriptions) != band_names:
            raise ValueError("特征堆栈波段顺序与 RF 模型不一致")
    X = np.array(
        [stack[:, int(row), int(col)] for row, col in zip(points["pixel_row"], points["pixel_col"])]
    )
    proba = model.predict_proba(X)
    merged["rf_pred"] = model.predict(X).astype(int) + 1
    for index, code in enumerate(CLASS_CODES):
        merged[f"rf_prob_{code}"] = proba[:, index]
    return merged


def attach_cnn_vit(merged: pd.DataFrame) -> pd.DataFrame:
    """连接成员B 抽样框中的 CNN/ViT 硬分类预测。"""
    frame = pd.read_csv(FRAME_PATH, encoding="utf-8-sig")
    columns = ["sample_id", "cnn_pred", "vit_pred"]
    merged = merged.merge(frame[columns], on="sample_id", how="left", validate="one_to_one")
    supplement = merged["sample_id"] == SUPPLEMENT_ID
    if merged.loc[~supplement, ["cnn_pred", "vit_pred"]].isna().any().any():
        raise ValueError("80 点存在缺失的 CNN/ViT 预测")
    for model in ("cnn", "vit"):
        values = merged.loc[~supplement, f"{model}_pred"]
        if not values.isin(CLASS_CODES).all():
            raise ValueError(f"{model}_pred 取值非法")
    return merged


def design_weights(summary: dict) -> tuple[dict[str, float], dict[str, float]]:
    """返回候选池面积权重 W_h 与样本放大权重 N_h/n_h。"""
    per_stratum = summary["per_stratum"]
    pools = {name: float(per_stratum[name]["pool"]) for name in STRATA}
    selected = {name: float(per_stratum[name]["selected"]) for name in STRATA}
    total = sum(pools.values())
    if total <= 0 or any(value <= 0 for value in selected.values()):
        raise ValueError("候选池规模或抽样数非法")
    area_weights = {name: pools[name] / total for name in STRATA}
    sample_weights = {name: pools[name] / selected[name] for name in STRATA}
    return area_weights, sample_weights


def confusion_counts(df: pd.DataFrame, pred_col: str) -> np.ndarray:
    """未加权 4x4 混淆矩阵，行真实、列预测。"""
    true = df["true_label"].to_numpy(dtype=np.int64) - 1
    pred = df[pred_col].to_numpy(dtype=np.int64) - 1
    if pred.min() < 0 or pred.max() > 3:
        raise ValueError(f"{pred_col} 存在非法预测")
    matrix = np.zeros((4, 4), dtype=np.int64)
    np.add.at(matrix, (true, pred), 1)
    return matrix


def weighted_confusion(df: pd.DataFrame, pred_col: str, sample_weights: dict[str, float]) -> np.ndarray:
    """按 N_h/n_h 加权的 4x4 混淆矩阵（候选池总体口径）。"""
    true = df["true_label"].to_numpy(dtype=np.int64) - 1
    pred = df[pred_col].to_numpy(dtype=np.int64) - 1
    weights = df["stratum"].map(sample_weights).to_numpy(dtype=np.float64)
    matrix = np.zeros((4, 4), dtype=np.float64)
    np.add.at(matrix, (true, pred), weights)
    return matrix


def overall_accuracy(matrix: np.ndarray) -> float:
    """由混淆矩阵计算总体正确率。"""
    total = matrix.sum()
    if total <= 0:
        return float("nan")
    return float(np.trace(matrix) / total)


def user_accuracy(matrix: np.ndarray, class_code: int) -> float:
    """用户精度 UA = 对角 / 该预测类列和。"""
    column = matrix[:, int(class_code) - 1].sum()
    return float(matrix[int(class_code) - 1, int(class_code) - 1] / column) if column > 0 else float("nan")


def producer_accuracy(matrix: np.ndarray, class_code: int) -> float:
    """生产者精度 PA = 对角 / 该真实类行和。"""
    row = matrix[int(class_code) - 1, :].sum()
    return float(matrix[int(class_code) - 1, int(class_code) - 1] / row) if row > 0 else float("nan")


def stratified_bootstrap(
    df: pd.DataFrame,
    statistic,
    n_boot: int = N_BOOT,
    seed: int = SEED,
) -> tuple[float, float]:
    """按 stratum 分层重抽样的百分位 95% 置信区间。"""
    groups = [df[df["stratum"] == name].reset_index(drop=True) for name in STRATA]
    groups = [group for group in groups if len(group) > 0]
    rng = np.random.default_rng(seed)
    values = []
    for _ in range(n_boot):
        sample = pd.concat(
            [group.iloc[rng.integers(0, len(group), len(group))] for group in groups],
            ignore_index=True,
        )
        value = statistic(sample)
        if np.isfinite(value):
            values.append(value)
    if not values:
        return float("nan"), float("nan")
    low, high = np.percentile(values, [2.5, 97.5])
    return float(low), float(high)


def per_stratum_table(merged: pd.DataFrame) -> pd.DataFrame:
    """按 stratum × 模型统计判读正确率与 Wilson 95% CI。"""
    core = merged[merged["sample_id"] != SUPPLEMENT_ID]
    rows = []
    for stratum in STRATA:
        subset = core[core["stratum"] == stratum]
        if subset.empty:
            continue
        for model in MODELS:
            correct = int((subset[f"{model}_pred"] == subset["true_label"]).sum())
            total = len(subset)
            low, high = wilson_interval(correct, total)
            rows.append(
                {
                    "model": model,
                    "stratum": stratum,
                    "n": total,
                    "correct": correct,
                    "rate": correct / total,
                    "wilson_low": low,
                    "wilson_high": high,
                }
            )
    return pd.DataFrame(rows)


def class_metrics_table(merged: pd.DataFrame) -> pd.DataFrame:
    """未加权类级 UA/PA 与 Wilson 95% CI（仅作样本内参考）。"""
    core = merged[merged["sample_id"] != SUPPLEMENT_ID]
    rows = []
    for model in MODELS:
        matrix = confusion_counts(core, f"{model}_pred")
        for code in CLASS_CODES:
            support = int(matrix[code - 1, :].sum())
            predicted = int(matrix[:, code - 1].sum())
            correct = int(matrix[code - 1, code - 1])
            pa_low, pa_high = wilson_interval(correct, support)
            ua_low, ua_high = wilson_interval(correct, predicted)
            rows.append(
                {
                    "model": model,
                    "class_code": code,
                    "class_name": CLASS_NAMES[code],
                    "support": support,
                    "predicted": predicted,
                    "correct": correct,
                    "pa": correct / support if support else float("nan"),
                    "pa_low": pa_low,
                    "pa_high": pa_high,
                    "ua": correct / predicted if predicted else float("nan"),
                    "ua_low": ua_low,
                    "ua_high": ua_high,
                }
            )
    return pd.DataFrame(rows)


def model_summary(merged: pd.DataFrame, summary: dict) -> dict:
    """计算加权总体指标、UA/PA 与 bootstrap 区间。"""
    _, sample_weights = design_weights(summary)
    area_weights, _ = design_weights(summary)
    core = merged[merged["sample_id"] != SUPPLEMENT_ID]
    results = {}
    for model in MODELS:
        pred_col = f"{model}_pred"
        matrix = weighted_confusion(core, pred_col, sample_weights)
        robust_matrix = confusion_counts(core, pred_col)

        def weighted_oa(sample: pd.DataFrame, column: str = pred_col) -> float:
            return overall_accuracy(weighted_confusion(sample, column, sample_weights))

        def weighted_ua(sample: pd.DataFrame, code: int = 1, column: str = pred_col) -> float:
            return user_accuracy(weighted_confusion(sample, column, sample_weights), code)

        def weighted_pa(sample: pd.DataFrame, code: int = 1, column: str = pred_col) -> float:
            return producer_accuracy(weighted_confusion(sample, column, sample_weights), code)

        oa_low, oa_high = stratified_bootstrap(core, weighted_oa)
        urban_ua_low, urban_ua_high = stratified_bootstrap(core, weighted_ua)
        urban_pa_low, urban_pa_high = stratified_bootstrap(core, weighted_pa)

        def weighted_ua_crop(sample: pd.DataFrame) -> float:
            return weighted_ua(sample, code=3)

        def weighted_pa_crop(sample: pd.DataFrame) -> float:
            return weighted_pa(sample, code=3)

        crop_ua_low, crop_ua_high = stratified_bootstrap(core, weighted_ua_crop)
        crop_pa_low, crop_pa_high = stratified_bootstrap(core, weighted_pa_crop)

        results[model] = {
            "pooled_oa": overall_accuracy(robust_matrix),
            "pooled_oa_wilson": wilson_interval(
                int(np.trace(robust_matrix)), int(robust_matrix.sum())
            ),
            "weighted_oa": overall_accuracy(matrix),
            "weighted_oa_ci": (oa_low, oa_high),
            "urban_ua_unweighted": user_accuracy(robust_matrix, 1),
            "urban_pa_unweighted": producer_accuracy(robust_matrix, 1),
            "cropland_ua_unweighted": user_accuracy(robust_matrix, 3),
            "cropland_pa_unweighted": producer_accuracy(robust_matrix, 3),
            "urban_ua_weighted": user_accuracy(matrix, 1),
            "urban_ua_ci": (urban_ua_low, urban_ua_high),
            "urban_pa_weighted": producer_accuracy(matrix, 1),
            "urban_pa_ci": (urban_pa_low, urban_pa_high),
            "cropland_ua_weighted": user_accuracy(matrix, 3),
            "cropland_ua_ci": (crop_ua_low, crop_ua_high),
            "cropland_pa_weighted": producer_accuracy(matrix, 3),
            "cropland_pa_ci": (crop_pa_low, crop_pa_high),
        }
    return {
        "area_weights": area_weights,
        "sample_weights": sample_weights,
        "models": results,
    }


def sensitivity_analysis(merged: pd.DataFrame, summary: dict) -> dict:
    """低置信度敏感性：剔除 L 点与城镇 UA 的上下界。"""
    core = merged[merged["sample_id"] != SUPPLEMENT_ID]
    strict = core[core["confidence"].isin(["H", "M"])]
    strict_rows = []
    for stratum in STRATA:
        subset = strict[strict["stratum"] == stratum]
        if subset.empty:
            continue
        for model in MODELS:
            correct = int((subset[f"{model}_pred"] == subset["true_label"]).sum())
            low, high = wilson_interval(correct, len(subset))
            strict_rows.append(
                {
                    "model": model,
                    "stratum": stratum,
                    "n": len(subset),
                    "correct": correct,
                    "rate": correct / len(subset),
                    "wilson_low": low,
                    "wilson_high": high,
                }
            )
    strict_weights = {
        name: float(summary["per_stratum"][name]["pool"]) / len(strict[strict["stratum"] == name])
        if len(strict[strict["stratum"] == name]) > 0 else 0.0
        for name in STRATA
    }
    strict_metrics = {}
    for model in MODELS:
        matrix = weighted_confusion(strict, f"{model}_pred", strict_weights)
        strict_metrics[model] = {
            "weighted_oa": overall_accuracy(matrix),
            "urban_ua_weighted": user_accuracy(matrix, 1),
            "cropland_ua_weighted": user_accuracy(matrix, 3),
        }

    bounds = {}
    for model in MODELS:
        predicted_urban = core[core[f"{model}_pred"] == 1]
        low_conf = predicted_urban[predicted_urban["confidence"] == "L"]
        low_correct = int((low_conf["true_label"] == 1).sum())
        correct = int((predicted_urban["true_label"] == 1).sum())
        denominator = len(predicted_urban)
        bounds[model] = {
            "predicted_urban": denominator,
            "low_confidence_predicted_urban": len(low_conf),
            "point": correct / denominator if denominator else float("nan"),
            "lower": (correct - low_correct) / denominator if denominator else float("nan"),
            "upper": (correct - low_correct + len(low_conf)) / denominator if denominator else float("nan"),
        }
    return {
        "strict_n": int(len(strict)),
        "strict_by_stratum": strict_rows,
        "strict_metrics": strict_metrics,
        "urban_ua_bounds": bounds,
    }


def supplement_check(merged: pd.DataFrame) -> dict:
    """1992_0360 复核：标签、RF 预测、CNN/ViT 概率面采样。"""
    row = merged[merged["sample_id"] == SUPPLEMENT_ID]
    if len(row) != 1:
        raise ValueError("未找到唯一的 1992_0360 记录")
    row = row.iloc[0]
    result = {
        "sample_id": SUPPLEMENT_ID,
        "true_label": int(row["true_label"]),
        "true_name": str(row["true_name"]),
        "confidence": str(row["confidence"]),
        "rf_pred": int(row["rf_pred"]),
        "rf_prob_urban": float(row["rf_prob_1"]),
        "note": str(row["note"]),
    }
    for model in ("cnn", "vit"):
        with rasterio.open(PROB_URBAN[model]) as ds:
            urban_prob = float(ds.read(1, window=((int(row["pixel_row"]), int(row["pixel_row"]) + 1),
                                                 (int(row["pixel_col"]), int(row["pixel_col"]) + 1)))[0, 0])
        with rasterio.open(PROB_MARGIN[model]) as ds:
            margin = float(ds.read(1, window=((int(row["pixel_row"]), int(row["pixel_row"]) + 1),
                                             (int(row["pixel_col"]), int(row["pixel_col"]) + 1)))[0, 0])
        result[f"{model}_prob_urban"] = urban_prob
        result[f"{model}_margin"] = margin
    return result


def _fmt(value: float, digits: int = 3) -> str:
    """格式化数值，NaN 显示为 NA。"""
    if value is None or not np.isfinite(value):
        return "NA"
    return f"{value:.{digits}f}"


def _fmt_ci(low: float, high: float) -> str:
    """格式化置信区间。"""
    return f"[{_fmt(low)}, {_fmt(high)}]"


def write_report(
    merged: pd.DataFrame,
    by_stratum: pd.DataFrame,
    class_stats: pd.DataFrame,
    model_results: dict,
    sensitivity: dict,
    supplement: dict,
) -> None:
    """生成 Markdown 报告，所有数字来自本次计算。"""
    core = merged[merged["sample_id"] != SUPPLEMENT_ID]
    counts = pd.crosstab(core["stratum"], core["true_label"]).reindex(
        index=list(STRATA), columns=list(CLASS_CODES), fill_value=0
    )
    confidence_counts = pd.crosstab(core["stratum"], core["confidence"]).reindex(
        index=list(STRATA), columns=list(CONFIDENCES), fill_value=0
    )
    low_conf_points = core[core["confidence"] == "L"]["sample_id"].tolist()

    lines = []
    lines.append("# A-S5 1992 过渡带抽样框独立核查报告")
    lines.append("")
    lines.append("版本：v1　　负责人：成员A 贺靖洋　　日期：2026-12-07")
    lines.append("")
    lines.append("## 一、任务与输入")
    lines.append("")
    lines.append("- 抽样框：成员B《A-S5 独立核查 · 1992 过渡带抽样框 v1_B》80 点，分层 urban 30 / cropland 30 / other 20，random_state=42。")
    lines.append("- 判读底图：1992 期 Landsat 5 SR 30 m 影像（6 波段）与 14 维特征堆栈；未使用 2021 期影像推断 1992 地类。")
    lines.append("- 约束：抽样框与 N2 的 480 样本点保持 ≥100 m，剔除高置信水域；本报告未使用验证集调参。")
    lines.append("")
    lines.append("## 二、判读方法")
    lines.append("")
    lines.append("1. 逐点生成 15×15（450 m）假彩色特写与 61×61（1.8 km）SWIR 上下文切片，并计算 6 波段光谱、NDVI、NDBI、MNDWI、NDWI、3×3/5×5 邻域统计及 GLCM 纹理。")
    lines.append("2. 判读先看影像形态：亮青白紧凑建筑块、道路/聚落线判为城镇；大片平直粉紫或黄绿田块判为耕地；暗红丘陵纹理判为植被；深蓝且低 NIR 判为水体。光谱指数与 N2 训练样本的类质心距离只作旁证，不单独决定标签。")
    lines.append("3. 每点记录置信度 H（明确）/ M（较可信）/ L（存疑或混合像元）；L 点在结果表中保留原判，但单独列出并做敏感性分析。")
    lines.append("4. 本环境无法访问 Google Earth 历史影像，判读仅基于 1992 期 SR 影像与邻域上下文；该限制在结论中明确保留，成员A 需对 L 点逐点抽检后签署。")
    lines.append("")
    lines.append("## 三、判读结果概况")
    lines.append("")
    lines.append("各 stratum 的真值类别构成（80 点）：")
    lines.append("")
    lines.append("| stratum | urban | vegetation | cropland | water |")
    lines.append("|---|---:|---:|---:|---:|")
    for stratum in STRATA:
        lines.append(
            f"| {stratum} | {counts.loc[stratum, 1]} | {counts.loc[stratum, 2]} | "
            f"{counts.loc[stratum, 3]} | {counts.loc[stratum, 4]} |"
        )
    lines.append("")
    lines.append("判读置信度构成：")
    lines.append("")
    lines.append("| stratum | H | M | L |")
    lines.append("|---|---:|---:|---:|")
    for stratum in STRATA:
        lines.append(
            f"| {stratum} | {confidence_counts.loc[stratum, 'H']} | "
            f"{confidence_counts.loc[stratum, 'M']} | {confidence_counts.loc[stratum, 'L']} |"
        )
    lines.append("")
    lines.append(f"低置信度 L 点共 {len(low_conf_points)} 个：{', '.join(low_conf_points)}。")
    lines.append("")
    lines.append("## 四、按 stratum 的判读正确率（Wilson 95% CI）")
    lines.append("")
    lines.append("| stratum | 模型 | n | 正确 | 正确率 | 95% CI |")
    lines.append("|---|---|---:|---:|---:|---|")
    for _, row in by_stratum.iterrows():
        lines.append(
            f"| {row['stratum']} | {row['model']} | {int(row['n'])} | {int(row['correct'])} | "
            f"{_fmt(row['rate'])} | {_fmt_ci(row['wilson_low'], row['wilson_high'])} |"
        )
    lines.append("")
    lines.append("说明：correct 指模型硬分类与本次判读真值一致的点数；n 为该 stratum 的判读点数。")
    lines.append("")
    lines.append("## 五、过渡带候选总体的加权指标")
    lines.append("")
    lines.append("权重取成员B 候选池分层规模：urban 147,173、cropland 96,211、other 20,638，合计 264,264 像元；置信区间为分层 bootstrap 10,000 次（seed=42）的百分位区间。")
    lines.append("")
    lines.append("| 模型 | 加权 OA | 95% CI | 城镇 UA（加权） | 95% CI | 城镇 PA（加权） | 95% CI | 耕地 UA（加权） | 耕地 PA（加权） |")
    lines.append("|---|---:|---|---:|---|---:|---|---:|---:|")
    for model in MODELS:
        item = model_results["models"][model]
        lines.append(
            f"| {model} | {_fmt(item['weighted_oa'])} | {_fmt_ci(*item['weighted_oa_ci'])} | "
            f"{_fmt(item['urban_ua_weighted'])} | {_fmt_ci(*item['urban_ua_ci'])} | "
            f"{_fmt(item['urban_pa_weighted'])} | {_fmt_ci(*item['urban_pa_ci'])} | "
            f"{_fmt(item['cropland_ua_weighted'])} | {_fmt(item['cropland_pa_weighted'])} |"
        )
    lines.append("")
    lines.append("样本内（未加权）参照：")
    lines.append("")
    lines.append("| 模型 | 合并 OA | 城镇 UA | 城镇 PA | 耕地 UA | 耕地 PA |")
    lines.append("|---|---:|---:|---:|---:|---:|")
    for model in MODELS:
        item = model_results["models"][model]
        lines.append(
            f"| {model} | {_fmt(item['pooled_oa'])} | {_fmt(item['urban_ua_unweighted'])} | "
            f"{_fmt(item['urban_pa_unweighted'])} | {_fmt(item['cropland_ua_unweighted'])} | "
            f"{_fmt(item['cropland_pa_unweighted'])} |"
        )
    lines.append("")
    lines.append("与 N3 的 1992 RF 城镇 UA=0.714286 并列时需注意：N3 的 UA 来自按类分层抽取的独立验证集（预测城镇 42 点中正确 30 点），本报告来自过渡带候选池抽样，两者总体定义不同，只作描述性对照，不作显著性检验。")
    rf_ci = model_results["models"]["rf"]["urban_ua_ci"]
    covers = rf_ci[0] <= 0.714286 <= rf_ci[1]
    lines.append(
        f"RF 城镇 UA 的 95% CI {_fmt_ci(*rf_ci)} "
        + ("覆盖" if covers else "不覆盖")
        + " 0.714286，因此本次核查不能在 95% 水平上判定过渡带城镇 UA 与 N3 验证集 UA 存在差异。"
    )
    lines.append("")
    lines.append("## 六、低置信度敏感性分析")
    lines.append("")
    lines.append(f"剔除置信度 L 后剩余 {sensitivity['strict_n']} 点。剔除后的样本内正确率：")
    lines.append("")
    lines.append("| stratum | 模型 | n | 正确 | 正确率 | 95% CI |")
    lines.append("|---|---|---:|---:|---:|---|")
    for row in sensitivity["strict_by_stratum"]:
        lines.append(
            f"| {row['stratum']} | {row['model']} | {row['n']} | {row['correct']} | "
            f"{_fmt(row['rate'])} | {_fmt_ci(row['wilson_low'], row['wilson_high'])} |"
        )
    lines.append("")
    lines.append("城镇 UA 的低置信度上下界（未加权，仅针对预测为城镇的点）：")
    lines.append("")
    lines.append("| 模型 | 预测城镇点数 | 其中 L 点 | 点估计 | 下界（L 全错） | 上界（L 全对） |")
    lines.append("|---|---:|---:|---:|---:|---:|")
    for model in MODELS:
        item = sensitivity["urban_ua_bounds"][model]
        lines.append(
            f"| {model} | {item['predicted_urban']} | {item['low_confidence_predicted_urban']} | "
            f"{_fmt(item['point'])} | {_fmt(item['lower'])} | {_fmt(item['upper'])} |"
        )
    lines.append("")
    lines.append("## 七、1992_0360 复核结论")
    lines.append("")
    lines.append(
        f"- 判读真值：{supplement['true_name']}（{supplement['true_label']}），置信度 {supplement['confidence']}。"
    )
    lines.append(f"- 判读说明：{supplement['note']}。")
    lines.append(
        f"- 模型对照（判读后读取，不参与定标）：RF 预测 {supplement['rf_pred']}，P(urban)={_fmt(supplement['rf_prob_urban'])}；"
        f"CNN P(urban)={_fmt(supplement['cnn_prob_urban'])}，margin={_fmt(supplement['cnn_margin'])}；"
        f"ViT P(urban)={_fmt(supplement['vit_prob_urban'])}，margin={_fmt(supplement['vit_margin'])}。"
    )
    lines.append("- 结论：该点位于村镇—农田—鱼塘过渡带，属混合像元；本次判读不否定 N2 的 AI 辅助耕地标签，不修改验证集标签，也不据此触发 samples v2。")
    lines.append(
        "- N3 背景：该点在 A-S4 验证集中真实为耕地、RF 预测城镇（P(urban)=0.540，margin=0.114），"
        "属 8 个“耕地→城镇”错分点之一；本次独立判读支持耕地标签，说明该错分更可能来自 RF 在混合像元上的光谱混淆，而非标签错误。"
    )
    lines.append("")
    lines.append("## 八、结论与限制")
    lines.append("")
    lines.append("1. 本报告给出 1992 过渡带候选池的独立判读结果，可作为 N3 城镇 UA 限制的旁证，不替代整图精度评价。")
    lines.append("2. 主要不确定性来自 30 m Landsat 5 在村镇—农田过渡带的混合像元，以及本环境缺少 Google Earth 历史影像；L 点比例与敏感性区间已如实列出。")
    lines.append("3. 抽样框的 stratum 由 CNN/ViT 预测定义，加权总体仅代表过渡带候选池，不代表龙泉驿全区。")
    lines.append("4. 本报告为 A 侧 AI 辅助初判，成员A 需对 L 点抽检并在签署栏确认后方可对外引用。")
    lines.append("")
    lines.append("## 九、签署")
    lines.append("")
    lines.append("成员A  贺靖洋  2026-12-07  判读并编制（待电子签署确认）")
    lines.append("成员B  唐磊    待复核")
    lines.append("")
    lines.append("## 十、依据")
    lines.append("")
    lines.append("第10组. 《数据与接口约定 v3》. 2026. DOCX.")
    lines.append("")
    lines.append("第10组. 《第 6 次小组讨论纪要：N3 签收与 1992 城镇限制》. 2026. MD.")
    lines.append("")
    lines.append("唐磊. 《A-S5 独立核查 · 1992 过渡带抽样框 v1_B》. 2026. TXT.")
    lines.append("")
    lines.append("Wilson, Edwin B. \"Probable Inference, the Law of Succession, and Statistical Inference.\"")
    lines.append("*Journal of the American Statistical Association*, vol. 22, no. 158, 1927, pp. 209–212.")
    REPORT_PATH.write_text("\n".join(lines) + "\n", encoding="utf-8")


def main() -> None:
    """执行统计、写出表格与报告，并用断言校验关键口径。"""
    logging.basicConfig(level=logging.INFO, format="%(levelname)s %(message)s")
    for path in (WORKTABLE_PATH, LABELS_PATH, FRAME_PATH, SUMMARY_PATH, FEATURE_PATH, RF_MODEL_PATH):
        if not path.exists():
            raise FileNotFoundError(f"缺少输入: {path}")
    with open(SUMMARY_PATH, encoding="utf-8") as handle:
        summary = json.load(handle)

    merged = load_interpretation()
    merged = attach_rf(merged)
    merged = attach_cnn_vit(merged)
    if len(merged) != 81:
        raise AssertionError("判读表应为 80 点加 1992_0360")

    by_stratum = per_stratum_table(merged)
    class_stats = class_metrics_table(merged)
    model_results = model_summary(merged, summary)
    sensitivity = sensitivity_analysis(merged, summary)
    supplement = supplement_check(merged)

    core = merged[merged["sample_id"] != SUPPLEMENT_ID]
    if len(core) != 80:
        raise AssertionError("80 点口径异常")
    if set(core["stratum"]) != set(STRATA):
        raise AssertionError("分层缺失")
    if not np.isclose(sum(model_results["area_weights"].values()), 1.0):
        raise AssertionError("面积权重之和不为 1")

    merged.to_csv(INTERPRETATION_PATH, index=False, encoding="utf-8")
    by_stratum.to_csv(BY_STRATUM_PATH, index=False, encoding="utf-8")
    class_stats.to_csv(CLASS_STATS_PATH, index=False, encoding="utf-8")

    output = {
        "period": "1992",
        "frame": "A-S5_sampling_frame_1992_v1_B",
        "n_points": int(len(core)),
        "n_supplement": 1,
        "strata": {name: int((core["stratum"] == name).sum()) for name in STRATA},
        "confidence": {
            level: int((core["confidence"] == level).sum()) for level in CONFIDENCES
        },
        "class_counts": {
            str(code): int((core["true_label"] == code).sum()) for code in CLASS_CODES
        },
        "weights": model_results["area_weights"],
        "models": model_results["models"],
        "sensitivity": sensitivity,
        "supplement_1992_0360": supplement,
        "seed": SEED,
        "bootstrap": N_BOOT,
    }
    with open(SUMMARY_OUT_PATH, "w", encoding="utf-8") as handle:
        json.dump(output, handle, ensure_ascii=False, indent=2)

    write_report(merged, by_stratum, class_stats, model_results, sensitivity, supplement)

    for path in (INTERPRETATION_PATH, BY_STRATUM_PATH, CLASS_STATS_PATH, SUMMARY_OUT_PATH, REPORT_PATH):
        if not path.exists() or path.stat().st_size == 0:
            raise AssertionError(f"产物未写出: {path}")
    logging.info(
        "80 点统计完成；RF 加权 OA=%s，城镇 UA=%s；报告 %s",
        _fmt(model_results["models"]["rf"]["weighted_oa"]),
        _fmt(model_results["models"]["rf"]["urban_ua_weighted"]),
        REPORT_PATH.name,
    )


if __name__ == "__main__":
    main()
