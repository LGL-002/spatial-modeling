# src/dl/runner.py
# ============================================================
# 训练运行器：训练 → 早停 → 最佳权重 → 指标 → 速度/显存
# - run_experiment：N2 采样对照实验（沿用 result/experiment/ 布局）
# - run_n4：N4 正式交付（权重 → result/classify，精度 → result/accuracy，
#           训练记录 → log/N4）
# ============================================================
from __future__ import annotations

import csv
import json
import logging
import subprocess
import time
from datetime import datetime
from pathlib import Path
from typing import Dict, Optional, Tuple

import numpy as np
import pandas as pd
import torch
import torch.nn as nn
from torch.utils.data import DataLoader, TensorDataset

from src.dl.constants import RANDOM_STATE, CLASS_MAP, N_CHANNELS, PATCH_SIZE
from src.dl.dataset import PatchDataset, load_norm_stats
from src.dl.inner_split import split_subset_masks
from src.dl.metrics import compute_all_metrics
from src.dl.models.cnn import SimpleCNN, count_parameters
from src.dl.models.transformer import TinyViT
from src.dl.train import EarlyStopping

logger = logging.getLogger(__name__)

EXPERIMENT_DIR = Path("result/experiment/texture_sampling")
# N4 交付路径（AGENTS.md §四 + 约定 §7：要素_期次_版本_负责人）
N4_LOG_DIR = Path("log/N4")
N4_V2_LOG_DIR = Path("log/N4_v2")
N4_CLASSIFY_DIR = Path("result/classify")
N4_ACCURACY_DIR = Path("result/accuracy")
# 与 N2 对照实验共用同一份冻结归一化统计，保证预处理口径一致
NORM_STATS_DIR = Path("result/experiment/texture_sampling")

MODEL_REGISTRY = {
    "cnn": SimpleCNN,
    "vit": TinyViT,
    "transformer": TinyViT,   # 兼容别名，输出统一归一化为 vit
}

# 交付物命名统一用规范名（见 N3→N4 交接 ReadMe §三.5：model_vit_* / classify_*_vit_*）
MODEL_ALIASES = {"transformer": "vit"}


def normalize_model_name(model_name: str) -> str:
    """把别名映射到交付物规范名：transformer → vit。"""
    return MODEL_ALIASES.get(model_name, model_name)


def build_model(model_name: str, in_channels: int = N_CHANNELS,
                n_classes: int = len(CLASS_MAP)) -> nn.Module:
    """按名称构建模型；训练与推理共用同一入口，避免结构不一致。"""
    canonical = normalize_model_name(model_name)
    if canonical not in MODEL_REGISTRY:
        raise ValueError(
            f"model_name 非法：{model_name}，可选 {sorted({'cnn', 'vit'})}（transformer 为 vit 别名）"
        )
    return MODEL_REGISTRY[canonical](in_channels, n_classes)


def augment_batch(x: torch.Tensor) -> torch.Tensor:
    """训练集数据增强：随机水平/垂直翻转 + 随机 90° 旋转。

    仅作用于训练批；决策基于已由 set_seed 固定的全局 torch RNG，保证可复现。
    输入 (B, C, H, W)，返回同形状。
    """
    if torch.rand(1).item() < 0.5:
        x = torch.flip(x, dims=[-1])
    if torch.rand(1).item() < 0.5:
        x = torch.flip(x, dims=[-2])
    k = int(torch.randint(0, 4, (1,)).item())
    if k:
        x = torch.rot90(x, k=k, dims=[-2, -1])
    return x


def compute_class_weights(y_train: torch.Tensor, n_classes: int) -> torch.Tensor:
    """按训练集各类频数的逆频率计算类别权重（sklearn 口径）。

    类别均衡时权重退化为全 1，仍落盘以满足"类别加权"口径。
    """
    counts = np.bincount(y_train.numpy().astype(int), minlength=n_classes).astype(np.float64)
    weights = counts.sum() / (n_classes * np.maximum(counts, 1))
    return torch.from_numpy(weights).float()


