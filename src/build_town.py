"""构建街道（镇）级边界补充件 v2。

来源：OpenStreetMap，龙泉驿区（relation 2791742）下辖 10 个 admin_level=8 单元。
处理：EPSG:4326 转 EPSG:32648，裁到区界 v1，接边缝隙按最近邻归并到相邻街道，
      使街道面积合计与区界闭合；字段精简为 name、name_en、area_km2。
"""

import hashlib
import os
import sys
from pathlib import Path

# pyproj 优先读到系统里低版本 proj.db 时会报 Invalid projection，显式指定本项目环境的 PROJ 目录
PROJ_DIR = Path(sys.prefix) / "Library" / "share" / "proj"
if PROJ_DIR.exists():
    os.environ.setdefault("PROJ_DATA", str(PROJ_DIR))

import geopandas as gpd
from shapely.ops import unary_union

ROOT = Path(__file__).resolve().parents[1]
SRC = ROOT / "data/raw/longquanyi_town_osm_2026-11-11.geojson"
BOUND = ROOT / "data/raw/longquanyi_boundary_v1.shp"
OUT = ROOT / "data/raw/longquanyi_town_v2.shp"
README = ROOT / "data/raw/boundary_readme_town_v2.txt"
TARGET_EPSG = 32648


def get_md5(path):
    h = hashlib.md5()
    with open(path, "rb") as f:
        for chunk in iter(lambda: f.read(4096), b""):
            h.update(chunk)
    return h.hexdigest()


bound = gpd.read_file(BOUND).to_crs(TARGET_EPSG)
district = bound.geometry.iloc[0]

town = gpd.read_file(SRC)
town = town[town["admin_level"].astype(str) == "8"].to_crs(TARGET_EPSG)
town["geometry"] = town.geometry.buffer(0)
town = gpd.clip(town, bound)
town = town[["name", "name:en", "geometry"]].rename(columns={"name:en": "name_en"})
town = town.reset_index(drop=True)
print("街道要素数", len(town))

gap = district.difference(unary_union(town.geometry))
slivers = list(gap.geoms) if gap.geom_type == "MultiPolygon" else [gap]
gap_area = gap.area / 1e6
print("接边缝隙 %d 块，合计 %.2f km²，按最近邻归并" % (len(slivers), gap_area))

filled = 0
for sliver in slivers:
    if sliver.is_empty or sliver.area < 1:
        continue
    idx = town.geometry.distance(sliver.representative_point()).idxmin()
    town.loc[idx, "geometry"] = town.loc[idx, "geometry"].union(sliver)
    filled += 1
print("已归并缝隙", filled, "块")

town["area_km2"] = town.geometry.area / 1e6

# 自检
district_area = district.area / 1e6
total = town["area_km2"].sum()
print("区界面积 %.2f km²，街道合计 %.2f km²，偏差 %.4f km²" % (district_area, total, district_area - total))
print("无效面", (~town.geometry.is_valid).sum())

overlap = 0.0
geoms = list(town.geometry)
for i in range(len(geoms)):
    for j in range(i + 1, len(geoms)):
        overlap = max(overlap, geoms[i].intersection(geoms[j]).area / 1e6)
print("最大单元间交叠 %.4f km²" % overlap)

for _, r in town.sort_values("area_km2", ascending=False).iterrows():
    print("  %-8s %7.2f km²" % (r["name"], r["area_km2"]))

town.to_file(OUT, encoding="utf-8")
print("已输出", OUT)

md5_code = get_md5(OUT)
readme = f"""# longquanyi_town_v2.shp 元信息
数据源：OpenStreetMap，relation 2791742（龙泉驿区）下辖 10 个 admin_level=8 单元
获取日期：2026-11-11
原始CRS：EPSG:4326
目标CRS：EPSG:32648
处理：裁到区界 v1；接边缝隙 {gap_area:.2f} km² 按最近邻归并到相邻街道，仅为统计闭合，不改变原始边界
要素数量：{len(town)}
面积合计(km²)：{total:.2f}
字段：name、name_en、area_km2
许可：© OpenStreetMap contributors，ODbL 1.0
MD5:{md5_code}
版本：v2
锁定说明：N1 节点后只读，修改需升级版本
"""
README.write_text(readme, encoding="utf-8")
print("已生成", README)
print("shp MD5", md5_code)
