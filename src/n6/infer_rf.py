"""A-N6-0：成员A RF 两期分类栅格推理。

职责：
- 读取 14 维特征堆栈，按窗口分块推理，避免整图载入；
- 14 波段任一为 NoData/非有限值的像元输出 0；
- 输出单波段 uint8、nodata=0，类别码 1—4；
- 校验 CRS、transform、尺寸、NoData、类别码与 144 个验证点。

运行：conda run -n lqy_rs python src/n6/infer_rf.py
"""

from __future__ import annotations

import hashlib
import json
import logging
from pathlib import Path

import geopandas as gpd
import joblib
import numpy as np
import pandas as pd
import rasterio
from rasterio.features import geometry_mask
from rasterio.windows import Window

ROOT = Path(__file__).resolve().parents[2]
BOUNDARY_PATH = ROOT / "data" / "raw" / "longquanyi_boundary_v1.shp"
FEATURE_PATHS = {
    1992: ROOT / "data" / "feature" / "1992_featureStack_v1_A.tif",
    2021: ROOT / "data" / "feature" / "2021_featureStack_v1_A.tif",
}
MODEL_PATHS = {
    1992: ROOT / "result" / "classify" / "model_rf_1992_v1_A.joblib",
    2021: ROOT / "result" / "classify" / "model_rf_2021_v1_A.joblib",
}
SAMPLE_PATHS = {
    1992: ROOT / "data" / "sample" / "samples_1992_v1_B.csv",
    2021: ROOT / "data" / "sample" / "samples_2021_v1_B.csv",
}
PREDICTION_PATHS = {
    1992: ROOT / "result" / "accuracy" / "validationPredictions_1992_rf_v1.1_A.csv",
    2021: ROOT / "result" / "accuracy" / "validationPredictions_2021_rf_v1.1_A.csv",
}
OUTPUT_PATHS = {
    1992: ROOT / "result" / "classify" / "classify_1992_rf_v1_A.tif",
    2021: ROOT / "result" / "classify" / "classify_2021_rf_v1_A.tif",
}
LOG_PATH = ROOT / "log" / "A-N6-0_infer_v1_A.txt"
VALIDATION_JSON = ROOT / "result" / "classify" / "validation_A-N6-0_v1_A.json"

N_BANDS = 14
NODATA = -9999.0
CLASS_CODES = (1, 2, 3, 4)
N_VALID = 144
PER_CLASS = 36


def rel(path: Path) -> str:
    """将项目内路径转为相对路径字符串。"""
    return path.resolve().relative_to(ROOT).as_posix()


def infer_block(estimator, block: np.ndarray, nodata: float = NODATA) -> np.ndarray:
    """对一个 (像元数, 14) 的块推理，返回 uint8 类别码；无效像元为 0。"""
    if block.ndim != 2 or block.shape[1] != N_BANDS:
        raise ValueError(f"块形状应为 (n, {N_BANDS})，实际为 {block.shape}")
    if block.shape[0] == 0:
        return np.zeros(0, dtype=np.uint8)
    valid = np.isfinite(block).all(axis=1) & (block != nodata).all(axis=1)
    output = np.zeros(block.shape[0], dtype=np.uint8)
    if valid.any():
        raw = np.asarray(estimator.predict(block[valid]))
        if raw.size != int(valid.sum()):
            raise ValueError("模型预测数量与有效像元数量不一致")
        if raw.min() < 0 or raw.max() > 3:
            raise ValueError("模型输出应编码为 0—3")
        output[valid] = (raw.astype(np.int16) + 1).astype(np.uint8)
    return output


def build_output_profile(src_profile: dict) -> dict:
    """由特征堆栈 profile 生成单波段 uint8 分类栅格 profile。"""
    profile = src_profile.copy()
    profile.update(count=1, dtype="uint8", nodata=0, compress="deflate")
    if profile.get("tiled"):
        profile.update(blockxsize=256, blockysize=256)
    return profile