def set_seed(seed: int = RANDOM_STATE) -> None:
    """固定 Python / NumPy / PyTorch / CUDA 随机源。"""
    import random
    random.seed(seed)
    np.random.seed(seed)
    torch.manual_seed(seed)
    if torch.cuda.is_available():
        torch.cuda.manual_seed_all(seed)
    torch.backends.cudnn.deterministic = True
    torch.backends.cudnn.benchmark = False


def _preload(ds: PatchDataset) -> Tuple[torch.Tensor, torch.Tensor, "pd.DataFrame"]:
    """把整个 Dataset 预读进内存张量，避免训练时反复做 9×9 切片。"""
    xs, ys = [], []
    for i in range(len(ds)):
        x, y = ds[i]
        xs.append(x)
        ys.append(y)
    return torch.stack(xs), torch.stack(ys), ds.get_full_df()


def _git_commit() -> Optional[str]:
    try:
        out = subprocess.run(
            ["git", "rev-parse", "HEAD"],
            capture_output=True, text=True, timeout=5,
        )
        if out.returncode == 0:
            return out.stdout.strip()
    except Exception:
        pass
    return None


def _save_loss_curve(history: Dict[str, list], out_path: Path) -> None:
    import matplotlib
    matplotlib.use("Agg")
    import matplotlib.pyplot as plt

    epochs = list(range(1, len(history["train_loss"]) + 1))
    fig, ax = plt.subplots(figsize=(6, 4), dpi=150)
    ax.plot(epochs, history["train_loss"], label="train_loss", linewidth=1.5)
    ax.plot(epochs, history["val_loss"], label="val_loss", linewidth=1.5)
    ax.set_xlabel("epoch")
    ax.set_ylabel("loss")
    ax.set_title("Loss curve")
    ax.grid(alpha=0.3)
    ax.legend()
    fig.tight_layout()
    fig.savefig(out_path)
    plt.close(fig)


def _save_confusion_plot(cm: np.ndarray, out_path: Path) -> None:
    import matplotlib
    matplotlib.use("Agg")
    import matplotlib.pyplot as plt

    fig, ax = plt.subplots(figsize=(4.5, 4), dpi=150)
    im = ax.imshow(cm, cmap="Blues")
    # cm 是 0-based 索引（0..3），CLASS_MAP 的键是 1..4，需 +1 映射
    labels = [CLASS_MAP[i + 1] for i in range(cm.shape[0])]
    ax.set_xticks(range(len(labels)))
    ax.set_yticks(range(len(labels)))
    ax.set_xticklabels(labels, rotation=30, ha="right", fontsize=8)
    ax.set_yticklabels(labels, fontsize=8)
    ax.set_xlabel("predicted")
    ax.set_ylabel("true")
    ax.set_title("Confusion matrix")
    for i in range(cm.shape[0]):
        for j in range(cm.shape[1]):
            ax.text(j, i, str(int(cm[i, j])), ha="center", va="center",
                    color="white" if cm[i, j] > cm.max() / 2 else "black", fontsize=8)
    fig.colorbar(im, ax=ax, fraction=0.046, pad=0.04)
    fig.tight_layout()
    fig.savefig(out_path)
    plt.close(fig)


def _measure_speed(model: nn.Module, x: torch.Tensor, device: torch.device,
                   batch_size: int = 16, warmup: int = 10, rounds: int = 3) -> Dict:
    """测推理速度：warmup 后重复 3 轮，取中位数。返回 patch/s 与 ms/patch。"""
    model.eval()
    n = x.shape[0]
    batches = [x[i:i + batch_size] for i in range(0, n, batch_size)]

    with torch.no_grad():
        # warmup
        for i in range(min(warmup, len(batches))):
            model(batches[i].to(device))
        if device.type == "cuda":
            torch.cuda.synchronize()

        elapsed = []
        for _ in range(rounds):
            t0 = time.perf_counter()
            for b in batches:
                model(b.to(device))
            if device.type == "cuda":
                torch.cuda.synchronize()
            elapsed.append(time.perf_counter() - t0)

    med = float(np.median(elapsed))
    return {
        "n_patches": int(n),
        "batch_size": int(batch_size),
        "rounds": rounds,
        "elapsed_sec_median": med,
        "patches_per_sec": float(n / med) if med > 0 else None,
        "ms_per_patch": float(med / n * 1000) if n > 0 else None,
    }


