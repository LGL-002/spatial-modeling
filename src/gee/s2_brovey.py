"""A-S2 第四步：2021 期 Brovey 全色融合至 15 m。

公式（约定 3.5 节）：PAN_syn = 六波段等权均值（各 1/6）；out_i = B_i × PAN / PAN_syn。
全色源取 LC08/C02/T1 同景 B8（15 m），与多光谱同样按 DN×2.75e-5−0.2 转反射率。
直接运行本文件时执行自检，日志写入 log/A-S2_pan15_v1_A.txt。
数据集标识、波段名与定标系数需人工核对：USGS Landsat Collection 2。
"""

import os
import sys
from pathlib import Path

_PROJ_DIR = Path(sys.prefix) / "Library" / "share" / "proj"
if _PROJ_DIR.exists():
    os.environ["PROJ_DATA"] = str(_PROJ_DIR)
    os.environ["PROJ_LIB"] = str(_PROJ_DIR)

import ee

PROJECT_ROOT = Path(__file__).resolve().parents[2]
sys.path.insert(0, str(PROJECT_ROOT / "src" / "gee"))
from gee_init import get_project_id  # noqa: E402
from s2_compose import (SEMANTIC, SR_OFFSET, SR_SCALE, SCENES,  # noqa: E402
                        build_composite, load_region, mask_clouds)

LOG_FILE = PROJECT_ROOT / "log" / "A-S2_pan15_v1_A.txt"
PAN_ASSET = "LANDSAT/LC08/C02/T1"   # 需人工核对：C2 L1，含 15 m 全色 B8
TARGET_SCALE = 15
SYN_FLOOR = 0.02                    # PAN_syn 下限（反射率 2%），避免暗像元除零放大
STAT_SCALE = 30

lines = []


def log(text=""):
    print(text)
    lines.append(text)


def build_pan(region):
    """两景全色中值合成，转反射率并裁切，显式保持 15 m 投影。

    反射率物理范围限定在 [0, 1]：DN 极小的像元定标后为负值，若直接进入
    Brovey 比值会在分母很小的位置放大成非物理极值。
    """
    cfg = SCENES[2021]
    proj15 = ee.Projection("EPSG:32648").atScale(TARGET_SCALE)
    pan = (ee.ImageCollection(PAN_ASSET)
           .filter(ee.Filter.inList("system:index", cfg["ids"]))
           .map(mask_clouds)
           .select(["B8"], ["PAN"])
           .map(lambda img: img.multiply(SR_SCALE).add(SR_OFFSET))
           .median()
           .setDefaultProjection(proj15)
           .clip(region))
    pan = pan.where(pan.lt(0), 0).where(pan.gt(1), 1)
    return pan


def compute_gain(region, ms30, pan15):
    """PAN 与 PAN_syn 的均值比。

    全色波段响应集中在可见光，亮度低于六波段均值，直接相除会使融合结果整体
    压暗并放大负值。此处按全区均值给 PAN 一个常数增益，保持 Brovey 的空间
    增强结构不变，同时把量级对齐到多光谱。
    """
    syn_mean = (ms30.reduce(ee.Reducer.mean())
                .reduceRegion(ee.Reducer.mean(), region, STAT_SCALE,
                              maxPixels=1e9, tileScale=4).getInfo()["mean"])
    pan_mean = pan15.reduceRegion(ee.Reducer.mean(), region, STAT_SCALE,
                                  maxPixels=1e9, tileScale=4).getInfo()["PAN"]
    return syn_mean / pan_mean


def build_brovey(region, gain=None):
    """返回 15 m 六波段融合影像，波段名与多光谱保持一致。"""
    ms30 = build_composite(2021, region)
    pan15 = build_pan(region)
    pan_syn30 = (ms30.reduce(ee.Reducer.mean()).rename("PAN_SYN")
                 .setDefaultProjection(ee.Projection("EPSG:32648").atScale(30)))

    if gain is None:
        gain = compute_gain(region, ms30, pan15)

    # 计算网格由导出参数决定（15 m），此处只指定重采样方式
    # where 的语义是条件为真处取 value，故用小于是为真来截断下限
    syn15 = pan_syn30.resample("bilinear")
    syn15 = syn15.where(syn15.lt(SYN_FLOOR), SYN_FLOOR)
    fused = (ms30.resample("bilinear")
             .multiply(pan15.multiply(gain))
             .divide(syn15))
    fused = fused.setDefaultProjection(
        ee.Projection("EPSG:32648").atScale(TARGET_SCALE)).clip(region)

    # 2026-11-18 裁决：融合值统一截断到反射率物理范围 [0, 1]，登记 ReadMe
    return fused.where(fused.lt(0), 0).where(fused.gt(1), 1)


