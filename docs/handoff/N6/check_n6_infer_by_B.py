# log/review/A-N6-0/check_n6_infer_by_B.py
# ============================================================
# B 侧对 A-N6-0 RF 两期分类栅格的独立三项检查（N6 硬前置验收）：
#   1. 完整性：随包 8 文件 MD5 与字节数 vs 清单
#   2. 字段检查：CRS=EPSG:32648、网格与特征堆栈一致、单波段 uint8、nodata=0、类别码 1—4
#   3. 数值检查：有效像元数/分布 vs A 验证 JSON；特征 NoData 掩膜；边界外 0；
#      144 个官方 valid 点栅格取值 vs A v1.1 逐点预测
# 证据输出：check_n6_infer_by_B.json（同目录）
# ============================================================
from __future__ import annotations

import hashlib
import json
import re
import sys
from pathlib import Path

import numpy as np
import pandas as pd
import rasterio
from rasterio.features import geometry_mask
import geopandas as gpd

ROOT = Path(__file__).resolve().parents[3]
PKG = ROOT / "log" / "review" / "A-N6-0"
PERIODS = ["1992", "2021"]
CLASS_CODES = (1, 2, 3, 4)


def md5_of(path: Path) -> str:
    h = hashlib.md5()
    with open(path, "rb") as f:
        for chunk in iter(lambda: f.read(1 << 20), b""):
            h.update(chunk)
    return h.hexdigest().upper()


def check_manifest() -> dict:
    lines = (PKG / "清单_MD5.txt").read_text(encoding="utf-8").splitlines()
    ok, bad = 0, []
    for ln in lines:
        m = re.match(r"^([0-9A-F]{32})\s+([\d,]+)\s+(.+)$", ln)
        if not m:
            continue
        exp_md5, exp_size, rel = m.group(1), int(m.group(2).replace(",", "")), m.group(3).strip()
        p = PKG / rel
        if not p.exists():
            bad.append(f"MISSING {rel}")
            continue
        got_md5, got_size = md5_of(p), p.stat().st_size
        if got_md5 == exp_md5 and got_size == exp_size:
            ok += 1
        else:
            bad.append(f"MISMATCH {rel} md5={got_md5} size={got_size}")
    assert not bad, "清单核验失败: " + "; ".join(bad)
    assert ok == 8, f"清单登记 8 文件，实核 {ok}"
    return {"matched": ok, "mismatches": []}


