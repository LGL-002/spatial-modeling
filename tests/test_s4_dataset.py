"""A-S4 数据装载模块的 pytest 用例。

覆盖：
- 正常场景：14 维抽取、波段顺序、train/valid 切分；
- 边界条件：最后一行/列、负行列、重复点；
- 异常输入：缺字段、非法类别、非法划分、期次不符、NoData、越界、CRS/波段错误。

运行：pytest tests/test_s4_dataset.py -v
或：  python tests/test_s4_dataset.py
"""

import sys
from pathlib import Path

import numpy as np
import pandas as pd
import pytest
import rasterio
from rasterio.transform import from_origin

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "src" / "models"))

from s4_dataset import (BAND_NAMES, CENTER_TOLERANCE_M, NODATA,  # noqa: E402
                        extract_features, load_samples, split_dataset,
                        validate_raster)

TRANSFORM = from_origin(500000.0, 3400000.0, 30.0, 30.0)
HEIGHT, WIDTH = 4, 5


def write_stack(path, data=None, descriptions=None, crs="EPSG:32648", nodata=NODATA):
    """写合成 14 波段栅格。"""
    if data is None:
        data = np.arange(14 * HEIGHT * WIDTH, dtype=np.float32).reshape(14, HEIGHT, WIDTH)
    count = data.shape[0]
    with rasterio.open(
        path, "w", driver="GTiff", height=HEIGHT, width=WIDTH, count=count,
        dtype="float32", crs=crs, transform=TRANSFORM, nodata=nodata,
    ) as ds:
        ds.write(data.astype(np.float32))
        for i in range(1, count + 1):
            name = BAND_NAMES[i - 1] if descriptions is None else descriptions[i - 1]
            ds.set_band_description(i, name)
    return data


def make_samples(points, period=1992):
    """points: (point_id, row, col, class_code, split)。"""
    names = {1: "urban", 2: "vegetation", 3: "cropland", 4: "water"}
    rows = [item[1] for item in points]
    cols = [item[2] for item in points]
    return pd.DataFrame({
        "point_id": [item[0] for item in points],
        "class_code": [item[3] for item in points],
        "class_name": [names[item[3]] for item in points],
        "period": [period] * len(points),
        "split": [item[4] for item in points],
        "pixel_row": rows,
        "pixel_col": cols,
        "x_32648": [TRANSFORM.c + (c + 0.5) * TRANSFORM.a for c in cols],
        "y_32648": [TRANSFORM.f + (r + 0.5) * TRANSFORM.e for r in rows],
    })


@pytest.fixture
def stack_path(tmp_path):
    return tmp_path / "stack.tif"


def test_extract_features_normal(stack_path):
    """正常场景：按行列抽出的 14 维值与栅格一致。"""
    data = write_stack(stack_path)
    points = [
        ("p1", 0, 0, 1, "train"),
        ("p2", 1, 1, 2, "train"),
        ("p3", 2, 2, 3, "valid"),
        ("p4", 3, 3, 4, "valid"),
    ]
    samples = make_samples(points)
    dataset = extract_features(stack_path, samples)
    assert dataset.X.shape == (4, 14)
    assert dataset.band_names == BAND_NAMES
    assert dataset.max_center_error_m <= CENTER_TOLERANCE_M
    for i, (_, row, col, _, _) in enumerate(points):
        assert np.allclose(dataset.X[i], data[:, row, col])


def test_extract_features_last_pixel(stack_path):
    """边界条件：最后一行、最后一列可正常抽取。"""
    write_stack(stack_path)
    samples = make_samples([("p1", HEIGHT - 1, WIDTH - 1, 1, "train")])
    dataset = extract_features(stack_path, samples)
    assert dataset.X.shape == (1, 14)


def test_extract_features_out_of_bounds(stack_path):
    """边界条件：行列越界应抛出 ValueError。"""
    write_stack(stack_path)
    samples = make_samples([("p1", HEIGHT, 0, 1, "train")])
    with pytest.raises(ValueError, match="越界"):
        extract_features(stack_path, samples)


def test_extract_features_nodata(stack_path):
    """异常输入：样本落在 -9999 应显式报错。"""
    data = np.arange(14 * HEIGHT * WIDTH, dtype=np.float32).reshape(14, HEIGHT, WIDTH)
    data[0, 1, 1] = NODATA
    write_stack(stack_path, data=data)
    samples = make_samples([("p1", 1, 1, 1, "train")])
    with pytest.raises(ValueError, match="-9999"):
        extract_features(stack_path, samples)


def test_extract_features_center_mismatch(stack_path):
    """异常输入：x/y 与像元中心偏差超限应报错。"""
    write_stack(stack_path)
    samples = make_samples([("p1", 1, 1, 1, "train")])
    samples.loc[0, "x_32648"] += 10.0
    with pytest.raises(ValueError, match="偏差超限"):
        extract_features(stack_path, samples)


def test_load_samples_normal(tmp_path):
    """正常场景：字段合法时读取成功。"""
    samples = make_samples([
        ("p1", 0, 0, 1, "train"),
        ("p2", 1, 1, 2, "valid"),
    ])
    csv = tmp_path / "samples.csv"
    samples.to_csv(csv, index=False)
    loaded = load_samples(csv, period=1992)
    assert len(loaded) == 2
    assert loaded["pixel_row"].dtype == np.int64
    assert loaded["period"].iloc[0] == 1992


