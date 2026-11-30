# tests/test_paths.py
# ============================================================
# N2 样本工程路径约定用例（对应 src/sample/paths.py）
#
# 覆盖三类：
#   - 正常场景：目录结构与文件名的拼接结果
#   - 边界条件：默认根 / 显式 override
#   - 异常输入：非法期次应抛 AssertionError
# 不依赖网络、不依赖真实数据、不写项目 data/sample/。
# ============================================================
import sys
from pathlib import Path

import pytest

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))

from src.sample.paths import (  # noqa: E402
    DEFAULT_SAMPLE_ROOT,
    candidates_dir,
    candidates_stem,
    review_path,
    sample_root,
    samples_stem,
    wc_raw_path,
)


def test_default_root():
    """默认与空 override 都返回 data/sample。"""
    assert sample_root() == DEFAULT_SAMPLE_ROOT == Path("data/sample")
    assert sample_root(None) == Path("data/sample")


def test_override_root():
    """显式 override 生效，用于演示隔离输出。"""
    assert sample_root("log/demo") == Path("log/demo")
    assert review_path(Path("log/demo"), "1992") == Path(
        "log/demo/review_1992_v1_B.csv")


@pytest.mark.parametrize("period", ["1992", "2021"])
def test_candidates_layout(period):
    """候选点中间件收进 candidates/<期次>/。"""
    root = Path("data/sample")
    assert candidates_dir(root, period) == Path(f"data/sample/candidates/{period}")
    assert candidates_stem(root, period) == Path(
        f"data/sample/candidates/{period}/candidates_{period}_v1_B")
    assert wc_raw_path(root, period) == Path(
        f"data/sample/candidates/{period}/candidates_{period}_wc_v1_B.csv")


@pytest.mark.parametrize("period", ["1992", "2021"])
def test_samples_in_period_dir_and_review_at_root(period):
    """定稿样本进 samples/<期次>/，判读台账留在样本根。"""
    root = Path("data/sample")
    assert samples_stem(root, period).parent == root / "samples" / period
    assert review_path(root, period).parent == root


@pytest.mark.parametrize("bad", ["1993", "2020", "", None])
def test_invalid_period(bad):
    """非法期次在四个路径函数上都应显式报错。"""
    root = Path("data/sample")
    for fn in (candidates_dir, candidates_stem, wc_raw_path, review_path, samples_stem):
        with pytest.raises(AssertionError):
            fn(root, bad)


if __name__ == "__main__":
    sys.exit(pytest.main([__file__, "-v"]))