def check_period(period: str, valid_json: dict, boundary: gpd.GeoDataFrame) -> dict:
    cls_path = PKG / "01_分类栅格" / f"classify_{period}_rf_v1_A.tif"
    stack_path = ROOT / "data" / "feature" / f"{period}_featureStack_v1_A.tif"
    pred_path = (ROOT / "log" / "review" / "N5_v1.1_A" / "package" / "result" / "accuracy"
                 / f"validationPredictions_{period}_rf_v1.1_A.csv")
    out: dict = {"period": period}

    def is_utm48n(crs) -> bool:
        """本机 proj.db 版本冲突使 to_epsg() 返回 None，改按 WKT 语义判定。"""
        wkt = crs.to_wkt()
        return "UTM zone 48N" in wkt and "WGS 84" in wkt and "UTM zone" in wkt

    with rasterio.open(cls_path) as ds_cls, rasterio.open(stack_path) as ds_stk:
        # ---- 字段检查 ----
        assert ds_cls.crs is not None and is_utm48n(ds_cls.crs), f"{period} CRS 非 WGS84/UTM48N(32648)"
        assert ds_stk.crs is not None and is_utm48n(ds_stk.crs), f"{period} 特征堆栈 CRS 异常"
        assert ds_cls.crs == ds_stk.crs, f"{period} 栅格与堆栈 CRS 不相等"
        assert ds_cls.count == 1, f"{period} 应为单波段，实际 {ds_cls.count}"
        assert ds_cls.dtypes[0] == "uint8", f"{period} dtype 应 uint8，实际 {ds_cls.dtypes[0]}"
        assert ds_cls.nodata == 0, f"{period} nodata 应 0，实际 {ds_cls.nodata}"
        assert (ds_cls.width, ds_cls.height) == (ds_stk.width, ds_stk.height), f"{period} 尺寸与堆栈不一致"
        assert ds_cls.transform.almost_equals(ds_stk.transform), f"{period} transform 与堆栈不一致"
        out["raster_check"] = {
            "crs_wkt_head": ds_cls.crs.to_wkt()[:60],
            "epsg_resolved": ds_cls.crs.to_epsg(),  # 本机 PROJ 环境冲突为 None，语义判定见下
            "crs_semantic_utm48n": True,
            "crs_equals_stack": True,
            "width": ds_cls.width, "height": ds_cls.height,
            "count": ds_cls.count, "dtype": ds_cls.dtypes[0], "nodata": ds_cls.nodata,
            "transform_matches_stack": True,
        }

        cls_arr = ds_cls.read(1)
        # ---- 类别码 ----
        uniq = set(int(v) for v in np.unique(cls_arr))
        assert uniq <= set((0,) + CLASS_CODES), f"{period} 出现非法类别码: {sorted(uniq)}"
        assert uniq & set(CLASS_CODES), f"{period} 无任何有效类别像元"
        out["class_codes"] = sorted(uniq)

        # ---- 数值检查：有效像元数与分布 vs A 验证 JSON ----
        exp = valid_json[period]["raster_check"]
        valid_mask = cls_arr > 0
        got_valid = int(valid_mask.sum())
        got_counts = [int((cls_arr == c).sum()) for c in (0, 1, 2, 3, 4)]
        assert got_valid == exp["valid_pixels"], f"{period} 有效像元 {got_valid} != A 报 {exp['valid_pixels']}"
        assert got_counts == exp["counts"], f"{period} 分布 {got_counts} != A 报 {exp['counts']}"
        out["valid_pixels"] = got_valid
        out["counts"] = got_counts

        # ---- 特征 NoData 掩膜：任一波段 -9999/NaN 的像元必须为 0 ----
        stk = ds_stk.read().astype("float64")
        feat_bad = ~np.isfinite(stk).all(axis=0) | (stk == -9999).any(axis=0)
        leaked = int((feat_bad & valid_mask).sum())
        assert leaked == 0, f"{period} {leaked} 个特征 NoData 像元被分类（应为 0）"
        out["feature_nodata_pixels"] = int(feat_bad.sum())
        out["feature_nodata_leak"] = leaked

        # ---- 边界外 0 值（像元中心口径，all_touched=False）----
        inside = geometry_mask(boundary.geometry.values, out_shape=cls_arr.shape,
                               transform=ds_cls.transform, invert=True, all_touched=False)
        outside_cls = int((~inside & valid_mask).sum())
        assert outside_cls == 0, f"{period} {outside_cls} 个边界外像元非 0"
        out["boundary_outside_nonzero"] = outside_cls
        out["inside_valid_pixels"] = int((inside & valid_mask).sum())

        # ---- 144 官方 valid 点逐点比对 ----
        samples = pd.read_csv(ROOT / "data" / "sample" / "samples" / period
                              / f"samples_{period}_v1_B.csv")
        valid_pts = samples[samples["split"] == "valid"]
        preds = pd.read_csv(pred_path)
        merged = valid_pts[["point_id", "pixel_row", "pixel_col"]].merge(
            preds[["point_id", "pred_code"]], on="point_id", how="inner")
        assert len(merged) == 144, f"{period} valid 点与 A 预测交集 {len(merged)} != 144"
        raster_vals = cls_arr[merged["pixel_row"].to_numpy(), merged["pixel_col"].to_numpy()]
        mism = merged.loc[raster_vals != merged["pred_code"].to_numpy(),
                          ["point_id", "pred_code"]].copy()
        mism["raster"] = raster_vals[raster_vals != merged["pred_code"].to_numpy()]
        assert len(mism) == 0, f"{period} {len(mism)} 点不一致: {mism.to_dict('records')[:5]}"
        out["point_check"] = {"n": int(len(merged)), "matches": int(len(merged)), "mismatches": 0}

    return out


def main() -> None:
    manifest = check_manifest()
    valid_json = json.loads((PKG / "02_验证" / "validation_A-N6-0_v1_A.json")
                            .read_text(encoding="utf-8"))
    boundary = gpd.read_file(ROOT / "data" / "raw" / "longquanyi_boundary_v1.shp")
    bwkt = boundary.crs.to_wkt() if boundary.crs is not None else ""
    assert "UTM zone 48N" in bwkt, "边界 CRS 应为 WGS84/UTM48N(32648)"

    result = {"manifest": manifest, "periods": {}}
    for period in PERIODS:
        result["periods"][period] = check_period(period, valid_json, boundary)
    result["conclusion"] = "三项检查全部通过"
    out = PKG / "check_n6_infer_by_B.json"
    out.write_text(json.dumps(result, ensure_ascii=False, indent=2), encoding="utf-8")
    print("PASS: 8/8 MD5；两期 CRS/网格/NoData/类别码/掩膜/144 点全部通过")
    print(f"evidence: {out}")


if __name__ == "__main__":
    try:
        main()
    except AssertionError as exc:
        print(f"FAIL: {exc}")
        sys.exit(1)
