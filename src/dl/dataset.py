# src/dl/dataset.py
# ============================================================
# 真实 PatchDataset：从特征堆栈 + 样本 CSV 构建
# 冻结口径：9×9 patch、标签 1..4 → 0-based、归一化由 norm_stats 统一提供
# ============================================================
from __future__ import annotations

import json
import logging
from pathlib import Path
from typing import Tuple, Optional

import numpy as np
import torch
from torch.utils.data import Dataset

from src.dl.constants import PATCH_SIZE, N_CHANNELS, RANDOM_STATE
from src.dl.data_patch import (
    load_feature_stack, load_samples_full,
)

logger = logging.getLogger(__name__)


def compute_norm_stats(period: str, out_dir: str | Path) -> Path:
    """
    从特征堆栈所有有效像元（排除 -9999 / NaN）逐波段算 Min-Max 统计，
    缓存为 JSON。v1 / v2 两套样本共用同一份缓存。

    Returns:
        写入的 JSON 路径（带 .json 后缀，命名 norm_stats_{period}.json）
    """
    import rasterio

    out_dir = Path(out_dir)
    out_dir.mkdir(parents=True, exist_ok=True)
    out_path = out_dir / f"norm_stats_{period}.json"

    tif = Path(f"data/feature/{period}_featureStack_v1_A.tif")
    if not tif.exists():
        raise FileNotFoundError(f"特征堆栈不存在：{tif}")

    mins, maxs = [], []
    with rasterio.open(tif) as src:
        for b in range(1, src.count + 1):
            arr = src.read(b).astype("float32")
            valid = (arr > -9000) & np.isfinite(arr)
            if valid.sum() == 0:
                raise ValueError(f"band {b} 没有有效值")
            vmin = float(np.min(arr[valid]))
            vmax = float(np.max(arr[valid]))
            # 防止 vmax==vmin 归一化后除零
            if vmax - vmin < 1e-8:
                vmax = vmin + 1e-6
            mins.append(vmin)
            maxs.append(vmax)

    stats = {
        "period": int(period),
        "vmin": mins,
        "vmax": maxs,
        "n_channels": N_CHANNELS,
    }
    with open(out_path, "w", encoding="utf-8") as f:
        json.dump(stats, f, indent=2)
    logger.info("归一化统计写入 %s", out_path)
    return out_path


def load_norm_stats(path: str | Path | None, period: str, out_dir: str | Path) -> dict:
    """
    读取归一化统计；若 path=None 或文件不存在则自动生成。
    两套样本调用时必须传同一个文件，保证归一化一致。
    """
    out_dir = Path(out_dir)
    out_path = Path(path) if path else out_dir / f"norm_stats_{period}.json"
    if not out_path.exists():
        logger.info("归一化统计不存在，自动生成 %s", out_path)
        out_path = compute_norm_stats(period, out_dir)
    with open(out_path, "r", encoding="utf-8") as f:
        stats = json.load(f)
    return stats


def apply_minmax(arr: np.ndarray, vmin: np.ndarray, vmax: np.ndarray) -> np.ndarray:
    """
    逐波段 Min-Max 归一化到 [0,1]。vmin/vmax 形状 (C,)。
    注意：-9999 / NaN 在归一化前已被排除（compute_norm_stats 里 mask 掉），
    此处仅做线性缩放。
    """
    # arr: (C, H, W) 或 (C,)
    scale = (vmax - vmin).reshape(-1, 1, 1) if arr.ndim == 3 else (vmax - vmin).reshape(-1)
    out = (arr - vmin.reshape(-1, 1, 1) if arr.ndim == 3 else arr - vmin) / scale
    return out.astype("float32")


