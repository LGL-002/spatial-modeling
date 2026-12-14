# scripts/n7_spotcheck_points.py
# ============================================================
# D-04 全图核查抽样：2021 RF 分类结果分层随机 200 点。
# 分层按 RF 四类面积比例分配，最少类 ≥30；random_state=42。
# 输出 log/n7_spotcheck/spotcheck_2021_points_v1_B.csv（供人工目视判读）。
# ============================================================
from __future__ import annotations

import csv
import sys
from pathlib import Path

import numpy as np
import rasterio

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))

RF_2021 = ROOT / "result" / "classify" / "classify_2021_rf_v1_A.tif"
OUT_CSV = ROOT / "log" / "n7_spotcheck" / "spotcheck_2021_points_v1_B.csv"
N_TOTAL = 200
MIN_PER_CLASS = 30
SEED = 42
CLASS_NAMES = {1: "urban", 2: "vegetation", 3: "cropland", 4: "water"}


def allocate_quotas(counts: np.ndarray, total: int = N_TOTAL,
                    min_q: int = MIN_PER_CLASS) -> np.ndarray:
    """按类像元数比例分配配额，每类至少 min_q，总和恰为 total。"""
    assert counts.shape == (4,) and (counts > 0).all(), "四类像元数必须为正"
    assert total >= min_q * 4, "总量不足以保证每类下限"
    shares = counts / counts.sum()
    q = np.maximum(np.floor(shares * total), min_q).astype(int)
    # 迭代把剩余名额按比例补给未达比例上限的类
    while q.sum() < total:
        deficit = shares * total - q
        # 优先补“相对缺口”最大的类
        i = int(np.argmax(np.where(q < shares * total + 1, deficit, -np.inf)))
        if not np.isfinite(deficit[i]):
            i = int(np.argmax(np.where(q < total - min_q * 3, 1.0, -np.inf)))
        q[i] += 1
    while q.sum() > total:
        i = int(np.argmax(q - min_q))
        q[i] -= 1
    assert q.sum() == total and (q >= min_q).all(), f"配额分配失败: {q}"
    return q


def sample_points(class_arr: np.ndarray, transform, n_total: int = N_TOTAL,
                  min_q: int = MIN_PER_CLASS, seed: int = SEED) -> list[dict]:
    """分层随机抽样：每类按配额无放回抽取像元，返回点位字典列表。"""
    assert class_arr.ndim == 2, "需要二维分类栅格"
    rng = np.random.default_rng(seed)
    rows_out: list[dict] = []
    quotas = {}
    for code in CLASS_NAMES:
        ys, xs = np.nonzero(class_arr == code)
        quotas[code] = (ys, xs)
    counts = np.array([len(quotas[c][0]) for c in CLASS_NAMES], dtype=float)
    q = allocate_quotas(counts, n_total, min_q)
    pid = 0
    for idx, code in enumerate(CLASS_NAMES):
        ys, xs = quotas[code]
        pick = rng.choice(len(ys), size=int(q[idx]), replace=False)
        for k in pick:
            pid += 1
            r, c = int(ys[k]), int(xs[k])
            x, y = transform * (c + 0.5, r + 0.5)
            rows_out.append({
                "point_id": pid, "pixel_row": r, "pixel_col": c,
                "x": round(x, 3), "y": round(y, 3),
                "rf_class": code, "stratum": CLASS_NAMES[code],
            })
    assert len(rows_out) == n_total, f"点数应 {n_total}，实为 {len(rows_out)}"
    return rows_out


def main() -> None:
    assert RF_2021.exists(), f"RF 2021 栅格未交付: {RF_2021}"
    with rasterio.open(RF_2021) as ds:
        arr = ds.read(1)
        transform = ds.transform
        assert ds.nodata == 0, "RF nodata 应为 0"
    rows = sample_points(arr, transform)
    OUT_CSV.parent.mkdir(parents=True, exist_ok=True)
    with open(OUT_CSV, "w", newline="", encoding="utf-8") as f:
        w = csv.DictWriter(f, fieldnames=list(rows[0].keys()))
        w.writeheader()
        w.writerows(rows)
    # 冒烟断言（纯断言，无 print）
    by_class = {}
    for r in rows:
        by_class[r["rf_class"]] = by_class.get(r["rf_class"], 0) + 1
    assert len(by_class) == 4 and all(v >= MIN_PER_CLASS for v in by_class.values())
    assert sum(by_class.values()) == N_TOTAL
    assert rows[0]["point_id"] == 1 and rows[-1]["point_id"] == N_TOTAL
    ids = [(r["pixel_row"], r["pixel_col"]) for r in rows]
    assert len(set(ids)) == N_TOTAL, "点位不得重复"


if __name__ == "__main__":
    main()
