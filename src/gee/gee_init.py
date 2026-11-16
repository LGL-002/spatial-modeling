# src/gee/gee_init.py
# ============================================================
# GEE 项目ID 唯一入口（AGENTS.md §三.3 约束）
# 读取优先级：环境变量 GEE_PROJECT > 本地 config_local.json > 报错
# 禁止硬编码其他项目ID
# ============================================================
from pathlib import Path
import json
import os

_PROJECT_ROOT = Path(__file__).resolve().parents[2]


def _load_project_id() -> str:
    """按优先级加载 GEE 项目ID：环境变量 → config_local.json → 报错。"""
    env_val = os.environ.get("GEE_PROJECT")
    if env_val:
        return env_val
    local_cfg = _PROJECT_ROOT / "config_local.json"
    if local_cfg.exists():
        data = json.loads(local_cfg.read_text(encoding="utf-8"))
        pid = data.get("gee_project") or data.get("PROJECT_ID")
        if pid:
            return pid
    raise RuntimeError(
        "未找到 GEE 项目ID。请设置环境变量 GEE_PROJECT，\n"
        "或在项目根创建 config_local.json 并写入 {\"gee_project\": \"your-id\"}。"
    )


PROJECT_ID = _load_project_id()


def init_ee(project_id: str = PROJECT_ID):
    """
    初始化 Earth Engine。

    Args:
        project_id: GEE 项目ID，默认从环境变量或 config_local.json 读取。

    Returns:
        ee: 已初始化的 ee 模块。

    Raises:
        RuntimeError: 未配置项目ID，或 GEE 认证失败。
    """
    import ee

    try:
        ee.Initialize(project=project_id)
    except Exception as e:
        raise RuntimeError(
            "GEE 初始化失败。请先执行：earthengine authenticate"
        ) from e

    return ee


if __name__ == "__main__":
    # 冒烟自检：仅断言，不打印（完整用例见 tests/test_gee_init.py）
    assert PROJECT_ID, "PROJECT_ID 不应为空"
    ee = init_ee()
    assert ee is not None, "init_ee 应返回 ee 模块"
