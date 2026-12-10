# src/dl/infer.py
# ============================================================
# 分块推理与拼接骨架
# 功能：用滑动窗口遍历全图，逐块预测后拼接回原尺寸
# 本模块先用假全图验证拼接形状正确
# ------------------------------------------------------------
# 形状记号（全文通用）：
#   C     = 14 维特征通道
#   H, W  = 整幅特征堆栈的高、宽；stack 形状 (C, H, W)
#   p     = 邻域块边长（PATCH_SIZE=9）
#   n     = 一个推理批次里的块数（相当于模型里的 B）
#   N     = 类别数 4
#   一个块 (C,p,p) → 堆成一批 (n,C,p,p) → logits (n,N) → 取 argmax → (n,) 类别序号
# ============================================================
from __future__ import annotations

import logging
from pathlib import Path
from typing import Optional

import numpy as np
import torch
import torch.nn as nn

from src.dl.constants import (
    N_CHANNELS, N_CLASSES, PATCH_SIZE,
    EPSG_CODE, CLASS_MAP,
)
from src.dl.data_patch import extract_patch

logger = logging.getLogger(__name__)

N4_CLASSIFY_DIR = Path("result/classify")
NORM_STATS_DIR = Path("result/experiment/texture_sampling")
BOUNDARY_PATH = Path("data/raw/longquanyi_boundary_v1.shp")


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

    if stack.ndim != 3:
        raise ValueError(f"stack must be 3D (C,H,W), got shape {stack.shape}")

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

    with torch.no_grad():   # 推理不需要梯度：不建计算图，省显存也更快
        for start in range(0, n_total, batch_size):
            end = min(start + batch_size, n_total)
            corners = patch_corners[start:end]

            # 截取 batch 内所有 patch：每个是 (C,p,p)，列表长度 n
            batch_patches = []
            for cy, cx in corners:
                patch = extract_patch(stack, cy, cx, patch_size)
                batch_patches.append(patch)

            # np.stack：把 n 个 (C,p,p) 堆成 numpy (n, C, p, p)
            # torch.from_numpy：numpy → torch 张量，共享内存、不拷贝
            # .to(device)：搬到与模型相同的设备（CPU/GPU）
            batch_tensor = torch.from_numpy(np.stack(batch_patches)).to(device)
            # batch_tensor shape: (n, C, patch_size, patch_size)

            # 前向：(n,14,9,9) → logits (n,4)
            logits = model(batch_tensor)
            # argmax(dim=1)：沿类别维（长度 4）取最大值的下标 → (n,)
            #   得到的是 0-based 序号 0..3；.cpu() 搬回内存，.numpy() 转回数组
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

    if stack.ndim != 3:
        raise ValueError(f"stack must be 3D (C,H,W), got shape {stack.shape}")

    model.eval()
    model = model.to(device)

    C, H, W = stack.shape
    pred_map = np.zeros((H, W), dtype="int64")
    half = patch_size // 2

    # 中心点网格从 half 开始；图比块还小时网格为空，会静默返回全 0 图
    if H <= half or W <= half:
        raise ValueError(
            f"image ({H}, {W}) smaller than patch ({patch_size})"
        )

    # 中心点网格
    centers_y = range(half, H, stride)
    centers_x = range(half, W, stride)

    batch_size = 32
    center_list = [(cy, cx) for cy in centers_y for cx in centers_x]
    n_total = len(center_list)

    with torch.no_grad():   # 推理不建计算图
        for start in range(0, n_total, batch_size):
            end = min(start + batch_size, n_total)
            centers_batch = center_list[start:end]

            batch_patches = []
            for cy, cx in centers_batch:
                patch = extract_patch(stack, cy, cx, patch_size)
                batch_patches.append(patch)

            # numpy (n,C,p,p) → torch (n,C,p,p)，并搬到模型所在设备
            batch_tensor = torch.from_numpy(np.stack(batch_patches)).to(device)
            logits = model(batch_tensor)                 # (n, 4)
            # 沿类别维取最大值下标 → (n,)，0-based
            preds = logits.argmax(dim=1).cpu().numpy()  # 0-based

            for (cy, cx), pred in zip(centers_batch, preds):
                class_code = pred + 1
                # 预测值写回中心点位置
                pred_map[cy, cx] = class_code

    # 对未覆盖的像元做邻近填充（简单最近邻）
    uncovered = pred_map == 0      # 布尔掩膜，shape (H,W)，True 表示还没被写过
    if uncovered.any():
        from scipy.ndimage import distance_transform_edt
        # distance_transform_edt(掩膜, return_indices=True)：
        #   对每个 True 像元，找出离它最近的 False 像元（已覆盖像元）
        #   distance：(H,W) 距离值；indices：(2,H,W) 最近已覆盖像元的 (行, 列) 坐标
        distance, indices = distance_transform_edt(
            uncovered, return_indices=True
        )
        # tuple(indices[:, uncovered])：把 (2, k) 转成 (行数组, 列数组)，批量取最近值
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
# N4 整图推理：逐像元滑窗（向量化）→ 边界裁剪 → GeoTIFF
# ============================================================
def normalize_stack(stack: np.ndarray, norm_stats: dict) -> np.ndarray:
    """
    对整幅特征堆栈做与 PatchDataset 完全一致的预处理：
    无效值（-9999 / NaN）先填 vmin，再逐波段 Min-Max 到 [0,1]。

    Args:
        stack: 原始特征堆栈 (C, H, W)
        norm_stats: 含 vmin / vmax 的归一化统计

    Returns:
        norm_stack: float32 (C, H, W)，取值 [0,1]
    """
    if stack.ndim != 3:
        raise ValueError(f"stack must be 3D (C,H,W), got shape {stack.shape}")

    from src.dl.dataset import apply_minmax

    vmin = np.asarray(norm_stats["vmin"], dtype=np.float32)
    vmax = np.asarray(norm_stats["vmax"], dtype=np.float32)
    arr = stack.astype(np.float32, copy=True)
    invalid = (~np.isfinite(arr)) | (arr <= -9000)
    if invalid.any():
        arr = np.where(invalid, vmin.reshape(-1, 1, 1), arr)
    return apply_minmax(arr, vmin, vmax)


