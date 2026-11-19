"""A-S2 第五步：提交三个导出任务到 Drive 并轮询至完成。

任务：
- 1992_L5_sr_v1_A.tif      30 m，六波段，1992 期合成
- 2021_L8_sr_v1_A.tif      30 m，六波段，2021 期融合前基准
- 2021_L8_pan15_v1_A.tif   15 m，六波段，2021 期 Brovey 融合

导出统一 EPSG:32648、float32、NoData -9999、边界为区界 v1 面。
Drive 已有同名文件时跳过提交，保证可重复运行。
运行前需设置 GEE_PROJECT 与 HTTPS_PROXY。
"""

import os
import sys
import time
from datetime import datetime, timezone, timedelta
from pathlib import Path

_PROJ_DIR = Path(sys.prefix) / "Library" / "share" / "proj"
if _PROJ_DIR.exists():
    os.environ["PROJ_DATA"] = str(_PROJ_DIR)
    os.environ["PROJ_LIB"] = str(_PROJ_DIR)

import ee
import geopandas as gpd

PROJECT_ROOT = Path(__file__).resolve().parents[2]
sys.path.insert(0, str(PROJECT_ROOT / "src" / "gee"))
from gee_init import get_project_id  # noqa: E402
from export_check import find_drive_file, get_drive_service  # noqa: E402
from s2_compose import build_composite, load_region  # noqa: E402
from s2_brovey import build_brovey, build_pan, compute_gain  # noqa: E402

BOUNDARY = PROJECT_ROOT / "data" / "raw" / "longquanyi_boundary_v1.shp"
LOG_FILE = PROJECT_ROOT / "log" / "A-S2_export_v1_A.txt"
DRIVE_FOLDER = "GEE_LQY"  # 2026-11-19 与成员B 统一；历史文件仍在 Drive/lqy_task3
MAX_WAIT_SECONDS = 2700
POLL_INTERVAL = 30
TZ_CN = timezone(timedelta(hours=8))

TASKS = [
    ("1992_L5_sr_v1_A", 1992, 30, "composite"),
    ("2021_L8_sr_v1_A", 2021, 30, "composite"),
    ("2021_L8_pan15_v1_A", 2021, 15, "brovey"),
]

LOG_FILE.parent.mkdir(parents=True, exist_ok=True)


def log(text=""):
    stamp = datetime.now(TZ_CN).strftime("%H:%M:%S")
    line = f"[{stamp}] {text}"
    print(line, flush=True)
    with LOG_FILE.open("a", encoding="utf-8") as fh:
        fh.write(line + "\n")


def prepare(image):
    """统一为 float32。掩膜像元导出后为 NaN，作为 NoData 写入 ReadMe。"""
    return image.toFloat()


def main():
    LOG_FILE.write_text("", encoding="utf-8")
    ee.Initialize(project=get_project_id())
    log(f"GEE 项目：{get_project_id()}")
    log(f"导出目录：Drive/{DRIVE_FOLDER}，CRS EPSG:32648，无效值为 NaN")

    region = load_region()
    service = get_drive_service()

    ms1992 = build_composite(1992, region)
    ms2021 = build_composite(2021, region)
    gain = compute_gain(region, ms2021, build_pan(region))
    pan15 = build_brovey(region, gain=gain)
    log(f"Brovey 增益：{gain:.4f}")

    images = {"1992": ms1992, "2021": ms2021, "pan15": pan15}
    submitted = []

    for name, period, scale, kind in TASKS:
        existing = find_drive_file(service, f"{name}.tif")
        if existing:
            # 本轮产物尚未交接，直接删除旧版以保证文件名唯一
            service.files().delete(fileId=existing["id"]).execute()
            log(f"删除 Drive 旧文件 {name}.tif（本轮生成、未交接）")
        key = "pan15" if kind == "brovey" else str(period)
        task = ee.batch.Export.image.toDrive(
            image=prepare(images[key]),
            description=name,
            folder=DRIVE_FOLDER,
            fileNamePrefix=name,
            region=region,
            scale=scale,
            crs="EPSG:32648",
            fileFormat="GeoTIFF",
            maxPixels=1e12,
        )
        task.start()
        submitted.append((name, task))
        log(f"已提交 {name}（{scale} m），任务 {task.id}")

    if not submitted:
        log("三个文件均已存在，无新任务")
        return 0

    waited = 0
    pending = list(submitted)
    while pending and waited <= MAX_WAIT_SECONDS:
        time.sleep(POLL_INTERVAL)
        waited += POLL_INTERVAL
        still = []
        for name, task in pending:
            state = task.status().get("state")
            if state == "COMPLETED":
                log(f"{name} 完成（累计等待 {waited}s）")
            elif state in ("FAILED", "CANCELLED"):
                log(f"{name} 失败：{task.status().get('error_message')}")
            else:
                still.append((name, task))
        pending = still
        if pending:
            log(f"等待中：{', '.join(n for n, _ in pending)}，已等待 {waited}s")

    if pending:
        log(f"超过 {MAX_WAIT_SECONDS}s 仍未完成：{', '.join(n for n, _ in pending)}")
        return 1

    for name, _, _, _ in TASKS:
        hit = find_drive_file(service, f"{name}.tif")
        if hit:
            log(f"Drive 就绪：{name}.tif，{int(hit.get('size', 0)) / 1e6:.1f} MB")
        else:
            log(f"Drive 未见：{name}.tif")
            return 1

    log("全部导出完成，可在 S2-6 下载")
    return 0


if __name__ == "__main__":
    code = 0
    try:
        code = main()
    except Exception as exc:
        log(f"[错误] {type(exc).__name__}: {exc}")
        code = 1
    sys.exit(code)
