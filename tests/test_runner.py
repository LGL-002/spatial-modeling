# tests/test_runner.py
# 训练运行器单元测试：1-2 epoch 跑通、产物齐全、指标范围
from pathlib import Path

import numpy as np
import pytest
import torch

from src.dl.constants import N_CHANNELS, PATCH_SIZE
from src.dl.runner import (
    MODEL_ALIASES, _write_accuracy_outputs, augment_batch, build_model,
    compute_class_weights, normalize_model_name, run_experiment, run_n4,
)
from src.dl.models.transformer import TinyViT  # 内部模块名；交付别名统一为 vit

HAS_1992 = Path("data/feature/1992_featureStack_v1_A.tif").exists()
HAS_SAMPLES = Path("data/sample/samples/1992/samples_1992_v1_B.csv").exists()


@pytest.mark.parametrize("model_name", ["cnn", "vit", "transformer"])
def test_build_model_forward_shape(model_name):
    model = build_model(model_name).eval()
    x = torch.zeros(2, N_CHANNELS, PATCH_SIZE, PATCH_SIZE)
    with torch.no_grad():
        out = model(x)
    assert out.shape == (2, 4)


def test_build_model_rejects_unknown_name():
    with pytest.raises(ValueError):
        build_model("resnet")


def test_normalize_model_name_alias():
    assert normalize_model_name("transformer") == "vit"
    assert normalize_model_name("vit") == "vit"
    assert normalize_model_name("cnn") == "cnn"
    assert MODEL_ALIASES == {"transformer": "vit"}


def test_build_model_vit_and_transformer_same_class():
    assert type(build_model("vit")) is TinyViT
    assert type(build_model("transformer")) is TinyViT


def test_augment_batch_preserves_shape():
    x = torch.arange(2 * 3 * 7 * 7, dtype=torch.float32).reshape(2, 3, 7, 7)
    torch.manual_seed(42)
    y = augment_batch(x)
    assert y.shape == x.shape
    assert y.dtype == x.dtype


def test_augment_batch_reproducible_under_seed():
    from src.dl.runner import set_seed
    x = torch.rand(2, N_CHANNELS, 9, 9)
    set_seed(0)
    a = augment_batch(x.clone())
    set_seed(0)
    b = augment_batch(x.clone())
    assert torch.equal(a, b)


def test_compute_class_weights_balanced_is_ones():
    y = torch.tensor([0, 1, 2, 3] * 5)  # 每类 5 个
    w = compute_class_weights(y, 4)
    assert w.shape == (4,)
    assert torch.allclose(w, torch.ones(4))


def test_compute_class_weights_imbalanced_inverse_freq():
    y = torch.tensor([0, 0, 0, 0, 1, 2, 3])  # 类0 占多数
    w = compute_class_weights(y, 4)
    assert w[0] < w[1]                      # 多数类权重更小
    assert torch.allclose(w[1], w[2]) and torch.allclose(w[2], w[3])


def test_write_accuracy_outputs_confusion_layout(tmp_path):
    """混淆矩阵必须 0—4 行列 + 合计，且 class 0 行列为 0（与 A 侧 N3 口径一致）。"""
    cm = np.array([
        [1, 2, 0, 0],
        [0, 3, 1, 0],
        [0, 0, 4, 0],
        [0, 0, 0, 5],
    ], dtype=np.int64)
    metrics = {
        "n_samples": int(cm.sum()), "oa": 13 / 16, "kappa": 0.81,
        "macro_f1": 0.86,
        "per_class_precision": [1.0, 0.6, 0.8, 1.0],
        "per_class_recall": [1.0, 0.75, 1.0, 1.0],
        "per_class_f1": [1.0, 0.667, 0.889, 1.0],
    }

    _write_accuracy_outputs(tmp_path, "1992", "cnn", "v1_B", metrics, cm)

    lines = (tmp_path / "confusionMatrix_1992_cnn_v1_B.csv").read_text(
        encoding="utf-8-sig").strip().splitlines()
    assert lines[0] == "true\\pred,0,1,2,3,4,total"
    assert lines[1] == "0,0,0,0,0,0,0"
    assert lines[2] == "1,0,1,2,0,0,3"
    assert lines[6] == "total,0,1,5,5,5,16"

    report = (tmp_path / "accuracyReport_1992_cnn_v1_B.csv").read_text(
        encoding="utf-8-sig").strip().splitlines()
    assert report[0].startswith("model,period,n_valid,OA,Kappa,F1_macro")
    assert report[1].startswith("cnn,1992,16,")


