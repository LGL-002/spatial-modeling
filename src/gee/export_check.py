"""N1 前置：GEE 导出闭环验证。

验证链路四段：GEE 任务提交 → Drive 落盘 → 本地下载 → rasterio 校验。
脚本不写死项目号与代理端口，均从环境变量或 config_local.json 读取。
运行：先设置 GEE_PROJECT、HTTPS_PROXY，再执行本文件。
"""

import io
import json
import os
import sys
import time
from pathlib import Path

# 隔离本机其它 PROJ 安装（如 PostgreSQL 附带版本）对 GDAL 的干扰
_PROJ_DIR = Path(sys.prefix) / "Library" / "share" / "proj"
if _PROJ_DIR.exists():
    os.environ["PROJ_DATA"] = str(_PROJ_DIR)
    os.environ["PROJ_LIB"] = str(_PROJ_DIR)

import ee
import ee.oauth
import geopandas as gpd
import httplib2
import rasterio
from google.oauth2.credentials import Credentials
from google_auth_httplib2 import AuthorizedHttp
from googleapiclient.discovery import build
from googleapiclient.http import MediaIoBaseDownload

PROJECT_ROOT = Path(__file__).resolve().parents[2]
sys.path.insert(0, str(PROJECT_ROOT / "src" / "gee"))
from gee_init import get_project_id  # noqa: E402

BOUNDARY = PROJECT_ROOT / "data" / "raw" / "longquanyi_boundary_v1.shp"
LOG_FILE = PROJECT_ROOT / "log" / "A-S2_exportCheck_v1_A.txt"
DOWNLOAD_DIR = PROJECT_ROOT / "log"
DRIVE_FOLDER = "lqy_task3_check"
PREFIX = "exportCheck_v1_A"
EXPORT_CRS = "EPSG:32648"
EXPORT_SCALE = 30
MAX_WAIT_SECONDS = 900
POLL_INTERVAL = 15

# 数据集标识需人工核对：USGS Landsat Collection 2 Level 2 地表反射率
COLLECTIONS = {
    "LT05_C02_T1_L2": "LANDSAT/LT05/C02/T1_L2",
    "LC08_C02_T1_L2": "LANDSAT/LC08/C02/T1_L2",
}

log_lines = []


def log(text):
    print(text)
    log_lines.append(text)


def build_window():
    """以边界质心为中心取约 30×30 像元的小窗口，用于快速导出。"""
    gdf = gpd.read_file(BOUNDARY)
    minx, miny, maxx, maxy = gdf.total_bounds
    cx, cy = (minx + maxx) / 2, (miny + maxy) / 2
    half = EXPORT_SCALE * 15
    return ee.Geometry.Rectangle([cx - half, cy - half, cx + half, cy + half],
                                 proj=EXPORT_CRS, geodesic=False)


def check_collections(region):
    """验证两期影像目录可达，不触发下载。"""
    for name, asset in COLLECTIONS.items():
        count = (ee.ImageCollection(asset)
                 .filterBounds(region)
                 .filter(ee.Filter.lt("CLOUD_COVER", 8))
                 .size().getInfo())
        log(f"[1] {name} 目录可达，云量<8% 的影像 {count} 景")


def submit_export(region):
    image = ee.Image.constant([100, 200, 300]).rename(["B1", "B2", "B3"]).toInt16()
    task = ee.batch.Export.image.toDrive(
        image=image,
        description=PREFIX,
        folder=DRIVE_FOLDER,
        fileNamePrefix=PREFIX,
        region=region,
        scale=EXPORT_SCALE,
        crs=EXPORT_CRS,
        fileFormat="GeoTIFF",
        maxPixels=1e9,
    )
    task.start()
    log(f"[2] 导出任务已提交：{task.id}")
    return task


