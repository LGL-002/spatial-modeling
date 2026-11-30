# tests/test_n2_finalize.py
# ============================================================
# N2-S5 定稿导出驱动的端到端测试（临时 CSV + 临时 14 波段栅格，
# 不依赖网络、不依赖真实大文件、不写项目 data/sample/）
# ============================================================
import sys
from pathlib import Path

import numpy as np
import pandas as pd
import pytest
import rasterio
from rasterio.transform import from_origin

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))
sys.path.insert(0, str(ROOT / "scripts"))

import n2_finalize  # noqa: E402
from src.sample.sampling import VALID_CLASS_CODES  # noqa: E402


WIDTH = HEIGHT = 12  # 12×12 像元，足够放 4 类 × 130 点
X0, Y0, RES = 500000.0, 4100000.0, 30.0


def _write_stack(tmp: Path, period: str) -> Path:
    arr = np.random.RandomState(int(period)).rand(14, HEIGHT, WIDTH).astype("float32")
    p = tmp / f"{period}_featureStack_v1_A.tif"
    with rasterio.open(p, "w", driver="GTiff", height=HEIGHT, width=WIDTH,
                       count=14, dtype="float32",
                       transform=from_origin(X0, Y0, RES, RES)) as dst:
        dst.write(arr)
    return p


def _write_review(tmp: Path, period: str, per_class: int) -> Path:
    rng = np.random.RandomState(int(period))
    rows = []
    k = 0
    for code in VALID_CLASS_CODES:
        for _ in range(per_class):
            col = rng.randint(0, WIDTH)
            row = rng.randint(0, HEIGHT)
            x = X0 + (col + 0.5) * RES
            y = Y0 - (row + 0.5) * RES
            rows.append({
                "cand_id": f"{period}_{k:05d}",
                "pixel_row": row, "pixel_col": col,
                "x_32648": x, "y_32648": y,
                "wc_value": 0, "water_prior": 0,
                "prelabel": code, "final_label": code, "note": "",
            })
            k += 1
    p = tmp / f"review_{period}_v1_B.csv"
    pd.DataFrame(rows).to_csv(p, index=False, encoding="utf-8-sig")
    return p


def _patch_dirs(monkeypatch, tmp: Path):
    monkeypatch.setattr(n2_finalize, "REVIEW_DIR", tmp)
    monkeypatch.setattr(n2_finalize, "FEATURE_DIR", tmp)


def test_check_mode_passes_when_enough(tmp_path, monkeypatch):
    _write_stack(tmp_path, "2021")
    _write_review(tmp_path, "2021", per_class=130)
    _patch_dirs(monkeypatch, tmp_path)
    n2_finalize.run("2021", check_only=True, out_dir=tmp_path, quota=120)


def test_check_mode_fails_when_short(tmp_path, monkeypatch):
    _write_review(tmp_path, "2021", per_class=50)  # 全部类都不足 120
    _patch_dirs(monkeypatch, tmp_path)
    with pytest.raises(SystemExit):
        n2_finalize.run("2021", check_only=True, out_dir=tmp_path, quota=120)


def test_full_export_correct(tmp_path, monkeypatch):
    _write_stack(tmp_path, "2021")
    _write_review(tmp_path, "2021", per_class=130)
    _patch_dirs(monkeypatch, tmp_path)
    n2_finalize.run("2021", check_only=False, out_dir=tmp_path, quota=120)

    shp = tmp_path / "samples" / "2021" / "samples_2021_v1_B.shp"
    csv = tmp_path / "samples" / "2021" / "samples_2021_v1_B.csv"
    assert shp.exists()
    assert csv.exists()

    import geopandas as gpd
    gdf = gpd.read_file(shp)
    assert len(gdf) == 480  # 4 类 × 120
    assert gdf.crs.to_epsg() == 32648
    assert (gdf["period"] == 2021).all()
    assert set(gdf["split"].unique()) == {"train", "valid"}
    for code in VALID_CLASS_CODES:
        sub = gdf[gdf["class_code"] == code]
        assert len(sub) == 120
        assert (sub["split"] == "train").sum() == 84
        assert (sub["split"] == "valid").sum() == 36
    assert gdf["point_id"].is_unique

    # CSV 与 SHP 内容一致（行数、字段）
    df = pd.read_csv(csv, encoding="utf-8")
    assert len(df) == 480
    assert set(df["split"].unique()) == {"train", "valid"}


def test_load_labeled_filters_invalid(tmp_path, monkeypatch):
    p = tmp_path / "review_2021_v1_B.csv"
    rows = []
    k = 0
    for code in VALID_CLASS_CODES:
        for _ in range(10):
            rows.append({
                "cand_id": f"v{k:03d}", "pixel_row": 0, "pixel_col": 0,
                "x_32648": 1.0, "y_32648": 2.0, "wc_value": 0,
                "water_prior": 0, "prelabel": code, "final_label": code, "note": "",
            })
            k += 1
    # 非法值 5 与空值，必须被过滤
    rows.append({"cand_id": "bad5", "pixel_row": 0, "pixel_col": 0,
                 "x_32648": 1.0, "y_32648": 2.0, "wc_value": 0,
                 "water_prior": 0, "prelabel": 5, "final_label": 5, "note": ""})
    rows.append({"cand_id": "empty", "pixel_row": 0, "pixel_col": 0,
                 "x_32648": 1.0, "y_32648": 2.0, "wc_value": 0,
                 "water_prior": 0, "prelabel": 0, "final_label": "", "note": ""})
    pd.DataFrame(rows).to_csv(p, index=False, encoding="utf-8-sig")
    _patch_dirs(monkeypatch, tmp_path)
    df = n2_finalize.load_labeled("2021")
    assert df["class_code"].isin([1, 2, 3, 4]).all()
    assert len(df) == 40  # 非法/空被过滤


def test_load_labeled_missing_file(tmp_path, monkeypatch):
    _patch_dirs(monkeypatch, tmp_path)
    with pytest.raises(FileNotFoundError):
        n2_finalize.load_labeled("1992")