def boundary_mask(
    boundary_path: str | Path,
    transform: rasterio.Affine,
    height: int,
    width: int,
    crs: rasterio.crs.CRS,
) -> np.ndarray:
    """将行政边界栅格化为布尔掩膜，像元中心落在边界内为 True。"""
    boundary = gpd.read_file(boundary_path)
    if boundary.crs is not None and boundary.crs != crs:
        boundary = boundary.to_crs(crs)
    return geometry_mask(
        boundary.geometry,
        out_shape=(height, width),
        transform=transform,
        invert=True,
        all_touched=False,
    )


def infer_raster(
    model_path: str | Path,
    stack_path: str | Path,
    output_path: str | Path,
    block_size: int = 512,
    boundary_path: str | Path | None = None,
) -> dict:
    """对整幅特征堆栈分块推理并写出分类栅格。"""
    estimator = joblib.load(model_path)
    if hasattr(estimator, "n_features_in_") and int(estimator.n_features_in_) != N_BANDS:
        raise ValueError(f"模型期望 {estimator.n_features_in_} 个特征，不是 {N_BANDS}")

    output_path = Path(output_path)
    output_path.parent.mkdir(parents=True, exist_ok=True)
    with rasterio.open(stack_path) as src:
        if src.count != N_BANDS:
            raise ValueError(f"特征堆栈应为 {N_BANDS} 波段，实际 {src.count}")
        profile = build_output_profile(src.profile)
        inside = None
        if boundary_path is not None:
            inside = boundary_mask(
                boundary_path, src.transform, src.height, src.width, src.crs
            )
        counts = np.zeros(5, dtype=np.int64)
        with rasterio.open(output_path, "w", **profile) as dst:
            for row_off in range(0, src.height, block_size):
                height = min(block_size, src.height - row_off)
                for col_off in range(0, src.width, block_size):
                    width = min(block_size, src.width - col_off)
                    window = Window(col_off, row_off, width, height)
                    block = src.read(window=window).reshape(src.count, -1).T
                    pred = infer_block(estimator, block)
                    if inside is not None:
                        pred[~inside[row_off:row_off + height, col_off:col_off + width].ravel()] = 0
                    dst.write(pred.reshape(height, width), 1, window=window)
                    counts += np.bincount(pred, minlength=5)

    return {
        "output": str(output_path),
        "bytes": output_path.stat().st_size,
        "md5": hashlib.md5(output_path.read_bytes()).hexdigest().upper(),
        "counts": counts.tolist(),
    }


def validate_raster(
    output_path: str | Path,
    stack_path: str | Path,
    boundary_path: str | Path | None = None,
) -> dict:
    """校验分类栅格的 CRS、transform、尺寸、NoData 与类别码。"""
    with rasterio.open(stack_path) as src, rasterio.open(output_path) as dst:
        if dst.crs != src.crs:
            raise ValueError("分类栅格 CRS 与特征堆栈不一致")
        if dst.transform != src.transform:
            raise ValueError("分类栅格 transform 与特征堆栈不一致")
        if (dst.width, dst.height) != (src.width, src.height):
            raise ValueError("分类栅格尺寸与特征堆栈不一致")
        if dst.count != 1:
            raise ValueError("分类栅格应为单波段")
        if dst.dtypes[0] != "uint8":
            raise ValueError("分类栅格应为 uint8")
        if dst.nodata != 0:
            raise ValueError("分类栅格 NoData 应为 0")

        stack = src.read()
        output = dst.read(1)
        valid = np.isfinite(stack).all(axis=0) & (stack != NODATA).all(axis=0)
        if boundary_path is not None:
            valid = valid & boundary_mask(
                boundary_path, src.transform, src.height, src.width, src.crs
            )
        if not np.all(output[~valid] == 0):
            raise AssertionError("无效像元未写 0")
        if not np.all((output[valid] >= 1) & (output[valid] <= 4)):
            raise AssertionError("有效像元存在 1—4 以外的类别码")
        counts = np.bincount(output.ravel(), minlength=5)
        if int(counts[1:].sum()) != int(valid.sum()):
            raise AssertionError("有效像元数与输出类别像元数不一致")

        return {
            "crs": str(dst.crs),
            "transform": tuple(dst.transform)[:6],
            "width": dst.width,
            "height": dst.height,
            "count": dst.count,
            "dtype": dst.dtypes[0],
            "nodata": dst.nodata,
            "valid_pixels": int(valid.sum()),
            "counts": counts.tolist(),
        }


