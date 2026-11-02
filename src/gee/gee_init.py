# src/gee/gee_init.py
# ============================================================
# GEE 项目ID 唯一入口（AGENTS.md 环境管理规则）
# 所有 GEE 脚本必须 from src.gee.gee_init import PROJECT_ID, init_ee
# 禁止硬编码其他项目ID
# ============================================================

# 【需人工核对】填入你的 GEE 项目ID（申请 GEE 时 Google 分配的唯一标识）
# 格式示例："ee-zhangsan-project" 或 "spatial-modeling-xxxx"
PROJECT_ID = "spatial-modeling-513506"


def init_ee(project_id: str = PROJECT_ID):
    """
    初始化 Earth Engine。

    Args:
        project_id: GEE 项目ID，默认使用本模块顶部的常量。

    Returns:
        ee: 已初始化的 ee 模块。

    Raises:
        RuntimeError: GEE 初始化失败（通常是未执行 earthengine authenticate）。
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
    ee = init_ee()
    print("✅ GEE initialized for project:", PROJECT_ID)
    print("   测试 ImageCollection 读取...")
    # 轻量测试：Landsat-8 是 ImageCollection，用 .first() 取首景
    col = ee.ImageCollection("LANDSAT/LC08/C02/T1_TOA")
    count = col.size().getInfo()
    first_img = col.first()
    props = first_img.getInfo()
    print(f"   集合影像数: {count}")
    print(f"   首景影像 ID: {props['id']}")
    print("✅ 连通性验证通过")