def predict_array(
    model: nn.Module,
    norm_stack: np.ndarray,
    patch_size: int = PATCH_SIZE,
    batch_size: int = 256,
    device: Optional[torch.device] = None,
) -> np.ndarray:
    """
    对已归一化的整幅特征堆栈逐像元预测，返回 1-based 类别图。

    用 np.lib.stride_tricks.sliding_window_view 生成邻域窗口视图，
    按批做 fancy indexing 取块，避免一次性物化 (H*W, C, p, p) 的巨大数组。

    Args:
        model: 训练好的模型
        norm_stack: 归一化后的特征堆栈 (C, H, W)
        patch_size: 邻域块边长（奇数）
        batch_size: 一次前向的 patch 数
        device: 计算设备，默认自动检测

    Returns:
        pred_map: int64 (H, W)，取值 1..N_CLASSES
    """
    if norm_stack.ndim != 3:
        raise ValueError(f"norm_stack must be 3D (C,H,W), got shape {norm_stack.shape}")
    if patch_size <= 0 or patch_size % 2 == 0:
        raise ValueError(f"patch_size must be a positive odd int, got {patch_size}")

    from numpy.lib.stride_tricks import sliding_window_view

    if device is None:
        device = torch.device("cuda" if torch.cuda.is_available() else "cpu")
    model.eval()
    model = model.to(device)

    C, H, W = norm_stack.shape
    half = patch_size // 2
    # 归一化后 vmin→0，用 0 补边等价于“无信息”
    padded = np.pad(norm_stack, ((0, 0), (half, half), (half, half)),
                    mode="constant", constant_values=0.0)
    windows = sliding_window_view(padded, (patch_size, patch_size), axis=(1, 2))
    # windows: (C, H, W, p, p)，是 padded 的只读视图，不额外占内存

    pred_map = np.empty((H, W), dtype="int64")
    total = H * W
    with torch.no_grad():
        for start in range(0, total, batch_size):
            end = min(start + batch_size, total)
            flat = np.arange(start, end)
            rows, cols = np.divmod(flat, W)
            # (C, H, W, p, p)[:, rows, cols] → (C, n, p, p)，仅拷贝当前批
            batch = windows[:, rows, cols].transpose(1, 0, 2, 3)
            tensor = torch.from_numpy(np.ascontiguousarray(batch)).to(device)
            preds = model(tensor).argmax(dim=1).cpu().numpy()
            pred_map[rows, cols] = preds + 1

    return pred_map


