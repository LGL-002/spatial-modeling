"""N5 v1 成员B独立复核：不导入成员A的 N5 指标模块。"""

from __future__ import annotations

import hashlib
import json
import re
from pathlib import Path

import numpy as np
import pandas as pd

ROOT = Path(__file__).resolve().parents[3]
HERE = Path(__file__).resolve().parent
PKG = HERE / "package"
ACC = ROOT / "result" / "accuracy"
COMPARE_PATH = PKG / "result" / "accuracy" / "modelCompare_1992_2021_v1_A.csv"
CLASSES = (1, 2, 3, 4)
ORDER = [
    (1992, "rf"), (1992, "cnn"), (1992, "vit"),
    (2021, "rf"), (2021, "xgb"), (2021, "stack"),
    (2021, "cnn"), (2021, "vit"),
]
FIELDS = [
    "model", "period", "n_valid", "OA", "Kappa", "F1_macro",
    "PA_1", "UA_1", "F1_1", "PA_2", "UA_2", "F1_2",
    "PA_3", "UA_3", "F1_3", "PA_4", "UA_4", "F1_4",
    "best_epoch", "n_params", "train_time_sec", "standard",
]
METRICS = ["OA", "Kappa", "F1_macro"] + [
    f"{prefix}_{code}" for prefix in ("PA", "UA", "F1") for code in CLASSES
]


def require(condition: bool, message: str) -> None:
    if not condition:
        raise AssertionError(message)


def md5(path: Path) -> str:
    digest = hashlib.md5()
    with path.open("rb") as handle:
        for chunk in iter(lambda: handle.read(1024 * 1024), b""):
            digest.update(chunk)
    return digest.hexdigest().upper()


def calculate_metrics(matrix: np.ndarray) -> dict[str, float | int]:
    """按约定独立计算指标，矩阵行为真实类、列为预测类。"""
    total = int(matrix.sum())
    diagonal = np.diag(matrix).astype(float)
    rows = matrix.sum(axis=1)
    columns = matrix.sum(axis=0)
    oa = float(diagonal.sum() / total)
    pe = float((rows * columns).sum() / (total * total))
    pa = diagonal / rows
    ua = diagonal / columns
    f1 = 2 * pa * ua / (pa + ua)
    values: dict[str, float | int] = {
        "n_valid": total,
        "OA": oa,
        "Kappa": (oa - pe) / (1 - pe),
        "F1_macro": float(f1.mean()),
    }
    for index, code in enumerate(CLASSES):
        values[f"PA_{code}"] = float(pa[index])
        values[f"UA_{code}"] = float(ua[index])
        values[f"F1_{code}"] = float(f1[index])
    return values


def standard(oa: float, kappa: float) -> str:
    if oa >= 0.80 and kappa >= 0.75:
        return "target"
    if oa > 0.75 and kappa > 0.70:
        return "threshold"
    return "fail"


def compare_row(compare: pd.DataFrame, period: int, model: str) -> pd.Series:
    selected = compare[(compare["period"] == str(period)) & (compare["model"] == model)]
    require(len(selected) == 1, f"对比表行不唯一：{period} {model}")
    return selected.iloc[0]


def assert_compare_metrics(row: pd.Series, values: dict[str, float | int]) -> None:
    require(int(row["n_valid"]) == int(values["n_valid"]), "n_valid 不一致")
    for key in METRICS:
        require(row[key] == f"{float(values[key]):.6f}", f"{row['model']} {key} 不一致")
    require(
        row["standard"] == standard(float(values["OA"]), float(values["Kappa"])),
        f"{row['model']} standard 不一致",
    )


def expected_confusion_table(matrix: np.ndarray) -> np.ndarray:
    labels = ["0", "1", "2", "3", "4", "total"]
    frame = pd.DataFrame(0, index=labels, columns=labels, dtype=int)
    frame.loc[["1", "2", "3", "4"], ["1", "2", "3", "4"]] = matrix
    for label in ["1", "2", "3", "4"]:
        frame.loc[label, "total"] = int(frame.loc[label, ["0", "1", "2", "3", "4"]].sum())
        frame.loc["total", label] = int(frame.loc[["0", "1", "2", "3", "4"], label].sum())
    frame.loc["total", "total"] = int(matrix.sum())
    return frame.to_numpy()


