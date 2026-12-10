# tests/test_infer.py
# ============================================================
# 滑动推理与拼接单元测试：形状、取值范围、全覆盖、非法输入
# ============================================================
import sys
from pathlib import Path

# 允许 `python tests/test_infer.py` 直接运行；pytest 下由 conftest.py 负责
sys.path.insert(0, str(Path(__file__).resolve().parents[1]))

import numpy as np
import pytest
import torch

from src.dl.constants import N_CHANNELS, N_CLASSES, PATCH_SIZE
from src.dl.data_patch import extract_patch, make_fake_feature_stack
from src.dl.infer import (
    align_to_reference,
    apply_feature_nodata_mask,
    normalize_stack,
    predict_array,
    sliding_infer,
    sliding_infer_center,
    write_prediction_raster,
)
from src.dl.models.cnn import SimpleCNN

CPU = torch.device("cpu")


@pytest.fixture(scope="module")
def model() -> SimpleCNN:
    return SimpleCNN().eval()


@pytest.fixture(autouse=True)
def force_cpu(monkeypatch):
    monkeypatch.setattr(torch.cuda, "is_available", lambda: False)


# ------------------------------------------------------------
# sliding_infer
# ------------------------------------------------------------
@pytest.mark.parametrize("height,width", [(18, 18), (20, 25), (9, 9)])
def test_sliding_infer_shape_dtype_values(model, height, width):
    stack = make_fake_feature_stack(height=height, width=width)

    pred = sliding_infer(model, stack, device=CPU)

    assert pred.shape == (height, width)
    assert pred.dtype == np.int64
    assert pred.min() >= 1 and pred.max() <= N_CLASSES


@pytest.mark.parametrize("height,width", [(20, 25), (13, 17)])
def test_sliding_infer_covers_full_image(model, height, width):
    """尺寸不被 patch 整除时，末尾块靠裁剪覆盖，不应留下 0（未分类）。"""
    stack = make_fake_feature_stack(height=height, width=width)
    pred = sliding_infer(model, stack, device=CPU)
    assert (pred > 0).all(), f"存在未覆盖像元: {(pred == 0).sum()} 个"


def test_sliding_infer_switches_model_to_eval():
    model = SimpleCNN().train()
    sliding_infer(model, make_fake_feature_stack(height=9, width=9), device=CPU)
    assert model.training is False


@pytest.mark.parametrize("bad_stack", [
    np.zeros((9, 9), dtype="float32"),
    np.zeros((2, N_CHANNELS, 9, 9), dtype="float32"),
])
def test_sliding_infer_rejects_non_3d_stack(model, bad_stack):
    with pytest.raises(ValueError, match="3D"):
        sliding_infer(model, bad_stack, device=CPU)


# ------------------------------------------------------------
# sliding_infer_center
# ------------------------------------------------------------
@pytest.mark.parametrize("stride", [4, 8])
def test_center_mode_full_coverage(model, stride):
    stack = make_fake_feature_stack(height=20, width=20)

    pred = sliding_infer_center(model, stack, stride=stride, device=CPU)

    assert pred.shape == (20, 20)
    assert pred.min() >= 1 and pred.max() <= N_CLASSES
    assert (pred > 0).all(), "未覆盖像元应被邻近填充"


def test_center_mode_no_overlap_equals_patch_stride(model):
    stack = make_fake_feature_stack(height=18, width=18)
    pred = sliding_infer_center(model, stack, stride=PATCH_SIZE, device=CPU)
    assert pred.shape == (18, 18)
    assert (pred > 0).all()


def test_center_mode_rejects_too_small_image(model):
    """图 ≤ half（4）时中心点网格为空，必须显式报错而不是静默返回全 0。"""
    stack = make_fake_feature_stack(height=4, width=4)
    with pytest.raises(ValueError, match="smaller than patch"):
        sliding_infer_center(model, stack, device=CPU)


def test_center_mode_rejects_non_3d_stack(model):
    with pytest.raises(ValueError, match="3D"):
        sliding_infer_center(model, np.zeros((9, 9), dtype="float32"), device=CPU)


# ------------------------------------------------------------
# align_to_reference（骨架占位）
# ------------------------------------------------------------
def test_align_to_reference_keeps_shape():
    pred = np.ones((6, 6), dtype="int64")
    stack = np.zeros((N_CHANNELS, 6, 6), dtype="float32")

    out = align_to_reference(pred, stack)

    assert out.shape == pred.shape
    np.testing.assert_array_equal(out, pred)


