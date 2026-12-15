"""N7 200 点核查统计模块的 pytest 用例。

覆盖：
- OA、Kappa 的已知取值与退化情形；
- Wilson 区间已知值、零分母与非法计数；
- 逐类 PA/UA/F1 与「无预测点」边界；
- 标签口径解析（人工优先、AI 回退、非法类别名、空列）；
- bootstrap 的种子可复现性与区间包住点估计；
- 结果段渲染是否带口径声明。

运行：pytest tests/test_spotcheck_stats.py -v
或：  python tests/test_spotcheck_stats.py
"""

import sys
from pathlib import Path

import numpy as np
import pandas as pd
import pytest

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "src" / "n7"))

import spotcheck_stats as st  # noqa: E402


def test_oa_and_kappa_perfect():
    pred = pd.Series([1, 1, 2, 2, 3, 3, 4, 4])
    ref = pd.Series([1, 1, 2, 2, 3, 3, 4, 4])
    assert st.overall_accuracy(pred, ref) == 1.0
    assert st.kappa_coefficient(pred, ref) == pytest.approx(1.0)


def test_kappa_known_mixed_case():
    pred = pd.Series([1, 1, 1, 1])
    ref = pd.Series([1, 1, 2, 2])
    assert st.overall_accuracy(pred, ref) == pytest.approx(0.5)
    # po=0.5，pe=0.5 → Kappa=0
    assert st.kappa_coefficient(pred, ref) == pytest.approx(0.0)


def test_kappa_degenerate_returns_nan():
    """边缘分布完全重合（pe=1）时 Kappa 为 0/0，约定返回 nan 而非 1。"""
    same = pd.Series([1, 1, 1])
    assert np.isnan(st.kappa_coefficient(same, same))
    assert st.overall_accuracy(same, same) == 1.0
    empty = pd.Series([], dtype="int64")
    with pytest.raises(ValueError):
        st.kappa_coefficient(empty, empty)


@pytest.mark.parametrize("successes,total,low,high", [
    (5, 10, 0.2366, 0.7634),
    (0, 10, 0.0, 0.2775),
    (10, 10, 0.7225, 1.0),
])
def test_wilson_known_values(successes, total, low, high):
    got_low, got_high = st.wilson_interval(successes, total)
    assert got_low == pytest.approx(low, abs=1e-3)
    assert got_high == pytest.approx(high, abs=1e-3)


def test_wilson_zero_total_and_invalid():
    low, high = st.wilson_interval(0, 0)
    assert np.isnan(low) and np.isnan(high)
    for bad in ((11, 10), (-1, 10), (1, -1)):
        with pytest.raises(ValueError):
            st.wilson_interval(*bad)


def test_confusion_table_shape_and_total():
    pred = pd.Series([1, 2, 3, 4, 1])
    ref = pd.Series([1, 2, 3, 4, 4])
    mat = st.confusion_table(pred, ref)
    assert mat.shape == (4, 4)
    assert int(mat.to_numpy().sum()) == len(ref)
    assert mat.loc["urban", "urban"] == 1
    assert mat.loc["water", "urban"] == 1


def test_per_class_absent_prediction_gives_nan_ua():
    pred = pd.Series([1, 1, 1, 1])
    ref = pd.Series([1, 1, 2, 2])
    table = st.per_class_stats(pred, ref).set_index("class_name")
    assert table.loc["urban", "UA"] == pytest.approx(0.5)
    assert table.loc["urban", "PA"] == pytest.approx(1.0)
    assert np.isnan(table.loc["vegetation", "UA"])
    assert table.loc["water", "PA"] != table.loc["water", "PA"]  # NaN


@pytest.mark.parametrize("source,expected", [("label", "label"), ("ai", "ai")])
def test_resolve_labels_explicit_source(source, expected):
    frame = pd.DataFrame({
        "rf_class_name": ["urban", "water"],
        "label_class_name": ["urban", "water"],
        "ai_class_name": ["urban", "vegetation"],
    })
    pred, ref, used = st.resolve_labels(frame, source)
    assert used == expected
    assert list(pred) == [1, 4]


