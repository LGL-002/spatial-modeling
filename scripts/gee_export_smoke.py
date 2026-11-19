# scripts/gee_export_smoke.py
# ============================================================
# GEE 导出闭环冒烟：GEE 计算 → 导出 → 下载 → 本地 rasterio 断言
# 依据：AGENTS.md §五"N1 前须完成：GEE 导出闭环验证"
# 用法（先手动打开代理客户端）：
#   $env:HTTPS_PROXY="http://127.0.0.1:7897"
#   E:/MiniForge/envs/spatial-modeling/python.exe scripts/gee_export_smoke.py
# 产物：log/gee_export_smoke_v1_B.log、log/A-S0_exportSmoke_v1_B.tif
# 退出码：0 = 闭环通过；1 = 失败
# 说明：数据集标识与波段名沿用 Landsat C2 L2 官方命名，使用前需人工核对。
# ============================================================
from __future__ import annotations

import argparse
import datetime
import os
import sys
import time
import pathlib

_PROJECT_ROOT = pathlib.Path(__file__).resolve().parent.parent
if str(_PROJECT_ROOT) not in sys.path:
    sys.path.insert(0, str(_PROJECT_ROOT))

LOG_DIR = _PROJECT_ROOT / "log"
OUT_TIF = LOG_DIR / "A-S0_exportSmoke_v1_B.tif"
LOG_PATH = LOG_DIR / "gee_export_smoke_v1_B.log"

RECORDS: list[str] = []


def log(msg: str) -> None:
    """同时输出到控制台与日志缓冲。"""
    print(msg)
    RECORDS.append(msg)


def parse_args() -> argparse.Namespace:
    p = argparse.ArgumentParser(description="GEE 导出闭环冒烟")
    p.add_argument("--proxy", default="http://127.0.0.1:7897",
                   help="本地代理地址；置空字符串表示不走代理")
    p.add_argument("--bbox", nargs=4, type=float,
                   default=[104.30, 30.55, 104.32, 30.57],
                   metavar=("LON_MIN", "LAT_MIN", "LON_MAX", "LAT_MAX"))
    p.add_argument("--scale", type=int, default=30)
    p.add_argument("--crs", default="EPSG:32648")
    p.add_argument("--timeout", type=int, default=600, help="Drive 任务轮询超时（秒）")
    p.add_argument("--no-drive", action="store_true", help="只验路线B，跳过 toDrive 任务")
    return p.parse_args()


def setup_proxy(proxy: str) -> None:
    """把代理写入进程环境变量，供 ee/requests 使用（不落盘、不入库）。"""
    if not proxy:
        log("[代理] 走直连（未设置 HTTPS_PROXY）")
        return
    os.environ["HTTPS_PROXY"] = proxy
    os.environ["HTTP_PROXY"] = proxy
    log(f"[代理] 已设置 HTTPS_PROXY={proxy}")


def build_image(ee, bbox):
    """研究区内一小块 2021 期 Landsat 8 C2 L2 影像（2 波段，够冒烟即可）。"""
    region = ee.Geometry.Rectangle(bbox)
    col = (ee.ImageCollection("LANDSAT/LC08/C02/T1_L2")
           .filterDate("2021-01-01", "2021-02-10")
           .filterBounds(region)
           .sort("CLOUD_COVER"))
    n = int(col.size().getInfo())
    if n == 0:
        raise RuntimeError("研究区内该时窗无可用影像，请放宽日期或检查数据集标识")
    img = col.first().select(["SR_B4", "SR_B5"])
    log(f"[影像] 候选 {n} 景，取云量最低一景；波段 SR_B4/SR_B5（需人工核对）")
    return img, region