def fidelity_check(ms30, fused, region):
    """融合前后 NDVI、NDBI 的相关性与均值偏差，全区分评估。

    约定 3.5 的验收口径按指数理解（2026-11-18 裁决），正式验收在 S2-8
    以 500 个稳定像元抽样复核。
    """
    for name, pair in (("NDVI", ["NIR", "RED"]), ("NDBI", ["SWIR1", "NIR"])):
        before = ms30.normalizedDifference(pair)
        after = fused.normalizedDifference(pair)
        corr = (before.rename("before").addBands(after.rename("after"))
                .reduceRegion(ee.Reducer.pearsonsCorrelation(), region, STAT_SCALE,
                              maxPixels=1e9, tileScale=4).getInfo())
        b = list(before.reduceRegion(ee.Reducer.mean(), region, STAT_SCALE,
                                     maxPixels=1e9, tileScale=4).getInfo().values())[0]
        a = list(after.reduceRegion(ee.Reducer.mean(), region, STAT_SCALE,
                                    maxPixels=1e9, tileScale=4).getInfo().values())[0]
        log(f"{name}: r={corr['correlation']:.4f}  融合前均值={b:.4f}  "
            f"融合后均值={a:.4f}  偏差={(a - b) / abs(b) * 100:.2f}%")


def main():
    ee.Initialize(project=get_project_id())
    log(f"GEE 项目：{get_project_id()}")
    region = load_region()

    ms30 = build_composite(2021, region)
    pan15 = build_pan(region)
    gain = compute_gain(region, ms30, pan15)
    fused = build_brovey(region, gain=gain)

    log("方法：Brovey，PAN_syn 为六波段等权均值（各 1/6）")
    log(f"全色源：{PAN_ASSET}，景 {', '.join(SCENES[2021]['ids'])}，B8 中值合成")
    log(f"定标：DN × {SR_SCALE} + ({SR_OFFSET})，全色与多光谱一致")
    log(f"PAN 增益：{gain:.4f}（PAN_syn 全区均值 ÷ PAN 全区均值）")
    log(f"分母下限：max(PAN_syn, {SYN_FLOOR})")
    log("")

    log(f"融合影像波段：{fused.bandNames().getInfo()}")
    log(f"名义分辨率：{fused.projection().nominalScale().getInfo()} m")
    log(f"全色名义分辨率：{pan15.projection().nominalScale().getInfo()} m")
    log("")

    before = ms30.reduceRegion(
        reducer=ee.Reducer.mean().combine(ee.Reducer.minMax(), sharedInputs=True),
        geometry=region, scale=STAT_SCALE, maxPixels=1e9, tileScale=4).getInfo()
    after = fused.reduceRegion(
        reducer=ee.Reducer.mean().combine(ee.Reducer.minMax(), sharedInputs=True),
        geometry=region, scale=STAT_SCALE, maxPixels=1e9, tileScale=4).getInfo()

    log(f"{'波段':<8}{'融合前均值':>12}{'融合后均值':>12}{'均值偏差%':>12}"
        f"{'融合后最小':>12}{'融合后最大':>12}")
    log("-" * 70)
    for band in SEMANTIC:
        b_mean = before[f"{band}_mean"]
        a_mean = after[f"{band}_mean"]
        bias = (a_mean - b_mean) / b_mean * 100
        log(f"{band:<8}{b_mean:>12.4f}{a_mean:>12.4f}{bias:>12.2f}"
            f"{after[f'{band}_min']:>12.4f}{after[f'{band}_max']:>12.4f}")

    covered = fused.select("BLUE").mask().reduceRegion(
        reducer=ee.Reducer.mean(), geometry=region, scale=STAT_SCALE,
        maxPixels=1e9, tileScale=4).getInfo()
    ratio = list(covered.values())[0] if covered else 0.0
    log("")
    log(f"区界内有效像元比例：{ratio * 100:.2f}%")
    log("")

    log("保真预检（全区分评估，正式验收见 S2-8）：")
    fidelity_check(ms30, fused, region)
    log("")
    log("说明：融合值已截断到 [0, 1]，依据 2026-11-18 裁决，写入 ReadMe。")
    log("说明：融合影像未落盘，导出在 S2-5 执行。")


if __name__ == "__main__":
    LOG_FILE.parent.mkdir(parents=True, exist_ok=True)
    code = 0
    try:
        main()
    except Exception as exc:
        log(f"[错误] {type(exc).__name__}: {exc}")
        code = 1
    finally:
        LOG_FILE.write_text("\n".join(lines) + "\n", encoding="utf-8")
        print(f"日志已写入 {LOG_FILE}")
    sys.exit(code)
