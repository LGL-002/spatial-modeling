"""A-S2 第八步：Brovey 光谱保真验收。

方法：把 15 m 融合影像重采样到 30 m 网格，在两份影像共同有效的像元中
随机抽取 500 个（random_state=42），计算 NDVI 与 NDBI 的 Pearson 相关系数
与均值相对偏差。判定口径见第 3 次纪要：相关系数不低于 0.95，偏差不超过 5%。
纯本地操作，不需要 GEE 与代理。
"""

import os
import sys
from datetime import datetime, timedelta, timezone
from pathlib import Path

_PROJ_DIR = Path(sys.prefix) / "Library" / "share" / "proj"
if _PROJ_DIR.exists():
    os.environ["PROJ_DATA"] = str(_PROJ_DIR)
    os.environ["PROJ_LIB"] = str(_PROJ_DIR)

# 本机 BLAS 多线程在 corrcoef 处崩溃，限制为单线程
os.environ.setdefault("OPENBLAS_NUM_THREADS", "1")
os.environ.setdefault("OMP_NUM_THREADS", "1")
os.environ.setdefault("MKL_NUM_THREADS", "1")

import numpy as np
import rasterio
from rasterio.warp import Resampling, reproject

PROJECT_ROOT = Path(__file__).resolve().parents[1]
DATA_DIR = PROJECT_ROOT / "data" / "processed"
BASE_FILE = DATA_DIR / "2021_L8_sr_v1_A.tif"
FUSED_FILE = DATA_DIR / "2021_L8_pan15_v1_A.tif"
LOG_FILE = PROJECT_ROOT / "log" / "A-S2_fidelity_v1_A.txt"

BANDS = ["BLUE", "GREEN", "RED", "NIR", "SWIR1", "SWIR2"]
N_SAMPLES = 500
SEED = 42
R_MIN = 0.95
BIAS_MAX = 5.0
MIN_SUM = 0.05          # 指数分母下限，剔除近零亮度像元
TZ_CN = timezone(timedelta(hours=8))

LOG_FILE.parent.mkdir(parents=True, exist_ok=True)


def log(text=""):
    stamp = datetime.now(TZ_CN).strftime("%H:%M:%S")
    line = f"[{stamp}] {text}"
    print(line, flush=True)
    with LOG_FILE.open("a", encoding="utf-8") as fh:
        fh.write(line + "\n")


def to_30m(path, ref):
    """把 15 m 影像双线性重采样到参考影像的 30 m 网格。"""
    with rasterio.open(path) as src:
        source = src.read()
        dst = np.full((src.count, ref.height, ref.width), np.nan, dtype="float32")
        reproject(
            source=source,
            destination=dst,
            src_transform=src.transform,
            src_crs=src.crs,
            dst_transform=ref.transform,
            dst_crs=ref.crs,
            resampling=Resampling.bilinear,
        )
        return dst


def pearson(x, y):
    """手算 Pearson 相关系数，避免 LAPACK 调用。"""
    xc = x - x.mean()
    yc = y - y.mean()
    denom = np.sqrt((xc * xc).sum() * (yc * yc).sum())
    return float((xc * yc).sum() / denom)


def ndvi(arr):
    nir, red = arr[3], arr[2]
    with np.errstate(invalid="ignore", divide="ignore"):
        return (nir - red) / (nir + red), nir + red


def ndbi(arr):
    swir1, nir = arr[4], arr[3]
    with np.errstate(invalid="ignore", divide="ignore"):
        return (swir1 - nir) / (swir1 + nir), swir1 + nir


def main():
    LOG_FILE.write_text("", encoding="utf-8")
    with rasterio.open(BASE_FILE) as ref:
        base = ref.read()
        log(f"基准影像 {BASE_FILE.name}：{ref.width}x{ref.height}，{ref.res[0]} m")
        fused = to_30m(FUSED_FILE, ref)
        log(f"融合影像 {FUSED_FILE.name}：重采样到 30 m 网格")

    finite = np.isfinite(base).all(axis=0) & np.isfinite(fused).all(axis=0)
    log(f"共同有效像元：{int(finite.sum())}")

    before_ndvi, s1 = ndvi(base)
    after_ndvi, s2 = ndvi(fused)
    before_ndbi, s3 = ndbi(base)
    after_ndbi, s4 = ndbi(fused)

    stable = finite & (s1 > MIN_SUM) & (s2 > MIN_SUM) & (s3 > MIN_SUM) & (s4 > MIN_SUM)
    idx = np.flatnonzero(stable)
    log(f"稳定像元：{idx.size}（NDVI/NDBI 分母均大于 {MIN_SUM}）")
    if idx.size < N_SAMPLES:
        log(f"稳定像元不足 {N_SAMPLES}，无法抽样")
        return 1

    rng = np.random.default_rng(SEED)
    pick = rng.choice(idx, size=N_SAMPLES, replace=False)
    log(f"抽样：{N_SAMPLES} 个，随机种子 {SEED}")
    log("")

    ok = True
    for name, b, a in (("NDVI", before_ndvi, after_ndvi), ("NDBI", before_ndbi, after_ndbi)):
        vb, va = b.ravel()[pick], a.ravel()[pick]
        r = pearson(vb, va)
        mb, ma = float(vb.mean()), float(va.mean())
        bias = (ma - mb) / abs(mb) * 100
        passed = r >= R_MIN and abs(bias) <= BIAS_MAX
        ok = ok and passed
        log(f"{name}: r={r:.4f}  融合前均值={mb:.4f}  融合后均值={ma:.4f}  "
            f"偏差={bias:+.2f}%  {'通过' if passed else '不通过'}")

    log("")
    log(f"判定门槛：r ≥ {R_MIN}，|偏差| ≤ {BIAS_MAX}%")
    log(f"验收结论：{'通过' if ok else '不通过'}")
    if not ok:
        log("按约定应回退：先试 Gram-Schmidt，再退 15 m 双线性重采样")
    return 0 if ok else 1


if __name__ == "__main__":
    code = 0
    try:
        code = main()
    except Exception as exc:
        log(f"[错误] {type(exc).__name__}: {exc}")
        code = 1
    sys.exit(code)
