# tests/test_runner.py
# 训练运行器单元测试：1-2 epoch 跑通、产物齐全、指标范围
from pathlib import Path

import pytest

from src.dl.runner import run_experiment

HAS_1992 = Path("data/feature/1992_featureStack_v1_A.tif").exists()
HAS_SAMPLES = Path("data/sample/samples/1992/samples_1992_v1_B.csv").exists()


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


if __name__ == "__main__":
    import sys
    sys.exit(pytest.main([__file__, "-v"]))