def _write_accuracy_outputs(accuracy_dir: Path, period: str, model_name: str,
                            samples_version: str, metrics: Dict,
                            cm: np.ndarray) -> None:
    """
    按 A 侧 N3 口径写混淆矩阵与精度报告，便于 N5 五模型对比直接合并。

    confusionMatrix：行为真实、列为预测，行列为 0—4，末行末列合计。
    accuracyReport：单行汇总 OA/Kappa/macro-F1 与各类 PA/UA/F1。
    """
    accuracy_dir.mkdir(parents=True, exist_ok=True)
    n_classes = len(CLASS_MAP)

    cm_path = accuracy_dir / f"confusionMatrix_{period}_{model_name}_{samples_version}.csv"
    with open(cm_path, "w", newline="", encoding="utf-8-sig") as f:
        w = csv.writer(f)
        w.writerow(["true\\pred"] + list(range(n_classes + 1)) + ["total"])
        # 行列为 0—4；cm 的 0-based 索引 0..3 对应 class_code 1..4，
        # class 0 在本验证集无样本、也无预测，整行整列为 0
        for label in range(n_classes + 1):
            if label == 0:
                row = [0] * (n_classes + 1)
            else:
                row = [0] + [int(cm[label - 1, j]) for j in range(n_classes)]
            w.writerow([label] + row + [sum(row)])
        col_totals = [0] + [int(cm[:, j].sum()) for j in range(n_classes)]
        w.writerow(["total"] + col_totals + [int(cm.sum())])

    report_path = accuracy_dir / f"accuracyReport_{period}_{model_name}_{samples_version}.csv"
    with open(report_path, "w", newline="", encoding="utf-8-sig") as f:
        w = csv.writer(f)
        header = ["model", "period", "n_valid", "OA", "Kappa", "F1_macro"]
        for c in range(n_classes):
            header += [f"PA_{c + 1}", f"UA_{c + 1}", f"F1_{c + 1}"]
        w.writerow(header)
        row = [model_name, period, metrics["n_samples"],
               f"{metrics['oa']:.6f}", f"{metrics['kappa']:.6f}",
               f"{metrics['macro_f1']:.6f}"]
        for c in range(n_classes):
            row += [f"{metrics['per_class_recall'][c]:.6f}",
                    f"{metrics['per_class_precision'][c]:.6f}",
                    f"{metrics['per_class_f1'][c]:.6f}"]
        w.writerow(row)


def _write_model_card(work_dir: Path, period: str, model_name: str,
                      samples_version: str, n_params: int, metrics: Dict,
                      run_config: Dict, use_inner: bool = False,
                      sample_version: Optional[str] = None) -> None:
    """每次训练写一张模型卡，固定结构、超参、种子、数据与结果，便于复现。

    sample_version：实际加载的样本版本（如 v1_B）；samples_version：产物标注版本。
    二者解耦时（v2 口径）必须分别写明，避免把产物版本误读为样本版本。
    """
    loaded = sample_version or samples_version
    lines = [
        f"# Model card · {model_name} · {period} · {samples_version}",
        "",
        "| 字段 | 值 |",
        "|---|---|",
        f"| 模型 | {model_name} |",
        f"| 期次 | {period} |",
        f"| 样本版本（加载） | {loaded} |",
        f"| 产物标注版本 | {samples_version} |",
        f"| 参数量 | {n_params} |",
        f"| 输入 | 14×{PATCH_SIZE}×{PATCH_SIZE} patch，Min-Max [0,1] |",
        f"| 优化器 | {run_config['optimizer']} |",
        f"| 学习率 | {run_config['lr']} |",
        f"| Batch size | {run_config['batch_size']} |",
        f"| 最大 Epoch | {run_config['max_epoch']} |",
        f"| 早停 patience | {run_config['patience']} |",
        f"| 损失函数 | {run_config['loss']} |",
        f"| 数据增强 | {'翻转+90°旋转（仅训练集）' if run_config['augment'] else '无'} |",
        f"| 类别加权 | {run_config['class_weights']} |",
        f"| 随机种子 | {run_config['seed']} |",
        f"| 最佳 Epoch{'（内层早停）' if use_inner else ''} | {metrics['best_epoch']} |",
        f"| 最佳{'内层 val' if use_inner else '验证'}损失 | {metrics['best_val_loss']:.6f} |",
        f"| 设备 | {run_config['device']} |",
        f"| torch | {run_config['torch_version']} |",
        f"| 训练时间 | {metrics['train_time_sec']:.2f} s |",
        "",
        f"## {'官方验证集精度（仅评价一次，未参与早停）' if use_inner else '验证集精度'}",
        "",
        "| 指标 | 值 |",
        "|---|---|",
        f"| OA | {metrics['oa']:.6f} |",
        f"| Kappa | {metrics['kappa']:.6f} |",
        f"| macro-F1 | {metrics['macro_f1']:.6f} |",
    ]
    for c, name in CLASS_MAP.items():
        idx = c - 1
        lines.append(
            f"| {name} PA / UA / F1 | "
            f"{metrics['per_class_recall'][idx]:.6f} / "
            f"{metrics['per_class_precision'][idx]:.6f} / "
            f"{metrics['per_class_f1'][idx]:.6f} |"
        )
    lines += [
        "",
        "## 数据",
        "",
        f"- 特征堆栈：`{run_config['data']['feature_stack']}`",
        f"- 样本：`{run_config['data']['samples']}`",
        f"- 归一化统计：`{run_config['data']['norm_stats']}`",
        "",
    ]
    (work_dir / "model_card.md").write_text("\n".join(lines), encoding="utf-8")


