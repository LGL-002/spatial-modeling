# src/dl/__init__.py
# ============================================================
# 深度学习框架包初始化
# 导出全局常量（PATCH_SIZE / BAND_ORDER / N_CLASSES 等）
# ============================================================

from src.dl.constants import (
    PATCH_SIZE,
    N_CHANNELS,
    BAND_ORDER,
    N_CLASSES,
    CLASS_MAP,
    CLASS_NAMES,
    RANDOM_STATE,
    EPSG_CODE,
)

__all__ = [
    "PATCH_SIZE",
    "N_CHANNELS",
    "BAND_ORDER",
    "N_CLASSES",
    "CLASS_MAP",
    "CLASS_NAMES",
    "RANDOM_STATE",
    "EPSG_CODE",
]