def test_resolve_labels_auto_prefers_label_then_ai():
    frame = pd.DataFrame({
        "rf_class_name": ["urban", "water"],
        "label_class_name": ["urban", "water"],
        "ai_class_name": ["cropland", "vegetation"],
    })
    assert st.resolve_labels(frame, "auto")[2] == "label"
    frame["label_class_name"] = ["", ""]
    pred, ref, used = st.resolve_labels(frame, "auto")
    assert used == "ai"
    assert list(ref) == [3, 2]


def test_resolve_labels_errors():
    good = pd.DataFrame({"rf_class_name": ["urban"], "label_class_name": ["urban"]})
    with pytest.raises(ValueError):
        st.resolve_labels(good, "bad-source")
    with pytest.raises(ValueError):
        st.resolve_labels(pd.DataFrame({"rf_class_name": ["urban"]}), "label")
    with pytest.raises(ValueError):
        st.resolve_labels(pd.DataFrame({
            "rf_class_name": ["urban"], "label_class_name": ["village"]}), "label")
    with pytest.raises(ValueError):
        st.resolve_labels(pd.DataFrame({"label_class_name": ["urban"]}), "label")


def test_overall_accuracy_empty_raises():
    with pytest.raises(ValueError):
        st.overall_accuracy(pd.Series([], dtype="int64"), pd.Series([], dtype="int64"))


def test_bootstrap_reproducible_and_brackets_point_estimate():
    rng = np.random.default_rng(42)
    ref = pd.Series(rng.integers(1, 5, 200))
    pred = ref.copy()
    flip = rng.choice(200, 20, replace=False)
    pred.iloc[flip] = rng.integers(1, 5, 20)
    oa1, lo1, hi1 = st.bootstrap_oa_ci(pred, ref, n_boot=500, seed=42)
    oa2, lo2, hi2 = st.bootstrap_oa_ci(pred, ref, n_boot=500, seed=42)
    assert (oa1, lo1, hi1) == (oa2, lo2, hi2)
    assert lo1 <= oa1 <= hi1
    assert oa1 == pytest.approx(st.overall_accuracy(pred, ref))


def test_summarize_and_markdown_declare_source():
    frame = pd.DataFrame({
        "rf_class_name": ["urban", "water", "cropland", "vegetation"] * 5,
        "label_class_name": [""] * 20,
        "ai_class_name": ["urban", "water", "cropland", "vegetation"] * 5,
    })
    summary = st.summarize(frame, "auto")
    assert summary["source_used"] == "ai"
    assert summary["n_points"] == 20
    assert summary["oa"] == pytest.approx(1.0)
    text = st.render_markdown(summary, summary["source_used"])
    assert "AI 初判" in text and "不得作为核查结论" in text
    label_text = st.render_markdown(summary, "label")
    assert "人工判读" in label_text


def test_weighted_oa_equals_simple_when_weights_proportional():
    """等额配额且四类权重相等时，加权 OA 退化为逐点比例。"""
    rng = np.random.default_rng(42)
    names = {1: "urban", 2: "vegetation", 3: "cropland", 4: "water"}
    pred = np.repeat([1, 2, 3, 4], 20)
    ref = np.concatenate([[c] * 20 for c in (1, 2, 3, 4)])
    ref[rng.choice(80, 16, replace=False)] = rng.integers(1, 5, 16)
    frame = pd.DataFrame({"rf_class_name": [names[c] for c in pred],
                          "label_class_name": [names[c] for c in ref]})
    weights = {1: 0.25, 2: 0.25, 3: 0.25, 4: 0.25}
    weighted = st.weighted_summary(frame, weights, "label", n_boot=300)
    simple = st.summarize(frame, "label")
    assert weighted["oa"] == pytest.approx(simple["oa"], abs=1e-12)
    assert weighted["kappa"] == pytest.approx(simple["kappa"], abs=1e-12)