def _run_core(
    period: str,
    model_name: str,
    samples_version: str,
    work_dir: Path,
    weights_path: Path,
    norm_stats_path: Path,
    sample_version: Optional[str] = None,
    seed: int = RANDOM_STATE,
    batch_size: int = 16,
    epochs: int = 80,
    lr: float = 1e-3,
    patience: int = 10,
    min_delta: float = 1e-4,
    augment: bool = False,
    use_class_weight: bool = False,
    accuracy_dir: Optional[Path] = None,
    group: Optional[str] = None,
    inner_split_df: Optional[pd.DataFrame] = None,
    inner_split_path: Optional[str] = None,
    verbose: bool = True,
) -> Dict:
    """训练 + 验证 + 尽早停 + 落盘（N2/N4 共用核心）。

    v1 口径（inner_split_df=None）：train/valid 直接来自官方 split，valid 同时
        用于早停与报告（保留旧行为，不破坏 N2 实验与既有测试）。
    v2 口径（inner_split_df 非空）：仅 inner_train 训练、inner_val 早停；
        官方 valid（144 点）在训练结束后只评价一次，不参与早停。
    """
    model_name = normalize_model_name(model_name)
    work_dir = Path(work_dir)
    work_dir.mkdir(parents=True, exist_ok=True)
    weights_path = Path(weights_path)
    weights_path.parent.mkdir(parents=True, exist_ok=True)
    label = f"{model_name}/{period}" + (f"/{group}" if group else "")

    set_seed(seed)
    device = torch.device("cuda" if torch.cuda.is_available() else "cpu")
    if device.type == "cuda":
        torch.cuda.reset_peak_memory_stats()

    norm_stats_path = Path(norm_stats_path)
    norm_stats = load_norm_stats(
        norm_stats_path if norm_stats_path.exists() else None,
        period, norm_stats_path.parent,
    )

    loaded_version = sample_version or samples_version
    logger.info("[%s] 加载数据集 samples=%s（产物标注版本=%s）",
                label, loaded_version, samples_version)
    train_ds = PatchDataset(period, "train", loaded_version, norm_stats=norm_stats,
                            experiment_dir=norm_stats_path.parent)
    valid_ds = PatchDataset(period, "valid", loaded_version, norm_stats=norm_stats,
                            experiment_dir=norm_stats_path.parent)
    x_train, y_train, train_df = _preload(train_ds)
    x_valid, y_valid, valid_df = _preload(valid_ds)

    use_inner = inner_split_df is not None
    if use_inner:
        # v2：从官方 train 切 inner_train / inner_val；官方 valid 仅最终评价一次
        tr_mask, iv_mask = split_subset_masks(train_df, inner_split_df, period)
        if tr_mask.sum() == 0 or iv_mask.sum() == 0:
            raise ValueError("内层划分后 inner_train / inner_val 为空，检查 inner_split_df")
        x_tr, y_tr = x_train[tr_mask], y_train[tr_mask]
        x_iv, y_iv = x_train[iv_mask], y_train[iv_mask]
        n_inner_train, n_inner_val = int(tr_mask.sum()), int(iv_mask.sum())
    else:
        x_tr, y_tr = x_train, y_train        # v1：全量 train 训练
        x_iv, y_iv = x_valid, y_valid        # v1：官方 valid 兼作早停（旧行为）
        n_inner_train, n_inner_val = len(train_ds), len(valid_ds)

    train_loader = DataLoader(
        TensorDataset(x_tr, y_tr),
        batch_size=batch_size, shuffle=True,
        generator=torch.Generator().manual_seed(seed),
    )
    valid_loader = DataLoader(      # 早停用：v1=官方valid，v2=inner_val
        TensorDataset(x_iv, y_iv),
        batch_size=batch_size, shuffle=False,
    )
    official_loader = DataLoader(   # 最终评价：始终是官方 valid（v1 与 valid_loader 相同）
        TensorDataset(x_valid, y_valid),
        batch_size=batch_size, shuffle=False,
    )

    model = build_model(model_name, N_CHANNELS, len(CLASS_MAP)).to(device)
    n_params = count_parameters(model)
    optimizer = torch.optim.Adam(model.parameters(), lr=lr)
    class_weights = (compute_class_weights(y_tr, len(CLASS_MAP))
                     if use_class_weight else None)
    if class_weights is not None:
        loss_fn = nn.CrossEntropyLoss(weight=class_weights.to(device))
        logger.info("[%s] 类别权重 = %s", label,
                    [round(v, 4) for v in class_weights.tolist()])
    else:
        loss_fn = nn.CrossEntropyLoss()
    early = EarlyStopping(patience=patience, min_delta=min_delta)

    best_state = None
    best_val = float("inf")
    best_epoch = 0
    history = {"epoch": [], "train_loss": [], "val_loss": []}

    if verbose:
        if use_inner:
            logger.info("[%s] v2 开始训练：inner_train=%d / inner_val=%d（早停），"
                        "官方 valid=%d 仅最终评价，max %d epoch，params=%d%s",
                        label, n_inner_train, n_inner_val, len(valid_ds),
                        epochs, n_params, "，augment=on" if augment else "")
        else:
            logger.info("[%s] 开始训练：%d train / %d valid，max %d epoch，params=%d%s",
                        label, len(train_ds), len(valid_ds), epochs, n_params,
                        "，augment=on" if augment else "")

    t0 = time.time()
    for epoch in range(1, epochs + 1):
        model.train()
        total = 0.0
        for xb, yb in train_loader:
            xb, yb = xb.to(device), yb.to(device)
            if augment:
                xb = augment_batch(xb)
            optimizer.zero_grad()
            loss = loss_fn(model(xb), yb)
            loss.backward()
            optimizer.step()
            total += loss.item()
        train_loss = total / max(len(train_loader), 1)

        model.eval()
        total = 0.0
        with torch.no_grad():
            for xb, yb in valid_loader:
                xb, yb = xb.to(device), yb.to(device)
                total += loss_fn(model(xb), yb).item()
        val_loss = total / max(len(valid_loader), 1)

        history["epoch"].append(epoch)
        history["train_loss"].append(train_loss)
        history["val_loss"].append(val_loss)

        if val_loss < best_val - min_delta:
            best_val = val_loss
            best_epoch = epoch
            best_state = {k: v.detach().cpu().clone() for k, v in model.state_dict().items()}

        if verbose and (epoch == 1 or epoch % 10 == 0):
            logger.info("[%s] epoch %3d  train=%.4f  val=%.4f",
                        label, epoch, train_loss, val_loss)

        if early.step(val_loss):
            if verbose:
                logger.info("[%s] 早停于 epoch %d", label, epoch)
            break

    train_time = time.time() - t0

    # 载入最佳权重评估
    if best_state is not None:
        model.load_state_dict(best_state)
    model.eval()
    probs_all, preds_all = [], []
    with torch.no_grad():
        for xb, _ in official_loader:
            logits = model(xb.to(device))
            probs = torch.softmax(logits, dim=1)
            probs_all.append(probs.cpu().numpy())
            preds_all.append(logits.argmax(dim=1).cpu().numpy())
    probs = np.concatenate(probs_all, axis=0)
    preds = np.concatenate(preds_all, axis=0)
    y_true = y_valid.numpy().astype(int)

    metrics = compute_all_metrics(y_true, preds, len(CLASS_MAP))
    cm = metrics.pop("cm")

    # 速度与显存
    speed = _measure_speed(model, x_valid, device, batch_size=batch_size)
    if device.type == "cuda":
        speed["peak_memory_allocated_mb"] = float(
            torch.cuda.max_memory_allocated() / 1024 ** 2)
        speed["peak_memory_reserved_mb"] = float(
            torch.cuda.max_memory_reserved() / 1024 ** 2)
    else:
        speed["peak_memory_allocated_mb"] = None
        speed["peak_memory_reserved_mb"] = None

    # ---------- 落盘 ----------
    with open(work_dir / "history.csv", "w", newline="", encoding="utf-8-sig") as f:
        w = csv.writer(f)
        if use_inner:
            w.writerow(["epoch", "inner_train_loss", "inner_val_loss"])
        else:
            w.writerow(["epoch", "train_loss", "val_loss"])
        for i in range(len(history["epoch"])):
            w.writerow([history["epoch"][i], history["train_loss"][i], history["val_loss"][i]])
    _save_loss_curve(history, work_dir / "loss_curve.png")

    with open(work_dir / "confusion_matrix.csv", "w", newline="", encoding="utf-8-sig") as f:
        w = csv.writer(f)
        w.writerow(["true\\pred"] + [CLASS_MAP[i + 1] for i in range(cm.shape[0])])
        for i in range(cm.shape[0]):
            w.writerow([CLASS_MAP[i + 1]] + cm[i].tolist())
    _save_confusion_plot(cm, work_dir / "confusion_matrix.png")

    point_ids = valid_df["point_id"].tolist() if "point_id" in valid_df else [""] * len(y_true)
    with open(work_dir / "predictions.csv", "w", newline="", encoding="utf-8-sig") as f:
        w = csv.writer(f)
        w.writerow(["point_id", "y_true", "y_pred",
                    "prob_0", "prob_1", "prob_2", "prob_3", "correct"])
        for i in range(len(y_true)):
            w.writerow([point_ids[i], int(y_true[i]), int(preds[i]),
                        *[f"{p:.6f}" for p in probs[i]],
                        int(y_true[i] == preds[i])])

    metrics_full = {
        **metrics,
        "confusion_matrix": cm.tolist(),
        "period": int(period),
        "group": group,
        "model": model_name,
        "samples_version": samples_version,
        "best_epoch": int(best_epoch),
        "best_val_loss": float(best_val),
        "n_train": len(train_ds),
        "n_valid": len(valid_ds),
        "n_params": int(n_params),
        "train_time_sec": float(train_time),
    }
    if use_inner:
        # v2：早停来自 inner_val，官方 valid 只评一次 → 显式标注两套指标
        metrics_full.update({
            "use_inner": True,
            "inner_best_epoch": int(best_epoch),
            "inner_best_loss": float(best_val),
            "n_inner_train": n_inner_train,
            "n_inner_val": n_inner_val,
            "n_official_valid": len(valid_ds),
            "official_valid_OA": float(metrics["oa"]),
            "official_valid_Kappa": float(metrics["kappa"]),
            "official_valid_F1": float(metrics["macro_f1"]),
            "official_valid_PA": [float(v) for v in metrics["per_class_recall"]],
            "official_valid_UA": [float(v) for v in metrics["per_class_precision"]],
        })
    with open(work_dir / "metrics.json", "w", encoding="utf-8") as f:
        json.dump(metrics_full, f, indent=2, ensure_ascii=False)

    with open(work_dir / "speed.json", "w", encoding="utf-8") as f:
        json.dump(speed, f, indent=2, ensure_ascii=False)

    run_config = {
        "period": int(period),
        "group": group,
        "model": model_name,
        "samples_version": samples_version,
        "seed": seed,
        "batch_size": batch_size,
        "max_epoch": epochs,
        "lr": lr,
        "patience": patience,
        "min_delta": min_delta,
        "augment": bool(augment),
        "augment_ops": ["hflip", "vflip", "rot90"] if augment else [],
        "use_class_weight": bool(use_class_weight),
        "class_weights": (class_weights.tolist() if class_weights is not None else None),
        "optimizer": "Adam",
        "loss": "CrossEntropyLoss" + ("(weighted)" if use_class_weight else ""),
        "patch_size": PATCH_SIZE,
        "n_channels": N_CHANNELS,
        "device": str(device),
        "torch_version": torch.__version__,
        "cuda_available": torch.cuda.is_available(),
        "cudnn_deterministic": True,
        "timestamp": datetime.now().isoformat(timespec="seconds"),
        "git_commit": _git_commit(),
        "use_official_valid_once": bool(use_inner),
        "inner_split": (
            f"inner_split/inner_split_{period}_{loaded_version}.csv"
            if inner_split_path else None
        ),
        "data": {
            "feature_stack": f"data/feature/{period}_featureStack_v1_A.tif",
            "samples": f"data/sample/samples/{period}/samples_{period}_{loaded_version}.csv",
            "samples_loaded_version": loaded_version,
            "output_version": samples_version,
            "norm_stats": str(norm_stats_path),
        },
    }
    with open(work_dir / "run_config.json", "w", encoding="utf-8") as f:
        json.dump(run_config, f, indent=2, ensure_ascii=False)

    # 模型权重（不进 Git，按约定放 result/classify/）
    torch.save(model.state_dict(), weights_path)

    if accuracy_dir is not None:
        _write_accuracy_outputs(
            Path(accuracy_dir), period, model_name, samples_version,
            {**metrics_full, "n_samples": metrics["n_samples"]}, cm,
        )

    _write_model_card(work_dir, period, model_name, samples_version,
                      n_params, metrics_full, run_config, use_inner=use_inner,
                      sample_version=loaded_version)

    logger.info("[%s] 完成：OA=%.4f Kappa=%.4f macroF1=%.4f best_epoch=%d",
                label, metrics["oa"], metrics["kappa"],
                metrics["macro_f1"], best_epoch)
    return metrics_full


