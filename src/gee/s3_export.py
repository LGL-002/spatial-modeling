"""A-S3 第六步（S3-6）：提交两期十四维特征堆栈导出任务。

导出规格：EPSG:32648、float32、14 波段、NoData -9999。
1992 期 30 m；2021 期 15 m。2021 期纹理在 30 m 计算，按默认最近邻输出到 15 m。
任务 ID 写入 log/A-S3_tasks_v1_A.json，便于中断后继续轮询。
运行前需设置 GEE_PROJECT 与 HTTPS_PROXY。
用法：
  python src/gee/s3_export.py           提交并轮询
  python src/gee/s3_export.py --poll    只轮询已提交任务
"""

import argparse
import json
import os
import sys
import time
from datetime import datetime, timedelta, timezone
from pathlib import Path

_PROJ_DIR = Path(sys.prefix) / "Library" / "share" / "proj"
if _PROJ_DIR.exists():
    os.environ["PROJ_DATA"] = str(_PROJ_DIR)
    os.environ["PROJ_LIB"] = str(_PROJ_DIR)

import ee

PROJECT_ROOT = Path(__file__).resolve().parents[2]
sys.path.insert(0, str(PROJECT_ROOT / "src" / "gee"))
from export_check import find_drive_file, get_drive_service  # noqa: E402
from gee_init import get_project_id  # noqa: E402
from s2_compose import load_region  # noqa: E402
from s3_features import build_period_images, build_stack  # noqa: E402

LOG_FILE = PROJECT_ROOT / "log" / "A-S3_export_v1_A.txt"
TASK_FILE = PROJECT_ROOT / "log" / "A-S3_tasks_v1_A.json"
DRIVE_FOLDER = "GEE_LQY"  # 2026-11-19 与成员B 统一；历史文件仍在 Drive/lqy_task3
POLL_INTERVAL = 30
TZ_CN = timezone(timedelta(hours=8))

TASKS = [
    {"name": "1992_featureStack_v1_A", "period": 1992, "scale": 30},
    {"name": "2021_featureStack_v1_A", "period": 2021, "scale": 15},
]

LOG_FILE.parent.mkdir(parents=True, exist_ok=True)


def log(text=""):
    stamp = datetime.now(TZ_CN).strftime("%H:%M:%S")
    line = f"[{stamp}] {text}"
    print(line, flush=True)
    with LOG_FILE.open("a", encoding="utf-8") as fh:
        fh.write(line + "\n")


def submit():
    region = load_region()
    ms1992, ms2021, fused2021, gain = build_period_images(region)
    log(f"2021 期 Brovey 增益复算：{gain:.4f}")
    service = get_drive_service()
    ids = {}

    for spec in TASKS:
        name = f"{spec['name']}.tif"
        existing = find_drive_file(service, name)
        if existing:
            service.files().delete(fileId=existing["id"]).execute()
            log(f"删除 Drive 旧文件 {name}（本轮重新生成）")

        ms = ms1992 if spec["period"] == 1992 else ms2021
        fused = None if spec["period"] == 1992 else fused2021
        stack = build_stack(spec["period"], ms, fused)
        names = stack.bandNames().getInfo()
        log(f"{spec['name']} 波段数 {len(names)}：{names}")

        out = stack.unmask(-9999, sameFootprint=False)
        task = ee.batch.Export.image.toDrive(
            image=out,
            description=spec["name"],
            folder=DRIVE_FOLDER,
            fileNamePrefix=spec["name"],
            region=region,
            scale=spec["scale"],
            crs="EPSG:32648",
            fileFormat="GeoTIFF",
            formatOptions={"noData": -9999},
            maxPixels=1e12,
        )
        task.start()
        ids[spec["name"]] = task.id
        log(f"已提交 {spec['name']}（{spec['scale']} m），任务 {task.id}")

    TASK_FILE.write_text(json.dumps(ids, indent=2, ensure_ascii=False),
                         encoding="utf-8")
    log(f"任务 ID 已写入 {TASK_FILE.name}")
    return ids


def poll(ids, max_wait):
    pending = dict(ids)
    failed = {}
    waited = 0

    while pending and waited < max_wait:
        time.sleep(POLL_INTERVAL)
        waited += POLL_INTERVAL
        for name in list(pending):
            status = ee.data.getTaskStatus(pending[name])
            if isinstance(status, dict):
                status = [status]
            if not status:
                log(f"{name} 状态未知")
                continue
            st = status[0]
            state = st.get("state")
            if state == "COMPLETED":
                log(f"{name} 完成（累计 {waited}s）")
                pending.pop(name)
            elif state in ("FAILED", "CANCELLED"):
                msg = st.get("error_message", "")
                log(f"{name} {state}：{msg}")
                failed[name] = msg
                pending.pop(name)
        if pending:
            log(f"等待中：{', '.join(pending)}，已等待 {waited}s")

    if failed:
        log(f"失败任务：{', '.join(failed)}")
        return 1
    if pending:
        log(f"超过 {max_wait}s 仍未完成：{', '.join(pending)}")
        log("可稍后运行 --poll 继续轮询")
        return 1

    service = get_drive_service()
    ok = True
    for spec in TASKS:
        hit = find_drive_file(service, f"{spec['name']}.tif")
        if hit:
            size = int(hit.get("size", 0)) / 1e6
            log(f"Drive 就绪：{spec['name']}.tif，{size:.1f} MB")
        else:
            log(f"Drive 未见：{spec['name']}.tif")
            ok = False
    return 0 if ok else 1


def main():
    parser = argparse.ArgumentParser()
    parser.add_argument("--poll", action="store_true", help="只轮询已提交任务")
    parser.add_argument("--wait", type=int, default=540, help="轮询最长秒数")
    args = parser.parse_args()

    ee.Initialize(project=get_project_id())
    log("A-S3 第六步（S3-6）：十四维特征堆栈导出")
    log(f"GEE 项目：{get_project_id()}；Drive 目录：{DRIVE_FOLDER}")
    log("导出规格：EPSG:32648、float32、14 波段、NoData -9999")
    log("")

    if args.poll:
        if not TASK_FILE.exists():
            log("未找到任务 ID 文件，请先运行提交模式")
            return 1
        ids = json.loads(TASK_FILE.read_text(encoding="utf-8"))
        log(f"读取任务：{ids}")
    else:
        ids = submit()
    log("")
    return poll(ids, args.wait)


if __name__ == "__main__":
    LOG_FILE.parent.mkdir(parents=True, exist_ok=True)
    code = 0
    try:
        code = main()
    except Exception as exc:
        log(f"[错误] {type(exc).__name__}: {exc}")
        code = 1
    sys.exit(code)