class PatchDataset(Dataset):
    """
    真实 9×9 邻域块数据集。

    Args:
        period: "1992" 或 "2021"
        split: "train" 或 "valid"；None 表示不分，返回全部
        samples_version: "v1_B" / "v2_B"
        norm_stats: 归一化统计 dict（含 vmin/vmax）；传 None 则自动生成/加载
        stack: 已加载的特征堆栈 (14, H, W)；传 None 则自动 load_feature_stack
        require_valid_center: True 时中心点 -9999 / NaN 抛 ValueError
    """

    def __init__(
        self,
        period: str,
        split: Optional[str] = None,
        samples_version: str = "v1_B",
        norm_stats: Optional[dict] = None,
        stack: Optional[np.ndarray] = None,
        require_valid_center: bool = True,
        experiment_dir: str | Path = "result/experiment/texture_sampling",
    ):
        if period not in ("1992", "2021"):
            raise ValueError(f"period 非法：{period}")
        if split is not None and split not in ("train", "valid"):
            raise ValueError(f"split 非法：{split}")

        self.period = period
        self.samples_version = samples_version
        self.experiment_dir = Path(experiment_dir)

        df = load_samples_full(period, samples_version)
        if split is not None:
            df = df[df["split"] == split].reset_index(drop=True)
        if df.empty:
            raise ValueError(f"{period}/{samples_version}/{split or 'all'} 样本为空")

        self.df = df
        self.point_ids = df["point_id"].tolist()
        self.labels_raw = df["class_code"].to_numpy().astype("int64")  # 1..4
        self.labels_0based = (self.labels_raw - 1).astype("int64")

        if stack is None:
            stack = load_feature_stack(period)
        if stack.ndim != 3:
            raise ValueError(f"stack 应为 (C,H,W)，收到 {stack.shape}")
        self.stack = stack

        if norm_stats is None:
            norm_stats = load_norm_stats(None, period, self.experiment_dir)
        self.norm_stats = norm_stats
        self._vmin = np.asarray(norm_stats["vmin"], dtype=np.float32)
        self._vmax = np.asarray(norm_stats["vmax"], dtype=np.float32)

        # 中心像元有效检查
        self.require_valid_center = require_valid_center
        H, W = stack.shape[1], stack.shape[2]
        rows = df["pixel_row"].to_numpy().astype(int)
        cols = df["pixel_col"].to_numpy().astype(int)
        if require_valid_center:
            bad = (rows < 0) | (rows >= H) | (cols < 0) | (cols >= W)
            if bad.any():
                raise ValueError(
                    f"{bad.sum()} 个样本中心落在影像外（period={period}）"
                )
            center_vals = stack[:, rows, cols]  # (C, N)
            invalid_center = ~((center_vals > -9000).all(axis=0) & np.isfinite(center_vals).all(axis=0))
            if invalid_center.any():
                raise ValueError(
                    f"{invalid_center.sum()} 个样本中心像元含 -9999 或 NaN（period={period}）"
                )

        self.rows = rows
        self.cols = cols

    def __len__(self) -> int:
        return len(self.df)

    def __getitem__(self, idx: int) -> Tuple[torch.Tensor, torch.Tensor]:
        cy = int(self.rows[idx])
        cx = int(self.cols[idx])
        patch = self._extract_patch(cy, cx)   # (C, P, P) float32，含原始值域

        # 无效像元填充：邻域内的 -9999 / NaN / 越界补的 NaN 统一替换为 vmin，
        # 归一化后为 0（表示“无信息”）。若直接对 -9999 做 Min-Max，
        # 会得到 -7 万量级的极端值，导致 loss 爆炸（已实测）。
        invalid = (~np.isfinite(patch)) | (patch <= -9000)
        if invalid.any():
            patch = np.where(invalid, self._vmin.reshape(-1, 1, 1), patch)

        # 归一化
        patch = apply_minmax(patch, self._vmin, self._vmax)
        # 边界补零后中心像元不变；-9999 中心已在 __init__ 拦截
        x = torch.from_numpy(patch).contiguous()
        y = torch.tensor(self.labels_0based[idx], dtype=torch.long)
        return x, y

    def get_full_df(self) -> "pd.DataFrame":
        """返回原始样本 DataFrame（含 point_id / split 等），供预测落盘。"""
        import pandas as pd
        return self.df.copy()

    def _extract_patch(self, cy: int, cx: int) -> np.ndarray:
        """以 (cy,cx) 为中心截 PATCH_SIZE×PATCH_SIZE 邻域，越界填 NaN。

        越界填 NaN 而不是 0：0 是真实的反射率下限，无法与“无效”区分；
        NaN 会在 __getitem__ 中与 -9999 一起统一填充为 vmin。
        """
        half = PATCH_SIZE // 2
        C = self.stack.shape[0]
        H, W = self.stack.shape[1], self.stack.shape[2]
        patch = np.full((C, PATCH_SIZE, PATCH_SIZE), np.nan, dtype="float32")
        for i, dy in enumerate(range(-half, half + 1)):
            for j, dx in enumerate(range(-half, half + 1)):
                y, x = cy + dy, cx + dx
                if 0 <= y < H and 0 <= x < W:
                    patch[:, i, j] = self.stack[:, y, x]
        return patch


if __name__ == "__main__":
    # 冒烟：加载 1992 v1_B train，取第 0 个样本，断言 shape 和值域
    ds = PatchDataset("1992", split="train", samples_version="v1_B")
    assert len(ds) > 0, "train 集不应为空"
    x, y = ds[0]
    assert x.shape == (N_CHANNELS, PATCH_SIZE, PATCH_SIZE), f"shape 错：{x.shape}"
    assert x.dtype == torch.float32, f"dtype 错：{x.dtype}"
    assert 0 <= y.item() < 4, f"标签错：{y.item()}"
    assert np.isfinite(x.numpy()).all(), "含 NaN/Inf"
    print("Dataset smoke OK:", len(ds), "samples")
