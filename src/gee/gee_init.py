"""GEE 初始化入口。

项目 ID 与代理配置一律从环境变量读取，不在脚本中硬编码：
- GEE_PROJECT：Cloud 项目号，缺省时回落到项目根的 config_local.json
- HTTP_PROXY / HTTPS_PROXY：由本机代理客户端提供，requests 自动读取，无需在此写入端口
"""

import json
import os
from pathlib import Path

import ee

PROJECT_ROOT = Path(__file__).resolve().parents[2]
LOCAL_CONFIG = PROJECT_ROOT / "config_local.json"


def get_project_id():
    """返回 GEE 项目号：优先环境变量，其次本机配置文件。"""
    project = os.environ.get("GEE_PROJECT")
    if project:
        return project
    if LOCAL_CONFIG.exists():
        return json.loads(LOCAL_CONFIG.read_text(encoding="utf-8"))["gee_project"]
    raise RuntimeError(
        "未找到 GEE 项目号：请设置环境变量 GEE_PROJECT，"
        "或在项目根创建 config_local.json 并写入 gee_project 字段"
    )


def init_ee():
    """按当前项目号初始化 Earth Engine。"""
    ee.Initialize(project=get_project_id())


if __name__ == "__main__":
    init_ee()
    print("GEE 初始化成功，项目号：", get_project_id())
    print("连通性检查：", ee.Number(1).add(1).getInfo())
