"""N7 分类栅格转矢量模块的 pytest 用例。

覆盖：
- 正常场景：两类合成栅格 → 两个要素，面积与像元面积一致，CRS 直达 32648；
- 边界条件：单像元类、dissolve 后多部件、输出目录不存在时自动创建；
- 异常输入：全 0 栅格、缺失栅格、非法类别集合均应显式报错。

运行：pytest tests/test_classify_to_shp.py -v
或：  python tests/test_classify_to_shp.py
"""

import sys
from pathlib import Path

import numpy as np
import pytest
import rasterio
from rasterio.transform import from_origin

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "src" / "n7"))

import classify_to_shp as cts  # noqa: E402

RES = 30.0
TRANSFORM = from_origin(417600.0, 3399060.0, RES, RES)


def _write_raster(path, arr, crs="EPSG:32648", nodata=0):
    with rasterio.open(path, "w", driver="GTiff", height=arr.shape[0], width=arr.shape[1],
                       count=1, dtype="uint8", crs=crs, nodata=nodata,
                       transform=TRANSFORM) as ds:
        ds.write(arr.astype("uint8"), 1)
    return path


def test_valid_mask_excludes_zero_and_255():
    arr = np.array([[0, 1, 255], [2, 3, 4]], dtype="uint8")
    mask = cts.valid_mask(arr)
    assert mask.tolist() == [[False, True, False], [True, True, True]]


def test_raster_to_vector_normal(tmp_path):
    """1 类 4 像元、2 类 5 像元，0 与 255 不计；面积 = 9×900 m² = 0.0081 km²。"""
    arr = np.array([[1, 1, 0, 255],
                    [1, 1, 0, 255],
                    [2, 2, 2, 255],
                    [0, 2, 2, 255]], dtype="uint8")
    raster = _write_raster(tmp_path / "cls.tif", arr)
    out = tmp_path / "nested" / "dir" / "classify_1992_rf_v1_A.shp"
    gdf = cts.raster_to_vector(raster, out)
    assert out.exists() and (tmp_path / "nested" / "dir" / "classify_1992_rf_v1_A.dbf").exists()
    assert sorted(gdf["class_code"].tolist()) == [1, 2]
    assert sorted(gdf["class_name"].tolist()) == ["urban", "vegetation"]
    assert gdf.crs.to_epsg() == 32648
    assert gdf["area_km2"].sum() == pytest.approx(9 * RES * RES / 1e6, abs=1e-9)
    assert not set(gdf["class_code"]).intersection({0, 255})


def test_dissolve_merges_separate_patches(tmp_path):
    """同类两块不相邻，dissolve 后应为 1 个要素（多部件）。"""
    arr = np.array([[1, 0, 0, 1],
                    [1, 0, 0, 1],
                    [0, 0, 0, 0],
                    [0, 2, 2, 0]], dtype="uint8")
    raster = _write_raster(tmp_path / "cls.tif", arr)
    gdf = cts.raster_to_vector(raster, tmp_path / "out" / "cls.shp")
    urban = gdf[gdf["class_code"] == 1].iloc[0]
    assert urban["n_patch"] == 2
    assert urban.geometry.geom_type in ("Polygon", "MultiPolygon")
    assert len(getattr(urban.geometry, "geoms", [urban.geometry])) == 2
    assert len(gdf) == 2


def test_single_pixel_class(tmp_path):
    arr = np.zeros((5, 5), dtype="uint8")
    arr[2, 2] = 4
    raster = _write_raster(tmp_path / "cls.tif", arr)
    gdf = cts.raster_to_vector(raster, tmp_path / "cls.shp")
    assert len(gdf) == 1 and gdf.iloc[0]["class_name"] == "water"
    assert gdf.iloc[0]["area_km2"] == pytest.approx(RES * RES / 1e6)


def test_all_nodata_raises(tmp_path):
    raster = _write_raster(tmp_path / "cls.tif", np.zeros((4, 4), dtype="uint8"))
    with pytest.raises(ValueError):
        cts.raster_to_vector(raster, tmp_path / "cls.shp")


def test_missing_raster_raises(tmp_path, monkeypatch):
    monkeypatch.setitem(cts.PERIOD_RASTERS, "1992", tmp_path / "not_exist.tif")
    with pytest.raises(FileNotFoundError):
        cts.build(("1992",), tmp_path / "out")


@pytest.mark.parametrize("classes", [(), (9, 10)])
def test_invalid_classes_raise(tmp_path, classes):
    arr = np.array([[1, 2], [3, 4]], dtype="uint8")
    raster = _write_raster(tmp_path / "cls.tif", arr)
    with pytest.raises(ValueError):
        cts.raster_to_vector(raster, tmp_path / "cls.shp", classes=classes)


def test_dissolve_without_geoms_raises():
    with pytest.raises(ValueError):
        cts.dissolve_by_class({1: [], 2: [], 3: [], 4: []}, "EPSG:32648")


if __name__ == "__main__":
    raise SystemExit(pytest.main([__file__, "-v"]))
