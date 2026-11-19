"""A-S3 共享特征构建模块：四个指数、NIR 拉伸、GLCM 四项纹理与十四维堆栈。

本模块只定义 GEE 影像对象，不落盘、不导出。
参数依据 progress/A-S3_params_v1_A.md：
- NIR 拉伸 0—0.5，量化到 0—31；
- glcmTexture({size: 1, average: true})，四项映射
  NIR_contrast / NIR_ent / NIR_idm / NIR_var；
- 2021 期纹理在 30 m 网格计算后最近邻重采样到 15 m；
- 堆栈 NoData 在导出阶段统一写 -9999。

数据集标识与波段名需人工核对：USGS Landsat Collection 2 Level 2。
"""

import sys
from pathlib import Path

import ee

PROJECT_ROOT = Path(__file__).resolve().parents[2]
sys.path.insert(0, str(PROJECT_ROOT / "src" / "gee"))

from s2_brovey import build_brovey, build_pan, compute_gain  # noqa: E402
from s2_compose import build_composite  # noqa: E402

def proj30():
    """30 m 默认投影；延迟构造，避免在 ee.Initialize 前调用 API。"""
    return ee.Projection("EPSG:32648").atScale(30)


def proj15():
    """15 m 默认投影；延迟构造，避免在 ee.Initialize 前调用 API。"""
    return ee.Projection("EPSG:32648").atScale(15)

BAND_NAMES = [
    "BLUE", "GREEN", "RED", "NIR", "SWIR1", "SWIR2",
    "NDVI", "NDWI", "NDBI", "MNDWI",
    "GLCM_CON", "GLCM_ENT", "GLCM_HOM", "GLCM_VAR",
]

INDEX_DEFS = [
    ("NDVI", "NIR", "RED"),
    ("NDWI", "GREEN", "NIR"),
    ("NDBI", "SWIR1", "NIR"),
    ("MNDWI", "GREEN", "SWIR1"),
]

NIR_LOWER = 0.0
NIR_UPPER = 0.5
QUANT_LEVELS = 31
DENOM_EPS = 1e-6


def build_indices(source):
    """按约定 4.1 计算四个指数；分母过小处掩膜，避免除零。"""
    bands = []
    for name, pos, neg in INDEX_DEFS:
        a = source.select(pos)
        b = source.select(neg)
        denom = a.add(b)
        idx = a.subtract(b).divide(denom).rename(name)
        bands.append(idx.updateMask(denom.gt(DENOM_EPS)))
    return ee.Image.cat(bands)


def stretch_nir(source30):
    """SR_NIR 线性拉伸并量化为 0—31 整型。"""
    nir = source30.select("NIR")
    q = (nir.clamp(NIR_LOWER, NIR_UPPER)
         .divide(NIR_UPPER - NIR_LOWER)
         .multiply(QUANT_LEVELS)
         .round()
         .toInt())
    return q.rename("NIR")


def build_glcm(source30):
    """在 30 m 网格计算四项 GLCM，四个方向平均，输出 4 波段。"""
    q = stretch_nir(source30).setDefaultProjection(proj30())
    tex = q.glcmTexture(size=1, average=True)
    four = tex.select(
        ["NIR_contrast", "NIR_ent", "NIR_idm", "NIR_var"],
        ["GLCM_CON", "GLCM_ENT", "GLCM_HOM", "GLCM_VAR"],
    )
    # setDefaultProjection 只是元数据；reduceRegion(scale=90) 或 15 m 导出
    # 会改写计算网格。用 reproject 固定 30 m 网格，导出时再按默认最近邻重采样。
    return four.reproject(proj30())


def build_stack(period, ms30, fused15=None):
    """组装十四维堆栈；1992 用 30 m 合成，2021 用 15 m 融合与 30 m 纹理。"""
    if period == 1992:
        spectral = ms30
        texture = build_glcm(ms30)
        proj = proj30()
    elif period == 2021:
        if fused15 is None:
            raise ValueError("2021 期需要传入 15 m 融合影像")
        spectral = fused15
        # GEE 的 resample() 只接受 bilinear/bicubic；最近邻是默认行为，故不调用。
        texture = build_glcm(ms30)
        proj = proj15()
    else:
        raise ValueError(f"未知期次：{period}")

    indices = build_indices(spectral)
    stack = (spectral.addBands(indices).addBands(texture)
             .toFloat().setDefaultProjection(proj))
    common = stack.mask().reduce(ee.Reducer.min())
    return stack.updateMask(common).setDefaultProjection(proj)


def build_period_images(region):
    """构建两期基础影像：1992 30 m 合成、2021 30 m 基准与 15 m 融合。"""
    ms1992 = build_composite(1992, region)
    ms2021 = build_composite(2021, region)
    pan15 = build_pan(region)
    gain = compute_gain(region, ms2021, pan15)
    fused2021 = build_brovey(region, gain=gain)
    return ms1992, ms2021, fused2021, gain


if __name__ == "__main__":
    # 纯断言冒烟块：不需要 GEE 初始化，无输出、退出码 0 即通过。
    assert len(BAND_NAMES) == 14
    assert [item[0] for item in INDEX_DEFS] == ["NDVI", "NDWI", "NDBI", "MNDWI"]
    assert (NIR_LOWER, NIR_UPPER, QUANT_LEVELS) == (0.0, 0.5, 31)
    assert DENOM_EPS == 1e-6
    try:
        build_stack(2021, ms30=None)
    except ValueError:
        pass
    else:
        raise AssertionError("2021 期缺少融合影像时应抛出 ValueError")