def test_load_samples_missing_column(tmp_path):
    """异常输入：缺字段应报错。"""
    samples = make_samples([("p1", 0, 0, 1, "train")]).drop(columns=["split"])
    csv = tmp_path / "samples.csv"
    samples.to_csv(csv, index=False)
    with pytest.raises(ValueError, match="缺少字段"):
        load_samples(csv)


@pytest.mark.parametrize("bad_code", [0, 5, -1])
def test_load_samples_invalid_class(tmp_path, bad_code):
    """异常输入：非法 class_code 应报错。"""
    samples = make_samples([("p1", 0, 0, 1, "train")])
    samples.loc[0, "class_code"] = bad_code
    csv = tmp_path / "samples.csv"
    samples.to_csv(csv, index=False)
    with pytest.raises(ValueError, match="class_code"):
        load_samples(csv)


def test_load_samples_class_name_mismatch(tmp_path):
    """异常输入：class_name 与 class_code 不一致应报错。"""
    samples = make_samples([("p1", 0, 0, 1, "train")])
    samples.loc[0, "class_name"] = "vegetation"
    csv = tmp_path / "samples.csv"
    samples.to_csv(csv, index=False)
    with pytest.raises(ValueError, match="class_name"):
        load_samples(csv)


@pytest.mark.parametrize("bad_split", ["test", "TRAIN", ""])
def test_load_samples_invalid_split(tmp_path, bad_split):
    """异常输入：非法 split 应报错。"""
    samples = make_samples([("p1", 0, 0, 1, "train")])
    samples.loc[0, "split"] = bad_split
    csv = tmp_path / "samples.csv"
    samples.to_csv(csv, index=False)
    with pytest.raises(ValueError, match="split"):
        load_samples(csv)


def test_load_samples_period_mismatch(tmp_path):
    """异常输入：期次与期望不符应报错。"""
    samples = make_samples([("p1", 0, 0, 1, "train")], period=1992)
    csv = tmp_path / "samples.csv"
    samples.to_csv(csv, index=False)
    with pytest.raises(ValueError, match="期次"):
        load_samples(csv, period=2021)


def test_load_samples_duplicate_point_id(tmp_path):
    """异常输入：point_id 重复应报错。"""
    samples = make_samples([
        ("p1", 0, 0, 1, "train"),
        ("p1", 1, 1, 2, "valid"),
    ])
    csv = tmp_path / "samples.csv"
    samples.to_csv(csv, index=False)
    with pytest.raises(ValueError, match="point_id"):
        load_samples(csv)


def test_load_samples_negative_row(tmp_path):
    """边界条件：负行列应报错。"""
    samples = make_samples([("p1", 0, 0, 1, "train")])
    samples.loc[0, "pixel_row"] = -1
    csv = tmp_path / "samples.csv"
    samples.to_csv(csv, index=False)
    with pytest.raises(ValueError, match="不得为负"):
        load_samples(csv)


def test_split_dataset_counts(stack_path):
    """正常场景：train/valid 切分数量与字段一致。"""
    write_stack(stack_path)
    samples = make_samples([
        ("p1", 0, 0, 1, "train"),
        ("p2", 1, 1, 2, "train"),
        ("p3", 2, 2, 3, "valid"),
        ("p4", 3, 3, 4, "valid"),
    ])
    dataset = extract_features(stack_path, samples)
    X_train, y_train = split_dataset(dataset, "train")
    X_valid, y_valid = split_dataset(dataset, "valid")
    assert X_train.shape == (2, 14) and X_valid.shape == (2, 14)
    assert y_train.tolist() == [1, 2] and y_valid.tolist() == [3, 4]


def test_split_dataset_unknown(stack_path):
    """异常输入：未知划分应报错。"""
    write_stack(stack_path)
    dataset = extract_features(stack_path, make_samples([("p1", 0, 0, 1, "train")]))
    with pytest.raises(ValueError, match="未知划分"):
        split_dataset(dataset, "test")


def test_validate_raster_wrong_band_count(tmp_path):
    """异常输入：波段数不是 14 应报错。"""
    path = tmp_path / "stack13.tif"
    data = np.zeros((13, HEIGHT, WIDTH), dtype=np.float32)
    write_stack(path, data=data, descriptions=BAND_NAMES[:13])
    with pytest.raises(ValueError, match="波段数"):
        validate_raster(path)


def test_validate_raster_wrong_band_order(tmp_path):
    """异常输入：波段顺序不符应报错。"""
    path = tmp_path / "stack_bad_order.tif"
    descriptions = list(BAND_NAMES)
    descriptions[0], descriptions[1] = descriptions[1], descriptions[0]
    write_stack(path, descriptions=descriptions)
    with pytest.raises(ValueError, match="波段顺序"):
        validate_raster(path)


def test_validate_raster_wrong_crs(tmp_path):
    """异常输入：CRS 不是 EPSG:32648 应报错。"""
    path = tmp_path / "stack_bad_crs.tif"
    write_stack(path, crs="EPSG:4326")
    with pytest.raises(ValueError, match="CRS"):
        validate_raster(path)


if __name__ == "__main__":
    sys.exit(pytest.main([__file__, "-v"]))