@pytest.mark.skipif(not (HAS_1992 and HAS_SAMPLES), reason="真实数据未交付")
def test_run_experiment_smoke(tmp_path):
    result = run_experiment(
        "1992", "baseline_random", "v1_B",
        epochs=2, patience=2, batch_size=16,
        experiment_dir=tmp_path, verbose=False,
    )
    assert 0.0 <= result["oa"] <= 1.0
    assert -1.0 <= result["kappa"] <= 1.0
    assert result["n_train"] == 336 and result["n_valid"] == 144

    out = tmp_path / "1992" / "baseline_random"
    for name in ["run_config.json", "history.csv", "metrics.json",
                 "confusion_matrix.csv", "predictions.csv",
                 "speed.json", "loss_curve.png", "confusion_matrix.png",
                 "model_best.pt"]:
        assert (out / name).exists(), f"缺少产物：{name}"


@pytest.mark.skipif(not (HAS_1992 and HAS_SAMPLES), reason="真实数据未交付")
def test_run_experiment_rejects_bad_group(tmp_path):
    with pytest.raises(ValueError):
        run_experiment("1992", "bad_group", "v1_B", epochs=1,
                       experiment_dir=tmp_path, verbose=False)


@pytest.mark.skipif(not (HAS_1992 and HAS_SAMPLES), reason="真实数据未交付")
def test_run_n4_writes_contract_outputs(tmp_path):
    """N4 交付契约：权重、精度 CSV、训练记录各落到约定位置。"""
    log_dir = tmp_path / "log"
    classify_dir = tmp_path / "classify"
    accuracy_dir = tmp_path / "accuracy"

    result = run_n4(
        "1992", "cnn", "v1_B", epochs=1, patience=1,
        log_dir=log_dir, classify_dir=classify_dir,
        accuracy_dir=accuracy_dir, verbose=False,
    )

    assert result["model"] == "cnn"
    assert (classify_dir / "model_cnn_1992_v1_B.pt").exists()
    assert (accuracy_dir / "accuracyReport_1992_cnn_v1_B.csv").exists()
    assert (accuracy_dir / "confusionMatrix_1992_cnn_v1_B.csv").exists()
    for name in ["run_config.json", "history.csv", "metrics.json",
                 "predictions.csv", "speed.json", "model_card.md"]:
        assert (log_dir / "cnn_1992" / name).exists(), f"缺少训练记录：{name}"

    # N4 口径：启用增强与类别加权，且落盘
    import json
    cfg = json.loads((log_dir / "cnn_1992" / "run_config.json").read_text(
        encoding="utf-8"))
    assert cfg["augment"] is True
    assert cfg["use_class_weight"] is True
    assert cfg["class_weights"] is not None


@pytest.mark.skipif(not (HAS_1992 and HAS_SAMPLES), reason="真实数据未交付")
def test_run_n4_vit_alias_canonical_naming(tmp_path):
    """传入 transformer 别名必须产出 vit 规范命名的交付物。"""
    log_dir = tmp_path / "log"
    classify_dir = tmp_path / "classify"
    accuracy_dir = tmp_path / "accuracy"

    result = run_n4(
        "1992", "transformer", "v1_B", epochs=1, patience=1,
        log_dir=log_dir, classify_dir=classify_dir,
        accuracy_dir=accuracy_dir, verbose=False,
    )

    assert result["model"] == "vit"
    assert (classify_dir / "model_vit_1992_v1_B.pt").exists()
    assert (accuracy_dir / "accuracyReport_1992_vit_v1_B.csv").exists()
    assert (accuracy_dir / "confusionMatrix_1992_vit_v1_B.csv").exists()
    assert (log_dir / "vit_1992" / "run_config.json").exists()


if __name__ == "__main__":
    import sys
    sys.exit(pytest.main([__file__, "-v"]))
