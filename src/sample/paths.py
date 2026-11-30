# src/sample/paths.py
# ============================================================
# N2 样本工程 · 统一路径约定（成员B 唐磊）
#
# 目的：
#   1. 候选点中间件（shp 族 / zip / WorldCover 原始表）统一收进
#      <样本根>/candidates/<期次>/，避免与定稿样本、判读台账平铺混放；
#   2. 所有 N2 脚本通过 --out-dir 指定样本根，演示时指向副本目录，
#      正式成品（samples_* / review_*）零改动。
#
# 目录结构：
#   <sample_root>/
#     samples/{period}/
#       samples_{period}_v1_B.{shp,shx,dbf,prj,cpg,csv}  定稿样本（A 已验收）
#     review_{period}_v1_B.csv                           判读工作表（人工台账）
#     candidates/
#       {period}/
#         candidates_{period}_v1_B.{shp,shx,dbf,prj,cpg,csv}
#         candidates_{period}_v1_B.zip
#         candidates_{period}_wc_v1_B.csv                WorldCover 原始返回
# ============================================================
from pathlib import Path

DEFAULT_SAMPLE_ROOT = Path("data/sample")


def sample_root(override: str | Path | None = None) -> Path:
    """返回样本根目录；override 为空时用正式目录 data/sample。"""
    return Path(override) if override else DEFAULT_SAMPLE_ROOT


def candidates_dir(root: Path, period: str) -> Path:
    """候选点中间件目录：<root>/candidates/<period>/。"""
    assert period in ("1992", "2021"), "period 只能取 1992/2021"
    return Path(root) / "candidates" / period


def candidates_stem(root: Path, period: str) -> Path:
    """候选点 shp/csv 的无扩展名路径（GeoPandas 写出用）。"""
    return candidates_dir(root, period) / f"candidates_{period}_v1_B"


def wc_raw_path(root: Path, period: str) -> Path:
    """WorldCover 预标签原始返回表路径。"""
    return candidates_dir(root, period) / f"candidates_{period}_wc_v1_B.csv"


def review_path(root: Path, period: str) -> Path:
    """判读工作表路径（留在样本根，属人工台账）。"""
    assert period in ("1992", "2021"), "period 只能取 1992/2021"
    return Path(root) / f"review_{period}_v1_B.csv"


def samples_stem(root: Path, period: str) -> Path:
    """定稿样本 shp/csv 的无扩展名路径（<root>/samples/<period>/）。"""
    assert period in ("1992", "2021"), "period 只能取 1992/2021"
    return Path(root) / "samples" / period / f"samples_{period}_v1_B"


if __name__ == "__main__":
    # 冒烟：路径拼接符合约定，不触碰磁盘
    root = DEFAULT_SAMPLE_ROOT
    assert review_path(root, "1992") == Path("data/sample/review_1992_v1_B.csv")
    assert samples_stem(root, "2021") == Path(
        "data/sample/samples/2021/samples_2021_v1_B")
    assert candidates_stem(root, "1992") == Path(
        "data/sample/candidates/1992/candidates_1992_v1_B")
    assert wc_raw_path(root, "2021") == Path(
        "data/sample/candidates/2021/candidates_2021_wc_v1_B.csv")
    # override 生效
    assert review_path("log/demo", "1992") == Path("log/demo/review_1992_v1_B.csv")
    # 非法期次
    for bad in ("1993", "2020", ""):
        for fn in (candidates_dir, review_path, samples_stem, wc_raw_path):
            try:
                fn(root, bad)
            except AssertionError:
                pass
            else:
                raise AssertionError(f"{fn.__name__} 未拒绝非法期次 {bad!r}")
