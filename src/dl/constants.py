# src/dl/constants.py
# ============================================================
# 深度学习框架全局常量
# 来源：数据与接口约定 v1 (r5) + N4-dl-framework-guidance.md
# ============================================================

# --- 邻域块参数 ---
# 按约定 r5 §4.3：CNN 输入为「14 维邻域切片 7×7 或 9×9」
# 本实现取 9×9（区间上限），理由：建成区边缘/纹理破碎区需要稍大上下文；
# 9×9 经两次 2×2 池化后为 2×2，全连接输入 64×2×2=256，参数量可控。
# 15m 分辨率下 9×9 ≈ 135m × 135m；30m 分辨率下（1992 期）≈ 270m × 270m。
# 约定要求取奇数，保证块有唯一中心像元。
PATCH_SIZE: int = 9

# --- 特征通道数 ---
# 按 r5 约定：6 反射率 + 4 指数 + 4 纹理 = 14 维
N_CHANNELS: int = 14

# --- 波段顺序（按 r5 约定 §4.2 锁定，两期一致）---
# 6 个反射率波段：蓝、绿、红、近红、短波红外1、短波红外2
# 4 个光谱指数：NDVI(植被)、NDWI(水体)、NDBI(建成区)、MNDWI(改进水体)
# 4 个 GLCM 纹理：对比度、熵、同质性、方差
# 校验依据：A 交付 tif 的 rasterio descriptions 实测为
#   BLUE,GREEN,RED,NIR,SWIR1,SWIR2,NDVI,NDWI,NDBI,MNDWI,GLCM_CON,GLCM_ENT,GLCM_HOM,GLCM_VAR
# 并以第 1—6 波段重算指数比对（索引 8 与 NDBI r=1.0/MAE=0，索引 9 与 MNDWI r=1.0/MAE=0）。
# A 于 2026-11-27 裁决「方案一」：交付物正确，B 侧改此处；防回归用例见 tests/test_constants.py。
BAND_ORDER: tuple[str, ...] = (
    # 6 反射率
    "blue", "green", "red", "nir", "swir1", "swir2",
    # 4 光谱指数
    "ndvi", "ndwi", "ndbi", "mndwi",
    # 4 GLCM 纹理
    "glcm_contrast", "glcm_entropy", "glcm_homogeneity", "glcm_variance",
)
assert len(BAND_ORDER) == N_CHANNELS, "BAND_ORDER length must equal N_CHANNELS"

# --- 类别编码（按 AGENTS.md §二 锁定）---
# 1 城镇用地，2 植被，3 耕地，4 水域，0 未分类/NoData
N_CLASSES: int = 4
CLASS_MAP: dict[int, str] = {
    1: "urban",
    2: "vegetation",
    3: "cropland",
    4: "water",
}
CLASS_NAMES: list[str] = [CLASS_MAP[i] for i in sorted(CLASS_MAP.keys())]

# --- 可复现性 ---
RANDOM_STATE: int = 42

# --- 坐标系 ---
EPSG_CODE: int = 32648  # WGS 84 / UTM zone 48N

# --- 张量形状约定 ---
# PyTorch 约定：(Batch, Channels, Height, Width)
# 单块张量：(N_CHANNELS, PATCH_SIZE, PATCH_SIZE) = (14, 9, 9)
