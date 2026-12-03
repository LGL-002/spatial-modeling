# scripts/n2t_dataset_manifest.py
# ============================================================
# 为 v2 空间纹理采样数据集生成可追溯清单（manifest）
# 只读现有文件、计算 SHA256、写元数据；不修改样本数据本身。
# 用法：python scripts/n2t_dataset_manifest.py
# ============================================================
from __future__ import annotations

import hashlib
import json
import platform
import sys
from datetime import datetime
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
if str(ROOT) not in sys.path:
    sys.path.insert(0, str(ROOT))

EXPERIMENT_DIR = Path("result/experiment/texture_sampling")
MANIFEST_PATH = EXPERIMENT_DIR / "dataset_manifest_v2_B.json"
PERIODS = ("1992", "2021")


def sha256_file(path: Path, chunk: int = 1024 * 1024) -> str:
    h = hashlib.sha256()
    with open(path, "rb") as f:
        while True:
            b = f.read(chunk)
            if not b:
                break
            h.update(b)
    return h.hexdigest()


def _file_info(path: Path) -> dict:
    return {
        "path": str(path).replace("\\", "/"),
        "size_bytes": path.stat().st_size,
        "sha256": sha256_file(path),
    }


def _package_versions() -> dict:
    versions = {"python": platform.python_version()}
    for name in ("numpy", "pandas", "geopandas", "rasterio", "shapely", "scikit-learn"):
        try:
            mod = __import__(name)
            versions[name] = getattr(mod, "__version__", "unknown")
        except Exception:
            versions[name] = "not_installed"
    return versions


def _git_commit() -> str | None:
    import subprocess
    try:
        out = subprocess.run(["git", "rev-parse", "HEAD"],
                             capture_output=True, text=True, timeout=5)
        return out.stdout.strip() if out.returncode == 0 else None
    except Exception:
        return None


def build_manifest() -> dict:
    EXPERIMENT_DIR.mkdir(parents=True, exist_ok=True)

    inputs = {}
    for p in PERIODS:
        review = Path(f"data/sample/review_{p}_v1_B.csv")
        stack = Path(f"data/feature/{p}_featureStack_v1_A.tif")
        if review.exists():
            inputs[f"review_{p}"] = _file_info(review)
        if stack.exists():
            inputs[f"feature_stack_{p}"] = _file_info(stack)

    outputs = {}
    for p in PERIODS:
        d = Path(f"data/sample/samples/{p}")
        files = {}
        for ext in ("csv", "shp", "shx", "dbf", "prj", "cpg"):
            f = d / f"samples_{p}_v2_B.{ext}"
            if f.exists():
                files[ext] = _file_info(f)
        outputs[p] = files

    audit = {}
    for p in PERIODS:
        for name in (f"texture_strata_{p}_v2_B.csv", "strata_quota.json", "overlap_v1_v2.csv"):
            f = EXPERIMENT_DIR / "samples_audit" / p / name
            if f.exists():
                audit[f"{p}/{name}"] = _file_info(f)

    manifest = {
        "dataset_id": "samples_texture_stratified_v2_B",
        "display_name": "N2 空间纹理分层采样数据集",
        "version": "v2_B",
        "status": "local_only_pending_evaluation",
        "generated_at": datetime.now().isoformat(timespec="seconds"),
        "owner": "成员B 唐磊",
        "usage_policy": {
            "n3_n4_current_version": "not_included",
            "enable_condition": "仅当 N3/N4 使用现有 v1 数据效果不达预期时，再评估启用本数据集",
            "delivery": "暂不向成员A交付共享，仅本地留存",
            "approval_required_for_promotion": "作为 N3/N4 标准输入前需成员A按交接规则验收",
        },
        "generator": {
            "script": "scripts/n2t_build_texture_samples.py",
            "reproduce_command": "python scripts/n2t_build_texture_samples.py",
            "working_directory": str(ROOT).replace("\\", "/"),
            "parameters": {
                "quota_per_class": 120,
                "n_strata": 3,
                "texture_band": "GLCM_HOM (band 13, 1-based)",
                "random_state": 42,
                "split": "stratified 7:3, seed=42",
            },
            "deterministic": True,
        },
        "inputs": inputs,
        "outputs": outputs,
        "audit": audit,
        "software": _package_versions(),
        "git_commit": _git_commit(),
        "notes": [
            "manifest 只读现有数据并计算校验值，不修改样本文件。",
            "重建数据后应重新运行本脚本刷新 manifest，保证校验值与文件一致。",
        ],
    }
    return manifest


def main():
    manifest = build_manifest()
    with open(MANIFEST_PATH, "w", encoding="utf-8") as f:
        json.dump(manifest, f, indent=2, ensure_ascii=False)
    print(f"manifest written: {MANIFEST_PATH}")
    return 0


if __name__ == "__main__":
    sys.exit(main())
