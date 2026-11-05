# src/dl/infer.py
# ============================================================
# 分块推理与拼接骨架
# 功能：用滑动窗口遍历全图，逐块预测后拼接回原尺寸
# 本模块先用假全图验证拼接形状正确
# ============================================================
from __future__ import annotations

import numpy as np
import torch
import torch.nn as nn
from typing import Optional

from src.dl.constants import (
    N_CHANNELS, N_CLASSES, PATCH_SIZE,
    EPSG_CODE, CLASS_MAP,
)
from src.dl.data_patch import extract_patch


def sliding_infer(
    model: nn.Module,
    stack: np.ndarray,
    patch_size: int = PATCH_SIZE,
    stride: int = PATCH_SIZE,
    device: Optional[torch.device] = None,
) -> np.ndarray:
    """
    滑动窗口推理 + 拼接。

    Args:
        model: 训练好的分类模型（支持 batch 输入）
        stack: 特征堆栈, shape (C, H, W)
        patch_size: 邻域块边长
        stride: 滑动步长（= patch_size 时无重叠，< patch_size 时有重叠）
        device: 计算设备，默认自动检测

    Returns:
        pred_map: 类别预测图, shape (H, W), dtype int64, 取值 1..N_CLASSES
    """
    if device is None:
        device = torch.device("cuda" if torch.cuda.is_available() else "cpu")

    model.eval()
    model = model.to(device)

    C, H, W = stack.shape

    # 输出预测图
    pred_map = np.zeros((H, W), dtype="int64")

    # 收集所有需要推理的 patch 坐标
    # 以左上角为锚点，步长 stride 滑动
    patch_corners = []
    for y in range(0, H, stride):
        for x in range(0, W, stride):
            patch_corners.append((y, x))

    # 逐批推理
    batch_size = 32
    n_total = len(patch_corners)

    with torch.no_grad():
        for start in range(0, n_total, batch_size):
            end = min(start + batch_size, n_total)
            corners = patch_corners[start:end]

            # 截取 batch 内所有 patch
            batch_patches = []
            for cy, cx in corners:
                patch = extract_patch(stack, cy, cx, patch_size)
                batch_patches.append(patch)

            batch_tensor = torch.from_numpy(np.stack(batch_patches)).to(device)
            # batch_tensor shape: (n, C, patch_size, patch_size)

            logits = model(batch_tensor)
            preds = logits.argmax(dim=1).cpu().numpy()  # 0-based class index

            # 写入预测图（有重叠时后写覆盖前写）
            for (cy, cx), pred in zip(corners, preds):
                # 模型输出 0-based，转成 1-based class_code
                class_code = pred + 1
                # 计算 patch 在原图中的实际范围
                y_end = min(cy + patch_size, H)
                x_end = min(cx + patch_size, W)
                pred_map[cy:y_end, cx:x_end] = class_code

    return pred_map


def sliding_infer_center(
    model: nn.Module,
    stack: np.ndarray,
    patch_size: int = PATCH_SIZE,
    stride: int = PATCH_SIZE,
    device: Optional[torch.device] = None,
) -> np.ndarray:
    """
    滑动窗口推理（以中心点为锚点）。

    适用于邻域块截取以中心点为基准的方式。
    步长建议取偶数（如 patch_size // 2）以获得重叠区域。

    Args:
        model: 模型
        stack: 特征堆栈, shape (C, H, W)
        patch_size: 邻域块边长（奇数）
        stride: 步长
        device: 计算设备

    Returns:
        pred_map: shape (H, W)
    """
    if device is None:
        device = torch.device("cuda" if torch.cuda.is_available() else "cpu")

    model.eval()
    model = model.to(device)

    C, H, W = stack.shape
    pred_map = np.zeros((H, W), dtype="int64")
    half = patch_size // 2

    # 中心点网格
    centers_y = range(half, H, stride)
    centers_x = range(half, W, stride)

    batch_size = 32
    center_list = [(cy, cx) for cy in centers_y for cx in centers_x]
    n_total = len(center_list)

    with torch.no_grad():
        for start in range(0, n_total, batch_size):
            end = min(start + batch_size, n_total)
            centers_batch = center_list[start:end]

            batch_patches = []
            for cy, cx in centers_batch:
                patch = extract_patch(stack, cy, cx, patch_size)
                batch_patches.append(patch)

            batch_tensor = torch.from_numpy(np.stack(batch_patches)).to(device)
            logits = model(batch_tensor)
            preds = logits.argmax(dim=1).cpu().numpy()  # 0-based

            for (cy, cx), pred in zip(centers_batch, preds):
                class_code = pred + 1
                # 预测值写回中心点位置
                pred_map[cy, cx] = class_code

    # 对未覆盖的像元做邻近填充（简单最近邻）
    uncovered = pred_map == 0
    if uncovered.any():
        from scipy.ndimage import distance_transform_edt
        # 找到每个未覆盖像元最近的已覆盖像元
        distance, indices = distance_transform_edt(
            uncovered, return_indices=True
        )
        pred_map[uncovered] = pred_map[tuple(indices[:, uncovered])]

    return pred_map


