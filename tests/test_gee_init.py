# tests/test_gee_init.py
# ============================================================
# GEE 项目ID 加载逻辑测试
# 只测「环境变量 > config_local.json > 报错」的解析顺序，不发起任何网络请求
# ============================================================
import json
import sys
from pathlib import Path

# 允许 `python tests/test_gee_init.py` 直接运行；pytest 下由 conftest.py 负责
sys.path.insert(0, str(Path(__file__).resolve().parents[1]))

import pytest

try:  # 导入即解析 PROJECT_ID；本机未配置（无环境变量且无 config_local.json）时跳过
    from src.gee import gee_init
except RuntimeError as exc:  # pragma: no cover - 取决于本机配置
    pytest.skip(f"GEE 项目ID 未配置：{exc}", allow_module_level=True)


def test_module_imported():
    """模块级 PROJECT_ID 在导入时就已解析完成。"""
    assert isinstance(gee_init.PROJECT_ID, str)
    assert gee_init.PROJECT_ID


def test_env_var_has_highest_priority(monkeypatch, tmp_path):
    # 同时准备 config_local.json，验证环境变量优先
    (tmp_path / "config_local.json").write_text(
        json.dumps({"gee_project": "from-config"}), encoding="utf-8"
    )
    monkeypatch.setattr(gee_init, "_PROJECT_ROOT", tmp_path)
    monkeypatch.setenv("GEE_PROJECT", "from-env")

    assert gee_init._load_project_id() == "from-env"


@pytest.mark.parametrize("payload,expected", [
    ({"gee_project": "cfg-project"}, "cfg-project"),
    ({"PROJECT_ID": "legacy-id"}, "legacy-id"),
])
def test_config_file_fallback(monkeypatch, tmp_path, payload, expected):
    (tmp_path / "config_local.json").write_text(
        json.dumps(payload), encoding="utf-8"
    )
    monkeypatch.setattr(gee_init, "_PROJECT_ROOT", tmp_path)
    monkeypatch.delenv("GEE_PROJECT", raising=False)

    assert gee_init._load_project_id() == expected


@pytest.mark.parametrize("payload", [
    {},                        # 空对象
    {"gee_project": ""},       # 空字符串
    {"other_key": "x"},        # 无关键
])
def test_missing_project_id_raises(monkeypatch, tmp_path, payload):
    (tmp_path / "config_local.json").write_text(
        json.dumps(payload), encoding="utf-8"
    )
    monkeypatch.setattr(gee_init, "_PROJECT_ROOT", tmp_path)
    monkeypatch.delenv("GEE_PROJECT", raising=False)

    with pytest.raises(RuntimeError, match="GEE 项目ID"):
        gee_init._load_project_id()


def test_no_config_file_raises(monkeypatch, tmp_path):
    monkeypatch.setattr(gee_init, "_PROJECT_ROOT", tmp_path)  # 空目录，无配置
    monkeypatch.delenv("GEE_PROJECT", raising=False)

    with pytest.raises(RuntimeError):
        gee_init._load_project_id()


if __name__ == "__main__":
    raise SystemExit(pytest.main([__file__, "-v"]))
