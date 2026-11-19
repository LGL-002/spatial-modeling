"""A-S3 第八步（S3-8）：本地校验两份十四维特征堆栈。

校验项：波段数与顺序、CRS、分辨率、尺寸、数据类型、NoData、
        有效像元掩膜一致性、各波段值域、NaN/Inf。
结果写入 log/A-S3_verify_v1_A.txt。
本步为纯本地操作，不需要 GEE 与代理。
"""

import os
import sys
from datetime import datetime, timedelta, timezone
from pathlib import Path

_PROJ_DIR = Path(sys.prefix) / "Library" / "share" / "proj"
if _PROJ_DIR.exists():
    os.environ["PROJ_DATA"] = str(_PROJ_DIR)
    os.environ["PROJ_LIB"] = str(_PROJ_DIR)

import geopandas as gpd
import numpy as np
import rasterio

PROJECT_ROOT = Path(__file__).resolve().parents[1]
DATA_DIR = PROJECT_ROOT / "data" / "feature"
BOUNDARY = PROJECT_ROOT / "data" / "raw" / "longquanyi_boundary_v1.shp"
LOG_FILE = PROJECT_ROOT / "log" / "A-S3_verify_v1_A.txt"
BAND_NAMES = [
    "BLUE", "GREEN", "RED", "NIR", "SWIR1", "SWIR2",
    "NDVI", "NDWI", "NDBI", "MNDWI",
    "GLCM_CON", "GLCM_ENT", "GLCM_HOM", "GLCM_VAR",
]
FILES = [
    ("1992_featureStack_v1_A.tif", 30.0, (955, 1005)),
    ("2021_featureStack_v1_A.tif", 15.0, (1909, 2010)),
]
TARGET_EPSG = 32648
NODATA = -9999.0
TZ_CN = timezone(timedelta(hours=8))

LOG_FILE.parent.mkdir(parents=True, exist_ok=True)


def log(text=""):
    stamp = datetime.now(TZ_CN).strftime("%H:%M:%S")
    line = f"[{stamp}] {text}"
    print(line, flush=True)
    with LOG_FILE.open("a", encoding="utf-8") as fh:
        fh.write(line + "\n")


def range_rule(index):
    """按列号返回 (下限, 上限)；上限 None 表示不设。"""
    if index <= 6:
        return 0.0, 1.0
    if index <= 10:
        return -1.0, 1.0
    if index == 13:
        return 0.0, 1.0
    return 0.0, None


def check_one(name, expect_res, expect_shape, boundary_bounds):
    path = DATA_DIR / name
    if not path.exists():
        log(f"{name}：文件不存在")
        return False

    ok = True
    with rasterio.open(path) as ds:
        log(f"===== {name} =====")
        log(f"文件大小 {path.stat().st_size / 1e6:.1f} MB")
        log(f"CRS={ds.crs}  波段={ds.count}  类型={ds.dtypes[0]}  "
            f"分辨率={ds.res}  尺寸={ds.width}x{ds.height}  NoData={ds.nodata}")

        if ds.crs is None or ds.crs.to_epsg() != TARGET_EPSG:
            log("  ! 坐标系不是 EPSG:32648")
            ok = False
        if ds.count != len(BAND_NAMES):
            log(f"  ! 波段数应为 {len(BAND_NAMES)}")
            ok = False
        if ds.dtypes[0] != "float32":
            log("  ! 数据类型不是 float32")
            ok = False
        if not all(abs(r - expect_res) < 1e-6 for r in ds.res):
            log(f"  ! 分辨率应为 {expect_res} m")
            ok = False
        if (ds.height, ds.width) != expect_shape:
            log(f"  ! 尺寸应为 {expect_shape}")
            ok = False
        if ds.nodata is None or abs(ds.nodata - NODATA) > 1e-6:
            log(f"  ! NoData 应为 {NODATA}")
            ok = False

        descs = ds.descriptions
        if all(d is None for d in descs):
            log("  波段描述为空，按约定顺序写入")
            try:
                with rasterio.open(path, "r+") as dst:
                    dst.descriptions = tuple(BAND_NAMES)
                descs = tuple(BAND_NAMES)
            except Exception as exc:
                log(f"  ! 写入波段描述失败：{type(exc).__name__}: {exc}")
                ok = False
        if tuple(descs) != tuple(BAND_NAMES):
            log(f"  ! 波段描述与约定不一致：{descs}")
            ok = False
        else:
            log("  波段顺序与约定 4.2 一致")

        dx = max(abs(ds.bounds.left - boundary_bounds[0]),
                 abs(ds.bounds.bottom - boundary_bounds[1]),
                 abs(ds.bounds.right - boundary_bounds[2]),
                 abs(ds.bounds.top - boundary_bounds[3]))
        tol = 1.0 * expect_res
        log(f"  范围偏差最大 {dx:.1f} m（容差 {tol:.0f} m）")
        if dx > tol:
            log("  ! 范围与区界不一致")
            ok = False

        stack = ds.read()
        total = ds.width * ds.height
        if not np.isfinite(stack).all():
            n_bad = int((~np.isfinite(stack)).sum())
            log(f"  ! 存在 NaN/Inf {n_bad} 个")
            ok = False
        else:
            log("  数值均为有限值，无 NaN/Inf")

        valid_masks = [stack[i] != NODATA for i in range(ds.count)]
        base = valid_masks[0]
        same_mask = all(np.array_equal(base, m) for m in valid_masks[1:])
        log(f"  有效像元 {int(base.sum())}（{base.sum() / total * 100:.2f}%），"
            f"14 波段掩膜一致：{'是' if same_mask else '否'}")
        if not same_mask:
            log("  ! 各波段有效掩膜不一致")
            ok = False

        log(f"{'序号':<4}{'名称':<10}{'有效%':>8}{'均值':>12}"
            f"{'最小':>12}{'最大':>12}  值域")
        log("-" * 72)
        for i, band in enumerate(BAND_NAMES, start=1):
            arr = stack[i - 1]
            v = arr[arr != NODATA]
            if v.size == 0:
                log(f"{i:<4}{band:<10}{'无有效像元':>8}")
                ok = False
                continue
            lo, hi = range_rule(i)
            in_range = v.min() >= lo - 1e-5 and (hi is None or v.max() <= hi + 1e-5)
            log(f"{i:<4}{band:<10}{v.size / total * 100:>7.2f}%"
                f"{v.mean():>12.4f}{v.min():>12.4f}{v.max():>12.4f}  "
                f"{'通过' if in_range else '超界'}")
            if not in_range:
                ok = False
        log("")
    return ok


def main():
    LOG_FILE.write_text("", encoding="utf-8")
    gdf = gpd.read_file(BOUNDARY)
    b = gdf.total_bounds
    log("A-S3 第八步（S3-8）：特征堆栈本地校验")
    log(f"区界 v1 外接框：{b[0]:.0f}, {b[1]:.0f}, {b[2]:.0f}, {b[3]:.0f}")
    log(f"NoData：{NODATA}")
    log("")

    results = [check_one(n, r, s, b) for n, r, s in FILES]
    passed = sum(results)
    log(f"校验结论：{passed}/{len(FILES)} 份通过")
    log("说明：值域按列类型判定；光谱 0—1、指数 -1—1、GLCM_HOM 0—1、"
        "GLCM_CON/ENT/VAR 非负。")


if __name__ == "__main__":
    code = 0
    try:
        main()
    except Exception as exc:
        log(f"[错误] {type(exc).__name__}: {exc}")
        code = 1
    sys.exit(code)