def route_download(ee, img, region, scale: int, crs: str) -> pathlib.Path:
    """路线 B：getDownloadURL 直取小图，实现无人工下载的闭环。"""
    import requests
    import rasterio

    log("[路线B] getDownloadURL 直取 GeoTIFF ...")
    url = img.getDownloadURL({
        "region": region,
        "scale": scale,
        "crs": crs,
        "format": "GEO_TIFF",
    })
    LOG_DIR.mkdir(exist_ok=True)
    proxies = {"http": os.environ.get("HTTP_PROXY"), "https": os.environ.get("HTTPS_PROXY")}
    proxies = {k: v for k, v in proxies.items() if v} or None
    r = requests.get(url, timeout=180, proxies=proxies)
    r.raise_for_status()
    OUT_TIF.write_bytes(r.content)
    log(f"[路线B] 已下载 {OUT_TIF.name}，{OUT_TIF.stat().st_size} 字节")

    with rasterio.open(OUT_TIF) as ds:
        assert ds.count == 2, f"波段数应为 2，实际 {ds.count}"
        assert ds.res == (float(scale), float(scale)), f"分辨率异常：{ds.res}"
        # GEE 导出的 GeoTIFF WKT 常缺 EPSG authority 码，to_epsg() 可能为 None，故用 pyproj 兜底
        from pyproj import CRS
        epsg = ds.crs.to_epsg() or CRS.from_wkt(ds.crs.to_wkt()).to_epsg()
        assert epsg == 32648, f"坐标系异常：{ds.crs}"
        data = ds.read(1)
        assert data.size > 0 and (data != ds.nodata).any(), "影像全为 NoData"
        log(f"[断言] EPSG={epsg} | res={ds.res} | bands={ds.count} "
            f"| bounds={tuple(round(v, 1) for v in ds.bounds)}")
    return OUT_TIF


def route_drive(ee, img, region, scale: int, crs: str, timeout: int) -> dict:
    """路线 A：toDrive 任务，验证正式导出通道可用（需人工到 Drive 取件）。"""
    log("[路线A] 提交 toDrive 任务 ...")
    task = ee.batch.Export.image.toDrive(
        image=img, description="exportSmoke",
        folder="GEE_LQY", fileNamePrefix="A-S0_exportSmoke_v1_B",
        region=region, scale=scale, crs=crs, maxPixels=1e8,
    )
    task.start()
    tid = task.id
    log(f"[路线A] task_id={tid}")

    t0 = time.time()
    state = "UNKNOWN"
    while time.time() - t0 < timeout:
        st = task.status()
        state = st.get("state", "UNKNOWN")
        if state in ("COMPLETED", "FAILED", "CANCELLED"):
            break
        time.sleep(15)
    err = task.status().get("error_message", "")
    log(f"[路线A] state={state} 耗时={time.time() - t0:.0f}s"
        + (f" error={err}" if err else ""))
    return {"task_id": tid, "state": state, "error": err}


def main() -> int:
    args = parse_args()
    setup_proxy(args.proxy)
    from src.gee.gee_init import PROJECT_ID, init_ee
    ee = init_ee()
    log(f"[初始化] GEE ok，project={PROJECT_ID}")

    ok = True
    img, region = build_image(ee, args.bbox)
    try:
        route_download(ee, img, region, args.scale, args.crs)
    except Exception as e:  # 路线B 失败不掩盖，记录后继续验路线A
        ok = False
        log(f"[路线B] 失败：{type(e).__name__}: {e}")

    drive = {"state": "SKIPPED", "task_id": "-"}
    if not args.no_drive:
        drive = route_drive(ee, img, region, args.scale, args.crs, args.timeout)
        if drive["state"] != "COMPLETED":
            ok = False
    else:
        log("[路线A] 已按 --no-drive 跳过")

    LOG_DIR.mkdir(exist_ok=True)
    ts = datetime.datetime.now().strftime("%Y-%m-%d %H:%M:%S")
    with open(LOG_PATH, "a", encoding="utf-8") as f:
        f.write(f"\n## GEE 导出闭环冒烟 — {ts}\n\n")
        f.write(f"- bbox={args.bbox} scale={args.scale} crs={args.crs}\n")
        for line in RECORDS:
            f.write(f"- {line}\n")
        f.write(f"- 结论：{'通过' if ok else '未通过'}\n")

    log(f"[结论] {'通过' if ok else '未通过'}；日志 → {LOG_PATH}")
    return 0 if ok else 1


if __name__ == "__main__":
    sys.exit(main())