def test_weighted_summary_known_values():
    """四层齐全、权重与层内命中率已知：OA=0.4×1+0.3×0.5+0.2×1+0.1×0.5=0.8。"""
    frame = pd.DataFrame({
        "rf_class_name": ["urban"] * 2 + ["vegetation"] * 2 + ["cropland"] * 2 + ["water"] * 2,
        "label_class_name": ["urban", "urban", "vegetation", "cropland",
                             "cropland", "cropland", "water", "vegetation"],
    })
    got = st.weighted_summary(frame, {1: 0.4, 2: 0.3, 3: 0.2, 4: 0.1}, "label", n_boot=200)
    assert got["oa"] == pytest.approx(0.8, abs=1e-12)
    assert got["design"] == "stratified_area_weighted"
    rows = {r["class_name"]: r for r in got["per_class"]}
    assert rows["urban"]["UA"] == pytest.approx(1.0)
    assert rows["vegetation"]["UA"] == pytest.approx(0.5)
    assert got["weights"]["water"] == pytest.approx(0.1)
    assert got["oa_se"] > 0


def test_weighted_summary_rejects_bad_strata():
    frame = pd.DataFrame({
        "rf_class_name": ["urban"] * 2 + ["vegetation"] * 2 + ["cropland"] * 2 + ["water"] * 2,
        "label_class_name": ["urban", "urban", "vegetation", "cropland",
                             "cropland", "cropland", "water", "vegetation"],
    })
    with pytest.raises(ValueError):
        st.weighted_summary(frame, {1: 0.4, 2: 0.0, 3: 0.5, 4: 0.1}, "label", n_boot=50)
    thin = pd.DataFrame({"rf_class_name": ["urban", "vegetation", "cropland", "water"],
                         "label_class_name": ["urban", "vegetation", "cropland", "water"]})
    with pytest.raises(ValueError):
        st.weighted_summary(thin, {1: 0.4, 2: 0.3, 3: 0.2, 4: 0.1}, "label", n_boot=50)


def test_class_area_weights_from_synthetic_raster(tmp_path):
    """合成栅格：1 类 4 像元、2 类 3、3 类 2、4 类 1，0 与 255 不计入。"""
    import rasterio
    from rasterio.transform import from_origin

    arr = np.array([[1, 1, 1, 1, 0],
                    [2, 2, 2, 0, 255],
                    [3, 3, 255, 255, 255],
                    [4, 255, 255, 255, 255]], dtype="uint8")
    path = tmp_path / "synthetic_classify.tif"
    with rasterio.open(path, "w", driver="GTiff", height=4, width=5, count=1,
                       dtype="uint8", crs="EPSG:32648", nodata=255,
                       transform=from_origin(417600.0, 3399060.0, 15, 15)) as ds:
        ds.write(arr, 1)
    weights = st.class_area_weights(path)
    assert weights[1] == pytest.approx(0.4)
    assert weights[4] == pytest.approx(0.1)
    assert sum(weights.values()) == pytest.approx(1.0)
    empty = tmp_path / "empty_classify.tif"
    with rasterio.open(empty, "w", driver="GTiff", height=2, width=2, count=1,
                       dtype="uint8", crs="EPSG:32648", nodata=255,
                       transform=from_origin(0, 0, 15, 15)) as ds:
        ds.write(np.zeros((2, 2), dtype="uint8"), 1)
    with pytest.raises(ValueError):
        st.class_area_weights(empty)


def test_weighted_markdown_declares_design():
    frame = pd.DataFrame({
        "rf_class_name": ["urban"] * 2 + ["vegetation"] * 2 + ["cropland"] * 2 + ["water"] * 2,
        "label_class_name": ["urban", "urban", "vegetation", "cropland",
                             "cropland", "cropland", "water", "vegetation"],
    })
    summary = st.weighted_summary(frame, {1: 0.4, 2: 0.3, 3: 0.2, 4: 0.1}, "label", n_boot=200)
    text = st.render_markdown(summary, summary["source_used"])
    assert "Olofsson" in text and "权重" in text and "面积权重" in text


if __name__ == "__main__":
    raise SystemExit(pytest.main([__file__, "-v"]))