def run_experiment(
    period: str,
    group: str,
    samples_version: str,
    seed: int = RANDOM_STATE,
    batch_size: int = 16,
    epochs: int = 80,
    lr: float = 1e-3,
    patience: int = 10,
    min_delta: float = 1e-4,
    experiment_dir: str | Path = EXPERIMENT_DIR,
    verbose: bool = True,
) -> Dict:
    """N2 采样对照实验入口（布局与产物名保持不变）。"""
    if group not in ("baseline_random", "texture_stratified"):
        raise ValueError(f"group 非法：{group}")

    experiment_dir = Path(experiment_dir)
    exp_dir = experiment_dir / period / group
    return _run_core(
        period=period,
        model_name="cnn",
        samples_version=samples_version,
        work_dir=exp_dir,
        weights_path=exp_dir / "model_best.pt",
        norm_stats_path=experiment_dir / f"norm_stats_{period}.json",
        seed=seed, batch_size=batch_size, epochs=epochs, lr=lr,
        patience=patience, min_delta=min_delta,
        accuracy_dir=None, group=group, verbose=verbose,
    )


def run_n4(
    period: str,
    model_name: str,
    samples_version: str = "v1_B",
    seed: int = RANDOM_STATE,
    batch_size: int = 16,
    epochs: int = 80,
    lr: float = 1e-3,
    patience: int = 10,
    min_delta: float = 1e-4,
    log_dir: str | Path = N4_LOG_DIR,
    classify_dir: str | Path = N4_CLASSIFY_DIR,
    accuracy_dir: str | Path = N4_ACCURACY_DIR,
    verbose: bool = True,
) -> Dict:
    """
    N4 正式训练入口：权重、精度报告、训练记录分别按约定落盘。

    遵循 N3→N4 交接口径：model_name 规范名为 cnn / vit（transformer 为别名）；
    启用训练集数据增强（翻转+90°旋转）与类别加权（逆频率），早停选最佳 epoch。

    产物：
        result/classify/model_{model}_{period}_{version}.pt
        result/accuracy/{confusionMatrix,accuracyReport}_{period}_{model}_{version}.csv
        log/N4/{model}_{period}/（history / predictions / metrics / run_config / model_card）
    """
    classify_dir = Path(classify_dir)
    work_dir = Path(log_dir) / f"{normalize_model_name(model_name)}_{period}"
    return _run_core(
        period=period,
        model_name=model_name,
        samples_version=samples_version,
        work_dir=work_dir,
        weights_path=classify_dir / f"model_{normalize_model_name(model_name)}_{period}_{samples_version}.pt",
        norm_stats_path=NORM_STATS_DIR / f"norm_stats_{period}.json",
        seed=seed, batch_size=batch_size, epochs=epochs, lr=lr,
        patience=patience, min_delta=min_delta,
        augment=True, use_class_weight=True,
        accuracy_dir=Path(accuracy_dir), group=None, verbose=verbose,
    )