def predict_probability_array(
    model: nn.Module,
    norm_stack: np.ndarray,
    patch_size: int = PATCH_SIZE,
    batch_size: int = 256,
    device: Optional[torch.device] = None,
) -> tuple[np.ndarray, np.ndarray, np.ndarray]:
    """逐像元推理，返回 softmax 概率面 / 置信间隔 / 1-based 预测图。

    与 predict_array 共用同一套滑窗与归一化口径，保证概率与硬分类同源。

    Returns:
        prob_map: float32 (N_CLASSES, H, W)，softmax 概率，沿 axis=0 和为 1。
        margin_map: float32 (H, W)，top1−top2 概率间隔（越小越不确定）。
        pred_map: int64 (H, W)，1-based 类别码 1..N_CLASSES。
    """
    import torch.nn.functional as F

    if norm_stack.ndim != 3:
        raise ValueError(f"norm_stack must be 3D (C,H,W), got shape {norm_stack.shape}")
    if patch_size <= 0 or patch_size % 2 == 0:
        raise ValueError(f"patch_size must be a positive odd int, got {patch_size}")

    from numpy.lib.stride_tricks import sliding_window_view

    if device is None:
        device = torch.device("cuda" if torch.cuda.is_available() else "cpu")
    model.eval()
    model = model.to(device)

    C, H, W = norm_stack.shape
    half = patch_size // 2
    padded = np.pad(norm_stack, ((0, 0), (half, half), (half, half)),
                    mode="constant", constant_values=0.0)
    windows = sliding_window_view(padded, (patch_size, patch_size), axis=(1, 2))

    prob_map = np.zeros((N_CLASSES, H, W), dtype="float32")
    total = H * W
    with torch.no_grad():
        for start in range(0, total, batch_size):
            end = min(start + batch_size, total)
            flat = np.arange(start, end)
            rows, cols = np.divmod(flat, W)
            batch = windows[:, rows, cols].transpose(1, 0, 2, 3)
            tensor = torch.from_numpy(np.ascontiguousarray(batch)).to(device)
            probs = F.softmax(model(tensor), dim=1).cpu().numpy()  # (n, N)
            prob_map[:, rows, cols] = probs.T

    pred_map = prob_map.argmax(axis=0).astype("int64") + 1
    sorted_p = np.sort(prob_map, axis=0)               # 沿类别维升序
    margin_map = (sorted_p[-1] - sorted_p[-2]).astype("float32")
    return prob_map, margin_map, pred_map


def apply_boundary_mask(
    pred_map: np.ndarray,
    reference_tif: str | Path,
    boundary_path: str | Path = BOUNDARY_PATH,
) -> np.ndarray:
    """用行政边界裁剪分类图，边界外置 0（NoData / 未分类）。"""
    import geopandas as gpd
    import rasterio
    import rasterio.features

    boundary_path = Path(boundary_path)
    if not boundary_path.exists():
        logger.warning("边界文件不存在，跳过裁剪：%s", boundary_path)
        return pred_map

    with rasterio.open(reference_tif) as src:
        transform, crs = src.transform, src.crs

    gdf = gpd.read_file(boundary_path)
    if gdf.crs is None:
        raise ValueError(f"边界文件缺少 CRS：{boundary_path}")
    gdf = gdf.to_crs(crs)

    inside = rasterio.features.geometry_mask(
        gdf.geometry, out_shape=pred_map.shape,
        transform=transform, invert=True, all_touched=False,
    )
    out = pred_map.copy()
    out[~inside] = 0
    return out


def apply_feature_nodata_mask(
    pred_map: np.ndarray,
    stack: np.ndarray,
    nodata_value: float = -9000.0,
) -> np.ndarray:
    """掩膜特征堆栈中含 NoData 的像元：任一波段 <= nodata_value 或非有限 → 输出置 0。

    与 apply_boundary_mask 叠加使用，修复 v1 中边界内特征缺失像元（特征堆栈
    写 -9999）被 normalize 填充后仍参与分类的问题。stack 必须是归一化前的原始堆栈。
    """
    if stack.ndim != 3:
        raise ValueError(f"stack 必须是 3 维 (C,H,W)，收到 {stack.ndim} 维")
    if pred_map.shape != stack.shape[1:]:
        raise ValueError(
            f"pred_map 形状 {pred_map.shape} 与 stack 空间维 {stack.shape[1:]} 不一致")
    finite = np.isfinite(stack).all(axis=0)
    below = (stack <= nodata_value).any(axis=0)
    invalid = below | ~finite
    out = pred_map.copy()
    out[invalid] = 0
    return out


def write_prediction_raster(
    pred_map: np.ndarray,
    reference_tif: str | Path,
    out_path: str | Path,
) -> Path:
    """按参考 TIFF 的 transform / CRS 写出 uint8 单波段分类栅格（nodata=0）。"""
    import rasterio

    out_path = Path(out_path)
    out_path.parent.mkdir(parents=True, exist_ok=True)
    with rasterio.open(reference_tif) as src:
        profile = src.profile.copy()

    profile.update(
        driver="GTiff", count=1, dtype="uint8", nodata=0, compress="lzw",
    )
    with rasterio.open(out_path, "w", **profile) as dst:
        dst.write(pred_map.astype("uint8"), 1)
    return out_path