def wait_task(task):
    waited = 0
    while waited <= MAX_WAIT_SECONDS:
        state = task.status().get("state")
        if state == "COMPLETED":
            log(f"[2] 任务状态 COMPLETED（等待 {waited}s）")
            return True
        if state in ("FAILED", "CANCELLED"):
            log(f"[2] 任务状态 {state}：{task.status().get('error_message')}")
            return False
        time.sleep(POLL_INTERVAL)
        waited += POLL_INTERVAL
        log(f"[2] 当前状态 {state}，已等待 {waited}s")
    log(f"[2] 超过 {MAX_WAIT_SECONDS}s 仍未完成，请到 Tasks 面板复核")
    return False


def get_drive_service():
    """用 GEE 已保存的 refresh_token 换取 Drive 客户端，不新建凭据文件。"""
    info = json.loads(Path(ee.oauth.get_credentials_path()).read_text(encoding="utf-8"))
    creds = Credentials(
        token=None,
        refresh_token=info["refresh_token"],
        client_id=ee.oauth.CLIENT_ID,
        client_secret=ee.oauth.CLIENT_SECRET,
        token_uri="https://oauth2.googleapis.com/token",
        scopes=info.get("scopes"),
    )
    http = AuthorizedHttp(creds, http=httplib2.Http(
        proxy_info=httplib2.proxy_info_from_environment()))
    return build("drive", "v3", http=http, cache_discovery=False)


def find_drive_file(service, file_name):
    query = f"name='{file_name}' and trashed=false"
    files = service.files().list(
        q=query, fields="files(id,name,size)", orderBy="createdTime desc"
    ).execute().get("files", [])
    return files[0] if files else None


def download_from_drive(file_name):
    service = get_drive_service()
    hit = find_drive_file(service, file_name)
    if not hit:
        log(f"[3] Drive 未找到 {file_name}")
        return None

    target = DOWNLOAD_DIR / file_name
    request = service.files().get_media(fileId=hit["id"])
    with io.FileIO(target, "wb") as fh:
        downloader = MediaIoBaseDownload(fh, request)
        done = False
        while not done:
            _, done = downloader.next_chunk()
    log(f"[3] Drive 下载完成：{target.name}，{target.stat().st_size} 字节")
    return target


def verify_raster(path):
    with rasterio.open(path) as ds:
        log(f"[4] CRS={ds.crs}  SIZE={ds.width}x{ds.height}  BANDS={ds.count}")
        log(f"[4] RES={ds.res}  DTYPE={ds.dtypes[0]}  NODATA={ds.nodata}")
        ok = (ds.crs.to_epsg() == 32648
              and ds.count == 3
              and abs(ds.res[0] - EXPORT_SCALE) < 1e-6)
    log(f"[4] 校验结论：{'通过' if ok else '不通过'}")
    return ok


def main():
    ee.Initialize(project=get_project_id())
    log(f"[0] GEE 初始化成功，项目号 {get_project_id()}")

    region = build_window()
    check_collections(region)

    service = get_drive_service()
    if find_drive_file(service, f"{PREFIX}.tif"):
        log("[2] Drive 已存在同名结果，跳过重复提交，直接进入下载")
    else:
        task = submit_export(region)
        if not wait_task(task):
            log("[结论] 闭环验证未通过：任务未完成")
            return 1

    local = download_from_drive(f"{PREFIX}.tif")
    if local is None:
        log("[结论] 闭环验证半程通过：GEE→Drive 通，Drive→本地 未通")
        return 1

    if verify_raster(local):
        log("[结论] 闭环验证通过：GEE、Drive、本地下载、rasterio 校验四段全通")
        return 0
    log("[结论] 闭环验证不通过：本地栅格校验异常")
    return 1


if __name__ == "__main__":
    LOG_FILE.parent.mkdir(parents=True, exist_ok=True)
    code = 1
    try:
        code = main()
    except Exception as exc:  # 保留原始异常信息，便于定位
        log(f"[错误] {type(exc).__name__}: {exc}")
    finally:
        LOG_FILE.write_text("\n".join(log_lines) + "\n", encoding="utf-8")
        print(f"日志已写入 {LOG_FILE}")
    sys.exit(code)