# ============================================================
# 与 EPSG:32648 / 行政边界对齐（预留接口）
# ============================================================
def align_to_reference(
    pred_map: np.ndarray,
    stack: np.ndarray,
    # TODO: 预留参数，待 A 交付边界后实现
    # boundary_path: Path = Path("data/raw/longquanyi_boundary_v1.shp"),
    # ref_tif_path: Path,  # A 交付的参考 TIFF（含 transform/crs）
) -> np.ndarray:
    """
    将预测栅格与 EPSG:32648 和行政边界对齐。

    TODO: 真实逻辑待 A 交付边界与参考 TIFF 后实现。
    需完成：
    1. 从 A 的特征堆栈 TIFF 读取 transform、crs、nodata
    2. 用 rasterio 将 pred_map 写出为 GeoTIFF
    3. 用边界 shapefile 裁剪（rasterio.mask.mask）
    4. 确保输出栅格与 15m/30m 口径对齐

    Args:
        pred_map: 类别预测图, shape (H, W)
        stack: 对应的特征堆栈, shape (C, H, W)

    Returns:
        对齐后的预测图（本骨架直接返回原 pred_map）
    """
    import rasterio  # noqa: F401 — 预留
    import rasterio.mask  # noqa: F401 — 预留
    import geopandas as gpd  # noqa: F401 — 预留

    # --- 以下为真实对齐逻辑，待 A 交付后启用 ---
    # 1. 读取参考 TIFF 的 transform 和 crs
    # 2. 将 pred_map 写出为临时 GeoTIFF
    # 3. 用边界 shapefile 裁剪
    # 4. 返回裁剪后的数组 + 更新的 transform

    return pred_map


# ============================================================
# 快速自测
# ============================================================
if __name__ == "__main__":
    from src.dl.models.cnn import SimpleCNN
    from src.dl.data_patch import make_fake_feature_stack

    print("=" * 50)
    print("infer.py 自测（SimpleCNN + 假全图 + 滑动推理 + 拼接）")
    print("=" * 50)

    # 1. 假全图
    H, W = 60, 80  # 故意不用 patch_size 整除，测试边界 padding
    stack = make_fake_feature_stack(height=H, width=W)
    print(f"假特征堆栈: {stack.shape}")

    # 2. 模型
    model = SimpleCNN()
    model.eval()

    # 3. 滑动推理（stride = patch_size，无重叠）
    pred = sliding_infer(model, stack, patch_size=PATCH_SIZE, stride=PATCH_SIZE)
    print(f"预测图 shape: {pred.shape}")
    assert pred.shape == (H, W), f"shape 不对: {pred.shape} != ({H}, {W})"

    # 4. 检查预测值合法（1..N_CLASSES）
    unique_vals = np.unique(pred)
    print(f"预测值范围: {unique_vals.min()} ~ {unique_vals.max()}, 唯一值: {unique_vals}")
    assert pred.min() >= 0 and pred.max() <= N_CLASSES, "预测值越界"

    # 5. 测试中心点模式（有重叠）
    pred2 = sliding_infer_center(
        model, stack, patch_size=PATCH_SIZE, stride=PATCH_SIZE // 2
    )
    print(f"中心点模式预测图 shape: {pred2.shape}")
    assert pred2.shape == (H, W)

    print("\n✅ infer.py 自测 OK —— 拼接形状正确、预测值合法")
