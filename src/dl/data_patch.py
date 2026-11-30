# src/dl/data_patch.py
# ============================================================
# 邻域块导出骨架
# 功能：从特征堆栈中以样本点为中心截取 PATCH_SIZE×PATCH_SIZE 邻域块
# 本模块先用合成假数据跑通 pipeline；真实数据接口预留（TODO）
# ============================================================
from __future__ import annotations

import numpy as np
from pathlib import Path
from typing import Tuple

from src.dl.constants import (
    PATCH_SIZE,
    N_CHANNELS,
    BAND_ORDER,
    RANDOM_STATE,
    EPSG_CODE,
)

# ============================================================
# 假数据生成（仅用于跑通 pipeline）
# ============================================================
def make_fake_feature_stack(height: int = 200, width: int = 200,
                            n_channels: int = N_CHANNELS,
                            seed: int = RANDOM_STATE) -> np.ndarray:
    """
    生成假特征堆栈：随机 [0,1) 数据，形状 (C, H, W)。

    Args:
        height: 假图高度（像元）
        width: 假图宽度（像元）
        n_channels: 通道数，默认 14
        seed: 随机种子，保证可复现

    Returns:
        ndarray float32, shape (n_channels, height, width)
    """
    rng = np.random.RandomState(seed)
    stack = rng.rand(n_channels, height, width).astype("float32")
    return stack


def make_fake_samples(n_samples: int = 50, height: int = 200,
                      width: int = 200, n_classes: int = 4,
                      seed: int = RANDOM_STATE) -> Tuple[np.ndarray, np.ndarray]:
    """
    生成假样本点：(y, x) 坐标 + 随机标签。

    Args:
        n_samples: 样本数量
        height: 图高
        width: 图宽
        n_classes: 类别数
        seed: 随机种子

    Returns:
        coords: ndarray int64, shape (n_samples, 2) — 每行 [cy, cx]
        labels: ndarray int64, shape (n_samples,) — 取值 1..n_classes
    """
    rng = np.random.RandomState(seed)
    coords = np.column_stack([
        rng.randint(0, height, n_samples),
        rng.randint(0, width, n_samples),
    ]).astype("int64")  # Windows 上 randint 默认 int32，显式统一为 int64
    labels = rng.randint(1, n_classes + 1, n_samples).astype("int64")
    return coords, labels


# ============================================================
# 邻域块截取核心函数
# ============================================================
def extract_patch(stack: np.ndarray, cy: int, cx: int,
                  size: int = PATCH_SIZE) -> np.ndarray:
    """
    以 (cy, cx) 为中心截取 size×size 邻域块。

    越界区域用 0 padding（对应 NoData）。

    Args:
        stack: 特征堆栈 ndarray, shape (C, H, W)
        cy: 中心 y 坐标（像元行）
        cx: 中心 x 坐标（像元列）
        size: 邻域块边长，默认 PATCH_SIZE=9，必须为正奇数

    Returns:
        patch: ndarray float32, shape (C, size, size)

    Raises:
        ValueError: stack 非三维、size 非正奇数、中心点落在影像外
    """
    if stack.ndim != 3:
        raise ValueError(f"stack must be 3D (C,H,W), got shape {stack.shape}")
    if size <= 0 or size % 2 == 0:
        # 偶数边长没有唯一中心像元，range(-half, half+1) 会多出一行，必须拒绝
        raise ValueError(f"size must be a positive odd int, got {size}")

    _, H, W = stack.shape
    if not (0 <= cy < H and 0 <= cx < W):
        raise ValueError(f"center ({cy}, {cx}) out of bounds for image ({H}, {W})")

    half = size // 2

    patch = np.zeros((stack.shape[0], size, size), dtype="float32")

    for i, dy in enumerate(range(-half, half + 1)):
        for j, dx in enumerate(range(-half, half + 1)):
            y, x = cy + dy, cx + dx
            if 0 <= y < H and 0 <= x < W:
                patch[:, i, j] = stack[:, y, x]

    return patch


def extract_patches_batch(stack: np.ndarray, coords: np.ndarray,
                          size: int = PATCH_SIZE) -> np.ndarray:
    """
    批量截取多个样本点的邻域块。

    Args:
        stack: 特征堆栈, shape (C, H, W)
        coords: 坐标数组, shape (N, 2) — 每行 [cy, cx]
        size: 邻域块边长

    Returns:
        patches: ndarray float32, shape (N, C, size, size)

    Raises:
        ValueError: coords 不是 (N, 2)
    """
    coords = np.asarray(coords)
    if coords.ndim != 2 or coords.shape[1] != 2:
        raise ValueError(f"coords must be (N,2), got shape {coords.shape}")

    n = len(coords)
    patches = np.zeros((n, stack.shape[0], size, size), dtype="float32")
    for idx in range(n):
        cy, cx = int(coords[idx, 0]), int(coords[idx, 1])
        patches[idx] = extract_patch(stack, cy, cx, size)
    return patches


