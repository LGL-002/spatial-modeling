"""A-S2 第七步：本地校验三份栅格。

校验项：坐标系、波段数、分辨率、数据类型、NoData、范围与区界一致性、
有效像元比例、各波段数值量级。结果写入 log/A-S2_verify_v1_A.txt。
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

import numpy as np
import geopandas as gpd
import rasterio

PROJECT_ROOT = Path(__file__).resolve().parents[1]
DATA_DIR = PROJECT_ROOT / "data" / "processed"
BOUNDARY = PROJECT_ROOT / "data" / "raw" / "longquanyi_boundary_v1.shp"
LOG_FILE = PROJECT_ROOT / "log" / "A-S2_verify_v1_A.txt"
BANDS = ["BLUE", "GREEN", "RED", "NIR", "SWIR1", "SWIR2"]

FILES = [
    ("1992_L5_sr_v1_A.tif", 30.0),
    ("2021_L8_sr_v1_A.tif", 30.0),
    ("2021_L8_pan15_v1_A.tif", 15.0),
]
TARGET_EPSG = 32648
TOL_PIXELS = 1.0
TZ_CN = timezone(timedelta(hours=8))

LOG_FILE.parent.mkdir(parents=True, exist_ok=True)


def log(text=""):
    stamp = datetime.now(TZ_CN).strftime("%H:%M:%S")
    line = f"[{stamp}] {text}"
    print(line, flush=True)
    with LOG_FILE.open("a", encoding="utf-8") as fh:
        fh.write(line + "\n")


def check_one(name, expect_res, boundary_bounds):
    path = DATA_DIR / name
    if not path.exists():
        log(f"{name}：文件不存在")
        return False

    ok = True
    with rasterio.open(path) as ds:
        crs_ok = ds.crs is not None and ds.crs.to_epsg() == TARGET_EPSG
        bands_ok = ds.count == len(BANDS)
        res_ok = all(abs(r - expect_res) < 1e-6 for r in ds.res)
        dtype_ok = ds.dtypes[0] in ("float32", "float64")
        log(f"===== {name} =====")
        log(f"CRS={ds.crs}  波段={ds.count}  分辨率={ds.res}  类型={ds.dtypes[0]}  "
            f"尺寸={ds.width}x{ds.height}  NoData={ds.nodata}")
        if not crs_ok:
            log("  ! 坐标系不是 EPSG:32648")
            ok = False
        if not bands_ok:
            log(f"  ! 波段数应为 {len(BANDS)}")
            ok = False
        if not res_ok:
            log(f"  ! 分辨率应为 {expect_res} m")
            ok = False
        if not dtype_ok:
            log("  ! 数据类型不是 float")
            ok = False

        dx = max(abs(ds.bounds.left - boundary_bounds[0]),
                 abs(ds.bounds.bottom - boundary_bounds[1]),
                 abs(ds.bounds.right - boundary_bounds[2]),
                 abs(ds.bounds.top - boundary_bounds[3]))
        tol = TOL_PIXELS * expect_res
        log(f"范围偏差最大 {dx:.1f} m（容差 {tol:.0f} m）")
        if dx > tol:
            log("  ! 范围与区界不一致")
            ok = False

        total = ds.width * ds.height
        for idx, band in enumerate(BANDS, start=1):
            arr = ds.read(idx, masked=False)
            # GEE 导出的无效值为 NaN，文件未写 nodata 标记
            valid = np.isfinite(arr)
            n = int(valid.sum())
            if n == 0:
                log(f"  {band}: 无有效像元")
                ok = False
                continue
            data = arr[valid]
            log(f"  {band}: 有效 {n / total * 100:5.2f}%  均值 {data.mean():7.4f}  "
                f"最小 {data.min():7.4f}  最大 {data.max():7.4f}")
        log("")
    return ok


def main():
    LOG_FILE.write_text("", encoding="utf-8")
    gdf = gpd.read_file(BOUNDARY)
    b = gdf.total_bounds
    log(f"区界 v1 外接框：{b[0]:.0f}, {b[1]:.0f}, {b[2]:.0f}, {b[3]:.0f}")

    results = [check_one(n, r, b) for n, r in FILES]
    passed = sum(results)
    log(f"校验结论：{passed}/{len(FILES)} 份通过")
    return 0 if passed == len(FILES) else 1


if __name__ == "__main__":
    code = 0
    try:
        code = main()
    except Exception as exc:
        log(f"[错误] {type(exc).__name__}: {exc}")
        code = 1
    sys.exit(code)
