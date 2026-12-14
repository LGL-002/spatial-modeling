# tests/test_make_maps.py
# N6 专题图用例：色带规范、出图存在、输入校验（Agg，无显示依赖）。
import sys
import tempfile
from pathlib import Path

import numpy as np
import pytest

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))

from src.analysis.make_maps import (  # noqa: E402
    CLASS_CN,
    class_cmap,
    plot_change_map,
    plot_class_map,
    plot_expansion_map,
)


def test_class_cmap_boundaries():
    cmap, norm = class_cmap()
    assert cmap.N == 5, "1 个 NoData + 4 类"
    assert norm(0) == 0.0 and norm(4) == 4.0
    assert norm(-1) == -1, "越界映射到外侧"


def test_class_map_written(tmp_path):
    cls = np.zeros((8, 8), dtype=np.uint8)
    cls[2:6, 2:6] = 1
    cls[0, :] = 3
    out = tmp_path / "m.png"
    p = plot_class_map(cls, "smoke", out)
    assert p.exists() and p.stat().st_size > 1000
    assert set(CLASS_CN) == {1, 2, 3, 4}


def test_class_map_2d_required(tmp_path):
    with pytest.raises(AssertionError, match="二维"):
        plot_class_map(np.zeros((4, 4, 3)), "t", tmp_path / "x.png")


def test_change_map_codes(tmp_path):
    ch = np.zeros((6, 6), dtype=np.uint8)
    ch[1:3, 1:3] = 1
    ch[5, 5] = 255
    p = plot_change_map(ch, tmp_path / "c.png")
    assert p.exists() and p.stat().st_size > 1000
    with pytest.raises(AssertionError, match="0/1/255"):
        plot_change_map(np.full((6, 6), 2, dtype=np.uint8), tmp_path / "bad.png")


def test_smoke_main():
    """__main__ 冒烟（合成数据出图）——模块能跑。"""
    from src.analysis.make_maps import main

    main()


def test_expansion_map_written(tmp_path):
    grid = np.zeros((4, 4), dtype=np.int16)
    grid[:2, :] = 1
    grid[2:, :2] = 2
    grid[2:, 2:] = 3
    values = np.array([0.01, -0.002, 0.005])
    p = plot_expansion_map(grid, values, ["甲", "乙", "丙"], tmp_path / "e.png")
    assert p.exists() and p.stat().st_size > 1000


def test_expansion_map_length_mismatch(tmp_path):
    grid = np.ones((4, 4), dtype=np.int16)  # 仅 1 个街道
    with pytest.raises(AssertionError, match="等长"):
        # 值 2 个、名字 1 个
        plot_expansion_map(grid, np.array([0.01, 0.02]), ["甲"], tmp_path / "e.png")
    with pytest.raises(AssertionError, match="序号"):
        # 等长但街道名数(2) != 网格序号数(1)
        plot_expansion_map(grid, np.array([0.01, 0.02]), ["甲", "乙"], tmp_path / "e.png")


def test_class_colors_cover_all_codes():
    from src.analysis.make_maps import CLASS_COLORS

    assert set(CLASS_COLORS) == {1, 2, 3, 4}
    assert len(set(CLASS_COLORS.values())) == 4, "四类颜色必须互异"
