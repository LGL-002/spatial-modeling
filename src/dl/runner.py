# src/dl/runner.py
# ============================================================
# 单次对照实验运行器：训练 → 早停 → 最佳权重 → 指标 → 速度/显存
# 所有产物落盘到 result/experiment/texture_sampling/{period}/{group}/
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
import torch
import torch.nn as nn
from torch.utils.data import DataLoader, TensorDataset

from src.dl.constants import RANDOM_STATE, CLASS_MAP, N_CHANNELS, PATCH_SIZE
from src.dl.dataset import PatchDataset, load_norm_stats
from src.dl.metrics import compute_all_metrics
from src.dl.models.cnn import SimpleCNN, count_parameters
from src.dl.train import EarlyStopping

logger = logging.getLogger(__name__)

EXPERIMENT_DIR = Path("result/experiment/texture_sampling")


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
    """
    跑一次完整实验并落盘。

    Args:
        period: "1992" / "2021"
        group: "baseline_random" / "texture_stratified"
        samples_version: "v1_B" / "v2_B"
        seed: 随机种子
        batch_size / epochs / lr / patience: 冻结超参
    Returns:
        汇总 dict（同时写入 metrics.json）
    """
    if group not in ("baseline_random", "texture_stratified"):
        raise ValueError(f"group 非法：{group}")

    exp_dir = Path(experiment_dir) / period / group
    exp_dir.mkdir(parents=True, exist_ok=True)

    set_seed(seed)
    device = torch.device("cuda" if torch.cuda.is_available() else "cpu")
    if device.type == "cuda":
        torch.cuda.reset_peak_memory_stats()

    # 归一化统计：两套样本共用同一期同一份
    stats_path = Path(experiment_dir) / f"norm_stats_{period}.json"
    norm_stats = load_norm_stats(stats_path if stats_path.exists() else None,
                                 period, experiment_dir)

    logger.info("[%s/%s] 加载数据集 samples=%s", period, group, samples_version)
    train_ds = PatchDataset(period, "train", samples_version, norm_stats=norm_stats,
                            experiment_dir=experiment_dir)
    valid_ds = PatchDataset(period, "valid", samples_version, norm_stats=norm_stats,
                            experiment_dir=experiment_dir)
    x_train, y_train, train_df = _preload(train_ds)
    x_valid, y_valid, valid_df = _preload(valid_ds)

    train_loader = DataLoader(
        TensorDataset(x_train, y_train),
        batch_size=batch_size, shuffle=True,
        generator=torch.Generator().manual_seed(seed),
    )
    valid_loader = DataLoader(
        TensorDataset(x_valid, y_valid),
        batch_size=batch_size, shuffle=False,
    )

    model = SimpleCNN(N_CHANNELS, len(CLASS_MAP)).to(device)
    n_params = count_parameters(model)
    optimizer = torch.optim.Adam(model.parameters(), lr=lr)
    loss_fn = nn.CrossEntropyLoss()
    early = EarlyStopping(patience=patience, min_delta=min_delta)

    best_state = None
    best_val = float("inf")
    best_epoch = 0
    history = {"epoch": [], "train_loss": [], "val_loss": []}

    if verbose:
        logger.info("[%s/%s] 开始训练：%d train / %d valid，max %d epoch",
                    period, group, len(train_ds), len(valid_ds), epochs)

    t0 = time.time()
    for epoch in range(1, epochs + 1):
        model.train()
        total = 0.0
        for xb, yb in train_loader:
            xb, yb = xb.to(device), yb.to(device)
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
            logger.info("[%s/%s] epoch %3d  train=%.4f  val=%.4f",
                        period, group, epoch, train_loss, val_loss)

        if early.step(val_loss):
            if verbose:
                logger.info("[%s/%s] 早停于 epoch %d", period, group, epoch)
            break

    train_time = time.time() - t0

    # 载入最佳权重评估
    if best_state is not None:
        model.load_state_dict(best_state)
    model.eval()
    probs_all, preds_all = [], []
    with torch.no_grad():
        for xb, _ in valid_loader:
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
    # history.csv
    with open(exp_dir / "history.csv", "w", newline="", encoding="utf-8-sig") as f:
        w = csv.writer(f)
        w.writerow(["epoch", "train_loss", "val_loss"])
        for i in range(len(history["epoch"])):
            w.writerow([history["epoch"][i], history["train_loss"][i], history["val_loss"][i]])
    _save_loss_curve(history, exp_dir / "loss_curve.png")

    # confusion_matrix.csv + png
    with open(exp_dir / "confusion_matrix.csv", "w", newline="", encoding="utf-8-sig") as f:
        w = csv.writer(f)
        w.writerow(["true\\pred"] + [CLASS_MAP[i + 1] for i in range(cm.shape[0])])
        for i in range(cm.shape[0]):
            w.writerow([CLASS_MAP[i + 1]] + cm[i].tolist())
    _save_confusion_plot(cm, exp_dir / "confusion_matrix.png")

    # predictions.csv
    point_ids = valid_df["point_id"].tolist() if "point_id" in valid_df else [""] * len(y_true)
    with open(exp_dir / "predictions.csv", "w", newline="", encoding="utf-8-sig") as f:
        w = csv.writer(f)
        w.writerow(["point_id", "y_true", "y_pred",
                    "prob_0", "prob_1", "prob_2", "prob_3", "correct"])
        for i in range(len(y_true)):
            w.writerow([point_ids[i], int(y_true[i]), int(preds[i]),
                        *[f"{p:.6f}" for p in probs[i]],
                        int(y_true[i] == preds[i])])

    # metrics.json
    metrics_full = {
        **metrics,
        "confusion_matrix": cm.tolist(),
        "period": int(period),
        "group": group,
        "samples_version": samples_version,
        "best_epoch": int(best_epoch),
        "best_val_loss": float(best_val),
        "n_train": len(train_ds),
        "n_valid": len(valid_ds),
        "n_params": int(n_params),
        "train_time_sec": float(train_time),
    }
    with open(exp_dir / "metrics.json", "w", encoding="utf-8") as f:
        json.dump(metrics_full, f, indent=2, ensure_ascii=False)

    # speed.json
    with open(exp_dir / "speed.json", "w", encoding="utf-8") as f:
        json.dump(speed, f, indent=2, ensure_ascii=False)

    # run_config.json
    run_config = {
        "period": int(period),
        "group": group,
        "samples_version": samples_version,
        "seed": seed,
        "batch_size": batch_size,
        "max_epoch": epochs,
        "lr": lr,
        "patience": patience,
        "min_delta": min_delta,
        "optimizer": "Adam",
        "loss": "CrossEntropyLoss",
        "model": "SimpleCNN",
        "patch_size": PATCH_SIZE,
        "n_channels": N_CHANNELS,
        "device": str(device),
        "torch_version": torch.__version__,
        "cuda_available": torch.cuda.is_available(),
        "cudnn_deterministic": True,
        "timestamp": datetime.now().isoformat(timespec="seconds"),
        "git_commit": _git_commit(),
        "data": {
            "feature_stack": f"data/feature/{period}_featureStack_v1_A.tif",
            "samples": f"data/sample/samples/{period}/samples_{period}_{samples_version}.csv",
            "norm_stats": str(stats_path),
        },
    }
    with open(exp_dir / "run_config.json", "w", encoding="utf-8") as f:
        json.dump(run_config, f, indent=2, ensure_ascii=False)

    # 模型权重（不进 Git，按约定放 result/）
    torch.save(model.state_dict(), exp_dir / "model_best.pt")

    logger.info("[%s/%s] 完成：OA=%.4f Kappa=%.4f macroF1=%.4f best_epoch=%d",
                period, group, metrics["oa"], metrics["kappa"],
                metrics["macro_f1"], best_epoch)
    return metrics_full


if __name__ == "__main__":
    logging.basicConfig(level=logging.INFO, format="%(asctime)s %(message)s")
    # 冒烟：1992 v1 只跑 2 epoch，验证全链路
    result = run_experiment("1992", "baseline_random", "v1_B", epochs=2, patience=2)
    assert "oa" in result and 0 <= result["oa"] <= 1
    assert Path("result/experiment/texture_sampling/1992/baseline_random/metrics.json").exists()
    print("runner smoke OK")