def run_n4_v2(
    period: str,
    model_name: str,
    inner_split_df: pd.DataFrame,
    inner_split_path: Optional[str] = None,
    samples_version: str = "v2_B",
    sample_version: str = "v1_B",
    seed: int = RANDOM_STATE,
    batch_size: int = 16,
    epochs: int = 80,
    lr: float = 1e-3,
    patience: int = 10,
    min_delta: float = 1e-4,
    log_dir: str | Path = N4_V2_LOG_DIR,
    classify_dir: str | Path = N4_CLASSIFY_DIR,
    accuracy_dir: str | Path = N4_ACCURACY_DIR,
    verbose: bool = True,
) -> Dict:
    """N4 v2 训练入口：内层划分早停 + 官方验证集只评一次。

    与 run_n4 的差异：
      - inner_split_df 非空 → 训练用 inner_train、早停用 inner_val；
      - 官方 valid（144 点）仅在载入最佳权重后评价一次，不参与早停；
      - 样本加载用 sample_version（默认 v1_B，官方 N2 样本），产物标注用
        samples_version（默认 v2_B）——二者必须解耦，因为 v2_B 样本文件是
        texture_sampling 对照变体，与官方 v1_B 点集不相交。
    """
    canonical = normalize_model_name(model_name)
    classify_dir = Path(classify_dir)
    work_dir = Path(log_dir) / f"{canonical}_{period}"
    return _run_core(
        period=period, model_name=model_name, samples_version=samples_version,
        work_dir=work_dir,
        weights_path=classify_dir / f"model_{canonical}_{period}_{samples_version}.pt",
        norm_stats_path=NORM_STATS_DIR / f"norm_stats_{period}.json",
        sample_version=sample_version,
        seed=seed, batch_size=batch_size, epochs=epochs, lr=lr,
        patience=patience, min_delta=min_delta,
        augment=True, use_class_weight=True,
        accuracy_dir=Path(accuracy_dir), group=None,
        inner_split_df=inner_split_df, inner_split_path=inner_split_path,
        verbose=verbose,
    )


if __name__ == "__main__":
    logging.basicConfig(level=logging.INFO, format="%(asctime)s %(message)s")
    # 冒烟：1992 v1 只跑 2 epoch，验证全链路（临时目录，不污染正式产物）
    import tempfile
    with tempfile.TemporaryDirectory() as tmp:
        result = _run_core(
            period="1992", model_name="cnn", samples_version="v1_B",
            work_dir=Path(tmp) / "work",
            weights_path=Path(tmp) / "model.pt",
            norm_stats_path=Path(tmp) / "norm_stats_1992.json",
            epochs=2, patience=2, verbose=False,
        )
        assert "oa" in result and 0 <= result["oa"] <= 1
        assert (Path(tmp) / "work" / "metrics.json").exists()
        assert (Path(tmp) / "model.pt").exists()
    print("runner smoke OK")