def validate_points(
    output_path: str | Path,
    sample_path: str | Path,
    prediction_path: str | Path,
    expected_n: int | None = N_VALID,
    per_class: int | None = PER_CLASS,
) -> dict:
    """逐点核对分类栅格取值与 v1.1 逐点预测。"""
    samples = pd.read_csv(sample_path)
    valid = samples[samples["split"] == "valid"].copy()
    if expected_n is not None and len(valid) != expected_n:
        raise AssertionError(f"验证点应为 {expected_n}，实际 {len(valid)}")
    if per_class is not None:
        counts = valid["class_code"].value_counts().sort_index().tolist()
        if counts != [per_class] * 4:
            raise AssertionError(f"验证点类别分布应为每类 {per_class}，实际 {counts}")

    predictions = pd.read_csv(prediction_path)
    pred_map = dict(zip(predictions["point_id"], predictions["pred_code"]))
    mismatches: list[dict] = []
    with rasterio.open(output_path) as dst:
        for row in valid.itertuples():
            point_id = row.point_id
            if point_id not in pred_map:
                mismatches.append({"point_id": point_id, "reason": "缺少预测"})
                continue
            raster_value = int(dst.read(1)[int(row.pixel_row), int(row.pixel_col)])
            expected = int(pred_map[point_id])
            if raster_value != expected:
                mismatches.append({
                    "point_id": point_id,
                    "raster": raster_value,
                    "prediction": expected,
                })

    return {
        "n": int(len(valid)),
        "matches": int(len(valid) - len(mismatches)),
        "mismatches": mismatches[:10],
        "mismatch_count": len(mismatches),
    }


def run_period(period: int) -> dict:
    """完成一期推理、栅格校验与逐点校验。"""
    stats = infer_raster(
        MODEL_PATHS[period],
        FEATURE_PATHS[period],
        OUTPUT_PATHS[period],
        boundary_path=BOUNDARY_PATH,
    )
    raster_check = validate_raster(
        OUTPUT_PATHS[period], FEATURE_PATHS[period], boundary_path=BOUNDARY_PATH
    )
    point_check = validate_points(
        OUTPUT_PATHS[period], SAMPLE_PATHS[period], PREDICTION_PATHS[period]
    )
    if point_check["matches"] != point_check["n"]:
        raise AssertionError(f"{period} 期逐点核对未全部通过: {point_check}")
    return {
        "period": period,
        "model": rel(MODEL_PATHS[period]),
        "stack": rel(FEATURE_PATHS[period]),
        "raster": {**stats, "output": rel(OUTPUT_PATHS[period])},
        "raster_check": raster_check,
        "point_check": point_check,
    }


def main() -> None:
    LOG_PATH.parent.mkdir(parents=True, exist_ok=True)
    logging.basicConfig(
        filename=LOG_PATH,
        filemode="w",
        level=logging.INFO,
        format="%(asctime)s %(levelname)s %(message)s",
    )
    results = {}
    for period in (1992, 2021):
        result = run_period(period)
        results[str(period)] = result
        logging.info(
            "%s 期完成: 有效像元 %s，类别计数 %s，逐点 %s/%s，MD5 %s",
            period,
            result["raster_check"]["valid_pixels"],
            result["raster_check"]["counts"],
            result["point_check"]["matches"],
            result["point_check"]["n"],
            result["raster"]["md5"],
        )
    VALIDATION_JSON.parent.mkdir(parents=True, exist_ok=True)
    VALIDATION_JSON.write_text(
        json.dumps(results, ensure_ascii=False, indent=2), encoding="utf-8"
    )
    logging.info("验证 JSON 写入 %s", rel(VALIDATION_JSON))


if __name__ == "__main__":
    main()