# ============================================================
# 真实数据源接口（预留，待 A 交付后实现）
# ============================================================
def load_feature_stack(period: str) -> np.ndarray:
    """
    加载 A 交付的真实特征堆栈 TIFF。

    TODO: 待 A 交付预处理影像后实现。
    路径约定（约定 r5 §6）：
        1992 期 → data/feature/1992_featureStack_v1_A.tif
        2021 期 → data/feature/2021_featureStack_v1_A.tif

    Args:
        period: "1992" 或 "2021"

    Returns:
        stack: ndarray float32, shape (14, H, W), 波段顺序按 BAND_ORDER

    Raises:
        NotImplementedError: 真实数据未交付时调用
    """
    path_map = {
        "1992": Path("data/feature/1992_featureStack_v1_A.tif"),
        "2021": Path("data/feature/2021_featureStack_v1_A.tif"),
    }
    if period not in path_map:
        raise ValueError(f"period must be '1992' or '2021', got '{period}'")

    tif_path = path_map[period]
    if not tif_path.exists():
        raise NotImplementedError(
            f"真实数据未交付：{tif_path}\n"
            "请改用 make_fake_feature_stack() 生成假数据，或等待 A 交付。"
        )

    # --- 以下为真实数据加载逻辑，待 A 交付后启用 ---
    # import rasterio
    # with rasterio.open(tif_path) as src:
    #     stack = src.read().astype("float32")  # (C, H, W)
    # return stack
    raise NotImplementedError("真实数据加载待 A 交付后实现")


def load_samples(period: str) -> Tuple[np.ndarray, np.ndarray]:
    """
    加载 N2 定稿样本集（成员B 交付，2026-11-22 接口对齐）。

    路径（约定 v3 §7 命名，要素在前；按样本根分目录）：
        data/sample/samples/{period}/samples_{period}_v1_B.csv
    字段（约定 r5 §6 + N2 附加字段）：
        point_id, class_code, class_name, period, split,
        pixel_row, pixel_col, x_32648, y_32648
        - class_code  整型 1..4（GPU 训练前需减 1 转 0-based）
        - class_name  类别英文名，与 constants.CLASS_MAP 对应
                      （成员B 决策用英文，指导 F-1 中文表述待 A 确认）
        - period      整型 1992/2021，需与传入 period 一致
        - split       "train"/"valid"（约定 §6），已按 7:3 分层、seed=42 每期独立划分

    Args:
        period: "1992" 或 "2021"

    Returns:
        coords: ndarray int64, shape (N, 2) — [pixel_row, pixel_col] 即 [cy, cx]
        labels: ndarray int64, shape (N,) — class_code (1..4)

    Raises:
        ValueError: period 非法，或文件内 split 取值不是 train/valid
        NotImplementedError: 真实样本未交付时调用
    """
    if period not in ("1992", "2021"):
        raise ValueError(f"period must be '1992' or '2021', got '{period}'")

    csv_path = Path(f"data/sample/samples/{period}/samples_{period}_v1_B.csv")
    if not csv_path.exists():
        raise NotImplementedError(
            f"真实样本未交付：{csv_path}\n"
            "请改用 make_fake_samples() 生成假样本，或等待 N2 样本集定稿。"
        )

    import pandas as pd

    df = pd.read_csv(csv_path)
    df = df[df["period"] == int(period)]                  # 期次校验（整型口径）
    if df.empty:
        raise ValueError(f"样本集 {csv_path} 中无 period={period} 的记录")
    splits = set(df["split"].unique())
    if not splits.issubset({"train", "valid"}):
        raise ValueError(f"split 取值非法：{sorted(splits)}，应为 train/valid")

    coords = df[["pixel_row", "pixel_col"]].to_numpy().astype("int64")
    labels = df["class_code"].to_numpy().astype("int64")  # 1..4，训练时转 0-based
    return coords, labels


# ============================================================
# 冒烟自检（纯断言、无输出；完整用例见 tests/test_data_patch.py）
# ============================================================
if __name__ == "__main__":
    stack = make_fake_feature_stack(height=200, width=200)
    assert stack.shape == (N_CHANNELS, 200, 200), "假数据 shape 不对"

    p_center = extract_patch(stack, cy=100, cx=100)
    assert p_center.shape == (N_CHANNELS, PATCH_SIZE, PATCH_SIZE), \
        f"中心 patch shape 不对: {p_center.shape}"

    p_edge = extract_patch(stack, cy=2, cx=2)
    assert p_edge.shape == (N_CHANNELS, PATCH_SIZE, PATCH_SIZE), \
        f"边界 patch shape 不对: {p_edge.shape}"
    assert (p_edge == 0).sum() > 0, "边界块应含 0 padding"

    coords, labels = make_fake_samples(n_samples=10)
    patches = extract_patches_batch(stack, coords)
    assert patches.shape == (10, N_CHANNELS, PATCH_SIZE, PATCH_SIZE)
    assert labels.min() >= 1 and labels.max() <= 4, "标签应落在 1..4"