# ------------------------------------------------------------
# N4 整图推理
# ------------------------------------------------------------
@pytest.mark.parametrize("height,width", [(13, 17), (9, 9)])
def test_predict_array_shape_and_center_match(model, height, width):
    stack = make_fake_feature_stack(height=height, width=width)
    pred = predict_array(model, stack, batch_size=64, device=CPU)

    assert pred.shape == (height, width)
    assert pred.dtype == np.int64
    assert pred.min() >= 1 and pred.max() <= N_CLASSES

    cy, cx = height // 2, width // 2
    patch = extract_patch(stack, cy, cx)
    with torch.no_grad():
        expected = int(model(torch.from_numpy(patch[None])).argmax(1).item()) + 1
    assert pred[cy, cx] == expected


def test_normalize_stack_fills_invalid_values():
    stack = np.zeros((N_CHANNELS, 5, 5), dtype="float32")
    stack[:, 0, 0] = -9999.0
    stack[:, 1, 1] = np.nan
    stats = {"vmin": [0.0] * N_CHANNELS, "vmax": [1.0] * N_CHANNELS}

    out = normalize_stack(stack, stats)

    assert np.isfinite(out).all()
    assert out.min() >= 0.0 and out.max() <= 1.0
    assert float(out[:, 0, 0].sum()) == pytest.approx(0.0)


def test_write_prediction_raster_roundtrip(tmp_path):
    rasterio = pytest.importorskip("rasterio")
    from rasterio.transform import from_origin

    ref = tmp_path / "ref.tif"
    # 不显式写 crs：本机 PROJ 数据库与 rasterio 存在版本冲突，
    # 新建 EPSG 码会触发 proj.db 查找；CRS 复制逻辑由真实推理跑覆盖。
    profile = {
        "driver": "GTiff", "height": 6, "width": 7, "count": N_CHANNELS,
        "dtype": "float32", "transform": from_origin(0, 1000, 10, 10),
        "nodata": -9999.0,
    }
    with rasterio.open(ref, "w", **profile) as dst:
        dst.write(np.zeros((N_CHANNELS, 6, 7), dtype="float32"))

    pred = (np.arange(42).reshape(6, 7) % N_CLASSES + 1).astype("int64")
    out = write_prediction_raster(pred, ref, tmp_path / "pred.tif")

    with rasterio.open(out) as src:
        assert src.count == 1
        assert src.dtypes[0] == "uint8"
        assert src.nodata == 0
        np.testing.assert_array_equal(src.read(1), pred.astype("uint8"))


# ---------- apply_feature_nodata_mask ----------
def test_apply_feature_nodata_mask_masks_nodata_and_nan():
    stack = np.ones((3, 2, 2), dtype="float32")
    stack[0, 0, 0] = -9999.0       # 任一波段 <= -9000 → 无效
    stack[1, 0, 1] = np.nan        # 非有限 → 无效
    pred = np.array([[1, 2], [3, 4]], dtype="int64")
    out = apply_feature_nodata_mask(pred, stack)
    assert out[0, 0] == 0 and out[0, 1] == 0
    assert out[1, 0] == 3 and out[1, 1] == 4  # 有效像元不变
    assert out.dtype == pred.dtype


def test_apply_feature_nodata_mask_all_valid_unchanged():
    stack = np.full((2, 3, 3), 0.5, dtype="float32")
    pred = np.ones((3, 3), dtype="int64")
    out = apply_feature_nodata_mask(pred, stack)
    np.testing.assert_array_equal(out, pred)
    # 原 pred 不被修改
    assert (pred == 1).all()


def test_apply_feature_nodata_mask_custom_threshold():
    stack = np.full((1, 1, 2), -5000.0, dtype="float32")
    pred = np.array([[7, 8]], dtype="int64")
    # 默认阈值 -9000：-5000 有效
    out = apply_feature_nodata_mask(pred, stack)
    assert out[0, 0] == 7 and out[0, 1] == 8
    # 自定义阈值 -4000：-5000 无效
    out2 = apply_feature_nodata_mask(pred, stack, nodata_value=-4000.0)
    assert out2[0, 0] == 0 and out2[0, 1] == 0


def test_apply_feature_nodata_mask_shape_mismatch_raises():
    stack = np.ones((3, 2, 2), dtype="float32")
    pred = np.ones((3, 3), dtype="int64")
    with pytest.raises(ValueError, match="不一致"):
        apply_feature_nodata_mask(pred, stack)


def test_apply_feature_nodata_mask_non_3d_stack_raises():
    stack = np.ones((2, 2), dtype="float32")
    pred = np.ones((2, 2), dtype="int64")
    with pytest.raises(ValueError, match="3 维"):
        apply_feature_nodata_mask(pred, stack)


if __name__ == "__main__":
    raise SystemExit(pytest.main([__file__, "-v"]))
