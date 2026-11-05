# src/dl/constants.py
# ============================================================
# 深度学习框架全局常量
# 来源：数据与接口约定 v1 (r4) + N4-dl-framework-guidance.md
# ============================================================

# --- 邻域块参数 ---
# 建议 15x15：覆盖足够的空间上下文，同时计算量可控
# 15m 分辨率下，15x15 ≈ 225m x 225m 的真实范围
# 30m 分辨率下（1992 期），15x15 ≈ 450m x 450m
PATCH_SIZE: int = 15

# --- 特征通道数 ---
# 按 r4 约定：6 反射率 + 4 指数 + 4 纹理 = 14 维
N_CHANNELS: int = 14

# --- 波段顺序（按 r4 约定锁定，两期一致）---
# 6 个反射率波段：蓝、绿、红、近红、短波红外1、短波红外2
# 4 个光谱指数：NDVI(植被)、NDWI(水体)、MNDWI(改进水体)、NDBI(建成区)
# 4 个 GLCM 纹理：对比度、熵、同质性、方差
BAND_ORDER: tuple[str, ...] = (
    # 6 反射率
    "blue", "green", "red", "nir", "swir1", "swir2",
    # 4 光谱指数
    "ndvi", "ndwi", "mndwi", "ndbi",
    # 4 GLCM 纹理
    "glcm_contrast", "glcm_entropy", "glcm_homogeneity", "glcm_variance",
)
assert len(BAND_ORDER) == N_CHANNELS, "BAND_ORDER length must equal N_CHANNELS"

# --- 类别编码（按 AGENT.md §二 锁定）---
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
# 单块张量：(N_CHANNELS, PATCH_SIZE, PATCH_SIZE) = (14, 15, 15)