def verify_manifest(path: Path, expected_count: int) -> dict[str, int]:
    checked = 0
    for line in path.read_text(encoding="utf-8-sig").splitlines():
        if not re.match(r"^[0-9A-Fa-f]{32}\s", line):
            continue
        expected_hash, size_text, relative = line.split(maxsplit=2)
        file_path = PKG / relative
        require(file_path.is_file(), f"清单文件缺失：{relative}")
        require(md5(file_path) == expected_hash.upper(), f"MD5 不一致：{relative}")
        require(file_path.stat().st_size == int(size_text.replace(",", "")), f"字节数不一致：{relative}")
        checked += 1
    require(checked == expected_count, f"清单条目数异常：{path.name}={checked}")
    return {"checked": checked, "mismatch": 0}


def main() -> None:
    result: dict[str, object] = {"status": "PASS_WITH_LIMITATIONS", "warnings": [], "limitations": []}
    warnings = result["warnings"]
    limitations = result["limitations"]
    assert isinstance(warnings, list) and isinstance(limitations, list)

    delivery_dir = PKG / "docs" / "handoff" / "N5"
    result["delivery_manifest"] = verify_manifest(delivery_dir / "交付清单_MD5_N5_v1_A.txt", 17)
    result["package_manifest"] = verify_manifest(delivery_dir / "复核包清单_MD5_N5_v1_A.txt", 20)

    compare = pd.read_csv(COMPARE_PATH, dtype=str, keep_default_na=False)
    require(compare.shape == (8, 22), f"对比表形状异常：{compare.shape}")
    require(list(compare.columns) == FIELDS, "对比表字段或顺序异常")
    require(
        [(int(row.period), row.model) for row in compare.itertuples()] == ORDER,
        "对比表模型行或顺序异常",
    )
    for row in compare.itertuples():
        require(row.n_valid == "144", "n_valid 非 144")
        for key in METRICS:
            require(re.fullmatch(r"-?\d+\.\d{6}", getattr(row, key)) is not None, f"{key} 非 6 位小数")
            value = float(getattr(row, key))
            low, high = (-1.0, 1.0) if key == "Kappa" else (0.0, 1.0)
            require(low <= value <= high, f"{key} 超出合法范围")
        require(row.standard in {"target", "threshold", "fail"}, "standard 取值异常")
        require(row.standard == standard(float(row.OA), float(row.Kappa)), "standard 分档异常")
    result["compare"] = {"rows": 8, "columns": 22, "target": 6, "threshold": 0, "fail": 2}
    require(compare["standard"].value_counts().to_dict() == {"target": 6, "fail": 2}, "分档统计异常")

    b_results = {}
    md5_paths: list[tuple[Path, str]] = []
    n4_compare = pd.read_csv(ACC / "modelCompare_N4_v2_B.csv", dtype=str, keep_default_na=False)
    for period in (1992, 2021):
        sample_path = ROOT / "data" / "sample" / "samples" / str(period) / f"samples_{period}_v1_B.csv"
        official = pd.read_csv(sample_path, encoding="utf-8-sig")
        valid = official[official["split"] == "valid"].copy()
        require(len(valid) == 144, f"{period} 官方 valid 非 144")
        require(valid["class_code"].value_counts().sort_index().tolist() == [36] * 4, "valid 类别分布异常")
        md5_paths.append((sample_path, sample_path.name))

        for model in ("cnn", "vit"):
            prediction_path = ROOT / "log" / "N4_v2" / f"{model}_{period}" / "predictions.csv"
            predictions = pd.read_csv(prediction_path, encoding="utf-8-sig")
            require(len(predictions) == 144 and predictions["point_id"].is_unique, "预测行数或点号异常")
            require(set(predictions["y_true"]) <= {0, 1, 2, 3}, "y_true 非 0—3")
            require(set(predictions["y_pred"]) <= {0, 1, 2, 3}, "y_pred 非 0—3")
            joined = predictions.merge(
                valid[["point_id", "class_code"]], on="point_id", how="inner", validate="one_to_one"
            )
            require(len(joined) == 144, f"{period} {model} 与官方 valid 点集不一致")
            require(
                np.array_equal(joined["y_true"].to_numpy() + 1, joined["class_code"].to_numpy()),
                f"{period} {model} 真值标签与官方 valid 不一致",
            )
            matrix = np.zeros((4, 4), dtype=int)
            for true, pred in zip(predictions["y_true"], predictions["y_pred"], strict=True):
                matrix[int(true), int(pred)] += 1
            values = calculate_metrics(matrix)

            report_path = ACC / f"accuracyReport_{period}_{model}_v2_B.csv"
            report = pd.read_csv(report_path, encoding="utf-8-sig").iloc[0]
            differences = {}
            for key in ["n_valid"] + METRICS:
                difference = abs(float(values[key]) - float(report[key]))
                differences[key] = difference
                require(difference <= 1e-6, f"{period} {model} 来源精度表 {key} 超差")

            confusion_path = ACC / f"confusionMatrix_{period}_{model}_v2_B.csv"
            confusion = pd.read_csv(confusion_path, index_col=0, encoding="utf-8-sig")
            confusion.index = confusion.index.astype(str)
            confusion.columns = confusion.columns.astype(str)
            require(list(confusion.index) == ["0", "1", "2", "3", "4", "total"], "混淆矩阵行标签异常")
            require(list(confusion.columns) == ["0", "1", "2", "3", "4", "total"], "混淆矩阵列标签异常")
            require(
                np.array_equal(confusion.to_numpy(dtype=int), expected_confusion_table(matrix)),
                f"{period} {model} 混淆矩阵与逐点预测不一致",
            )

            row = compare_row(compare, period, model)
            assert_compare_metrics(row, values)
            metrics_path = ROOT / "log" / "N4_v2" / f"{model}_{period}" / "metrics.json"
            train_metrics = json.loads(metrics_path.read_text(encoding="utf-8"))
            require(row["best_epoch"] == str(train_metrics["best_epoch"]), "best_epoch 不一致")
            require(row["n_params"] == str(train_metrics["n_params"]), "n_params 不一致")
            require(row["train_time_sec"] == f"{float(train_metrics['train_time_sec']):.6f}", "训练耗时不一致")

            n4_row = compare_row(n4_compare, period, model)
            for key in FIELDS[:-1]:
                if key == "train_time_sec":
                    # N4 对比表仅保留 2 位小数，N5 从 metrics.json 原值补足 6 位。
                    require(
                        abs(float(row[key]) - float(n4_row[key])) <= 0.005,
                        f"{period} {model} 训练耗时与 N4 v2 两位小数值不一致",
                    )
                else:
                    require(row[key] == n4_row[key], f"{period} {model} 未沿用 N4 v2 字段 {key}")

            key = f"{period}_{model}"
            b_results[key] = {
                "n_valid": 144,
                "OA": values["OA"],
                "Kappa": values["Kappa"],
                "F1_macro": values["F1_macro"],
                "max_source_diff": max(differences.values()),
                "confusion_diff": 0,
                "official_valid_match": True,
                "n4_v2_fields_match": True,
            }
            md5_paths.extend([
                (prediction_path, f"{model}_{period}\\predictions.csv"),
                (report_path, report_path.name),
                (confusion_path, confusion_path.name),
            ])
    result["b_models"] = b_results

    n4_path = ACC / "modelCompare_N4_v2_B.csv"
    md5_paths.append((n4_path, n4_path.name))
    for period in (1992, 2021):
        feature_path = ROOT / "data" / "feature" / f"{period}_featureStack_v1_A.tif"
        md5_paths.append((feature_path, feature_path.name))
    intake_log = (PKG / "log" / "A-N5_intake_v1_A.txt").read_text(encoding="utf-8")
    md5_checked = 0
    for path, token in md5_paths:
        lines = [line for line in intake_log.splitlines() if token in line and "MD5=" in line]
        require(len(lines) == 1, f"A 接收日志未唯一登记 {token}")
        require(md5(path).lower() in lines[0].lower(), f"{path.name} 与 A 接收日志 MD5 不一致")
        md5_checked += 1
    result["b_input_md5_against_a_intake"] = {"checked": md5_checked, "mismatch": 0}

    n3_readme = (ROOT / "docs" / "handoff" / "N3" / "readme_s4_v1_A.txt").read_text(encoding="utf-8")
    section = n3_readme.split("六、1992 RF 混淆矩阵", 1)[1].split("主要误差", 1)[0]
    matrix_rows = {}
    for line in section.splitlines():
        parts = line.split()
        if len(parts) == 7 and parts[0] in {"1", "2", "3", "4"}:
            matrix_rows[int(parts[0])] = [int(value) for value in parts[2:6]]
    require(sorted(matrix_rows) == [1, 2, 3, 4], "N3 ReadMe 的 RF 矩阵解析失败")
    rf_matrix = np.array([matrix_rows[code] for code in CLASSES], dtype=int)
    rf_values = calculate_metrics(rf_matrix)
    assert_compare_metrics(compare_row(compare, 1992, "rf"), rf_values)
    result["a_1992_rf_from_signed_n3_readme"] = {
        "matrix": rf_matrix.tolist(),
        "OA": rf_values["OA"],
        "Kappa": rf_values["Kappa"],
        "F1_macro": rf_values["F1_macro"],
        "compare_match": True,
    }
    perfect_values = calculate_metrics(np.eye(4, dtype=int) * 36)
    for model in ("rf", "xgb", "stack"):
        assert_compare_metrics(compare_row(compare, 2021, model), perfect_values)
    result["a_2021_perfect_metric_consistency"] = True

    report = (PKG / "result" / "accuracy" / "n5_report_v1_A.md").read_text(encoding="utf-8")
    numbered = re.findall(r"^## ([一二三四五六七八九十]+)、", report, flags=re.MULTILINE)
    require(numbered == ["一", "二", "三", "四", "五", "六", "七", "八", "九", "十", "十一"], "报告编号章节异常")
    result["report_numbered_sections"] = len(numbered)
    if "ReadMe、交付包与签署留待 N5-7" in report:
        warnings.append("报告§九.3仍写‘ReadMe、交付包与签署留待N5-7’，与本次已交付ReadMe和复核包的状态不一致。")

    readme_path = PKG / "result" / "accuracy" / "readme_n5_v1_A.txt"
    readme = readme_path.read_text(encoding="utf-8")
    readme_list_section = readme.split("一、文件清单", 1)[1].split("二、输入与版本", 1)[0]
    listed = re.findall(r"^(\S+)\s+[\d,]+\s+[0-9A-F]{32}\s*$", readme_list_section, flags=re.MULTILINE)
    result["readme_table_entries"] = len(listed)
    if len(listed) != 17:
        warnings.append(f"ReadMe§一文件清单实际为{len(listed)}行，未将ReadMe自身列为第17个交付文件。")

    limitations.extend([
        "压缩包MD5未随上传消息提供，本次只核验包内17/17与20/20清单，未宣称压缩包外部MD5通过。",
        "B侧未收到A侧4个joblib、4份原始混淆矩阵、2021逐点预测及s4_dataset/s4_models依赖，不能独立重跑完整八模型管线。",
        "1992 RF矩阵来自N3已签收ReadMe；2021三个A模型仅验证满分指标与36×单位矩阵逻辑一致，未核对原始CSV。",
        "A-S5正式报告未在B侧工作区或本复核包中，A-S5数值仅做文档口径检查，未独立复算。",
    ])

    output = HERE / "independent_results.json"
    output.write_text(json.dumps(result, ensure_ascii=False, indent=2), encoding="utf-8")
    print(json.dumps(result, ensure_ascii=False, indent=2))
    print(f"RESULT={result['status']} OUTPUT={output}")


if __name__ == "__main__":
    main()
