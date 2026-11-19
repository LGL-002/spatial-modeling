"""A-S3 第七步（S3-7）：从 Drive 下载两份十四维特征堆栈到 data/feature/。

复用 export_check 的 Drive 客户端，不新建凭据。
已存在且大小一致的文件跳过；大小不一致时覆盖旧文件。
运行前需设置 HTTPS_PROXY；本步不需要 GEE 项目号。
"""

import io
import os
import sys
from datetime import datetime, timezone, timedelta
from pathlib import Path

_PROJ_DIR = Path(sys.prefix) / "Library" / "share" / "proj"
if _PROJ_DIR.exists():
    os.environ["PROJ_DATA"] = str(_PROJ_DIR)
    os.environ["PROJ_LIB"] = str(_PROJ_DIR)

PROJECT_ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(PROJECT_ROOT / "src" / "gee"))
from export_check import find_drive_file, get_drive_service  # noqa: E402
from googleapiclient.http import MediaIoBaseDownload  # noqa: E402

OUT_DIR = PROJECT_ROOT / "data" / "feature"
LOG_FILE = PROJECT_ROOT / "log" / "A-S3_download_v1_A.txt"
FILES = [
    "1992_featureStack_v1_A.tif",
    "2021_featureStack_v1_A.tif",
]
CHUNK = 20 * 1024 * 1024
TZ_CN = timezone(timedelta(hours=8))

LOG_FILE.parent.mkdir(parents=True, exist_ok=True)


def log(text=""):
    stamp = datetime.now(TZ_CN).strftime("%H:%M:%S")
    line = f"[{stamp}] {text}"
    print(line, flush=True)
    with LOG_FILE.open("a", encoding="utf-8") as fh:
        fh.write(line + "\n")


def main():
    LOG_FILE.write_text("", encoding="utf-8")
    OUT_DIR.mkdir(parents=True, exist_ok=True)
    service = get_drive_service()

    for name in FILES:
        hit = find_drive_file(service, name)
        if not hit:
            log(f"Drive 未找到 {name}")
            return 1
        remote_size = int(hit.get("size", 0))
        target = OUT_DIR / name

        if target.exists() and target.stat().st_size == remote_size:
            log(f"已存在且大小一致，跳过 {name}（{remote_size / 1e6:.1f} MB）")
            continue
        if target.exists():
            log(f"删除本地旧文件 {name}，准备覆盖")
            target.unlink()

        log(f"开始下载 {name}，{remote_size / 1e6:.1f} MB")
        request = service.files().get_media(fileId=hit["id"])
        with io.FileIO(target, "wb") as fh:
            downloader = MediaIoBaseDownload(fh, request, chunksize=CHUNK)
            done = False
            last = -1
            while not done:
                status, done = downloader.next_chunk()
                if status:
                    pct = int(status.progress() * 100)
                    if pct // 20 != last:
                        log(f"  {name} {pct}%")
                        last = pct // 20

        local_size = target.stat().st_size
        if local_size != remote_size:
            log(f"大小不一致：{name} 本地 {local_size}，Drive {remote_size}")
            return 1
        log(f"完成 {name}，{local_size / 1e6:.1f} MB")

    total = sum(p.stat().st_size for p in OUT_DIR.glob("*.tif")) / 1e6
    log(f"data/feature 当前 tif 合计 {total:.1f} MB")
    log("下载完成，可在 S3-8 做本地校验")
    return 0


if __name__ == "__main__":
    code = 0
    try:
        code = main()
    except Exception as exc:
        log(f"[错误] {type(exc).__name__}: {exc}")
        code = 1
    sys.exit(code)