def predict_raster(
    period: str,
    model_name: str,
    samples_version: str = "v1_B",
    weights_path: Optional[str | Path] = None,
    out_path: Optional[str | Path] = None,
    batch_size: int = 256,
    apply_boundary: bool = True,
    mask_feature_nodata: bool = True,
    device: Optional[torch.device] = None,
) -> Path:
    """
    加载权重 → 整幅推理 → 边界裁剪 → 特征 NoData 掩膜 → 写 GeoTIFF。

    默认产物：result/classify/classify_{period}_{model}_{version}.tif
    （model 规范名 cnn / vit；transformer 为别名，内部归一化为 vit）
    """
    from src.dl.data_patch import load_feature_stack
    from src.dl.dataset import load_norm_stats
    from src.dl.runner import build_model, normalize_model_name

    period = str(period)
    model = normalize_model_name(model_name)
    feature_tif = Path(f"data/feature/{period}_featureStack_v1_A.tif")
    weights_path = Path(weights_path) if weights_path else (
        N4_CLASSIFY_DIR / f"model_{model}_{period}_{samples_version}.pt"
    )
    if not feature_tif.exists():
        raise FileNotFoundError(f"特征堆栈不存在：{feature_tif}")
    if not weights_path.exists():
        raise FileNotFoundError(f"模型权重不存在：{weights_path}")

    if out_path is None:
        out_path = N4_CLASSIFY_DIR / (
            f"classify_{period}_{model}_{samples_version}.tif"
        )
    out_path = Path(out_path)

    logger.info("读取特征堆栈 %s", feature_tif)
    stack = load_feature_stack(period)
    norm_stats = load_norm_stats(
        NORM_STATS_DIR / f"norm_stats_{period}.json", period, NORM_STATS_DIR,
    )
    norm_stack = normalize_stack(stack, norm_stats)

    model = build_model(model_name)
    state = torch.load(weights_path, map_location="cpu")
    model.load_state_dict(state)

    logger.info("整图推理：%s，形状 %s", model_name, norm_stack.shape)
    pred_map = predict_array(model, norm_stack, batch_size=batch_size, device=device)

    if apply_boundary:
        pred_map = apply_boundary_mask(pred_map, feature_tif)

    if mask_feature_nodata:
        n_before = int((pred_map > 0).sum())
        pred_map = apply_feature_nodata_mask(pred_map, stack)
        n_after = int((pred_map > 0).sum())
        logger.info("特征 NoData 掩膜：有效像元 %d → %d（剔除 %d）",
                    n_before, n_after, n_before - n_after)

    write_prediction_raster(pred_map, feature_tif, out_path)
    valid = pred_map > 0
    logger.info(
        "写出 %s：有效像元 %d，类别分布 %s",
        out_path, int(valid.sum()),
        {int(k): int(v) for k, v in zip(*np.unique(pred_map[valid], return_counts=True))},
    )
    return out_path


# ============================================================
# 冒烟自检（纯断言、无输出；完整用例见 tests/test_infer.py）
# 无参数直接运行 = 冒烟；带 --period/--model = 正式推理
# ============================================================
if __name__ == "__main__":
    import argparse

    parser = argparse.ArgumentParser(description="N4 整图推理")
    parser.add_argument("--period", choices=["1992", "2021"])
    parser.add_argument("--model", choices=["cnn", "vit", "transformer"])
    parser.add_argument("--samples-version", default="v1_B")
    parser.add_argument("--batch-size", type=int, default=256)
    parser.add_argument("--no-boundary", action="store_true")
    parser.add_argument("--out", default=None)
    args = parser.parse_args()

    if args.period or args.model:
        if not (args.period and args.model):
            parser.error("必须同时提供 --period 和 --model")
        logging.basicConfig(level=logging.INFO, format="%(asctime)s %(message)s")
        predict_raster(
            args.period, args.model, args.samples_version,
            out_path=args.out, batch_size=args.batch_size,
            apply_boundary=not args.no_boundary,
        )
    else:
        from src.dl.data_patch import make_fake_feature_stack
        from src.dl.models.cnn import SimpleCNN

        # 假全图：故意不被 patch_size 整除，测试边界补齐
        H, W = 60, 80
        stack = make_fake_feature_stack(height=H, width=W)
        model = SimpleCNN()
        model.eval()

        pred = sliding_infer(model, stack, patch_size=PATCH_SIZE, stride=PATCH_SIZE)
        assert pred.shape == (H, W), f"shape 不对: {pred.shape} != ({H}, {W})"
        assert pred.min() >= 1 and pred.max() <= N_CLASSES, "预测值越界"

        pred2 = sliding_infer_center(model, stack, patch_size=PATCH_SIZE,
                                     stride=PATCH_SIZE // 2)
        assert pred2.shape == (H, W)
        assert (pred2 > 0).all(), "中心点模式应填充全部像元"

        pred3 = predict_array(model, stack, batch_size=64, device=torch.device("cpu"))
        assert pred3.shape == (H, W)
        assert pred3.min() >= 1 and pred3.max() <= N_CLASSES
