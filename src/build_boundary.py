import geopandas as gpd
import hashlib
import os

# ========== 相对路径（脚本放在 src/build_boundary.py，不用改！）==========
INPUT_GEOJSON = r"../data/raw/longquanyi_4326.geojson"
OUTPUT_SHP = r"../data/raw/longquanyi_boundary_v1.shp"
TARGET_EPSG = 32648

# 读取原始geojson
gdf = gpd.read_file(INPUT_GEOJSON)
print(f"原始坐标系：{gdf.crs}")

# 投影转换
gdf_proj = gdf.to_crs(epsg=TARGET_EPSG)
print(f"转换后坐标系：{gdf_proj.crs}")

# 输出shp
gdf_proj.to_file(OUTPUT_SHP, encoding="utf-8")
print(f"已输出 {OUTPUT_SHP}")

# 自检
print("====边界文件自检信息====")
print(f"要素数量：{len(gdf_proj)}")
print(f"投影：{gdf_proj.crs}")
print(f"外接框：\n{gdf_proj.total_bounds}")
area_km2 = gdf_proj.geometry.area.sum() / 1e6
print(f"边界总面积 km²：{area_km2:.2f}")

# MD5计算
def get_md5(filepath):
    hash_md5 = hashlib.md5()
    with open(filepath, "rb") as f:
        for chunk in iter(lambda: f.read(4096), b""):
            hash_md5.update(chunk)
    return hash_md5.hexdigest()

md5_code = get_md5(OUTPUT_SHP)
print(f"shp MD5：{md5_code}")

# 写入readme到raw目录
readme_text = f"""# longquanyi_boundary_v1.shp 元信息
数据源：阿里云DataV-GeoAtlas
原始CRS：EPSG:4326
目标CRS：EPSG:32648
MD5:{md5_code}
面积(km²):{area_km2:.2f}
版本：v1
锁定说明：N1节点后只读，修改需升级版本
"""
with open(r"../data/raw/boundary_readme_v1.txt","w",encoding="utf-8") as f:
    f.write(readme_text)
print("boundary_readme_v1.txt 已生成")
