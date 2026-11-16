# tests/conftest.py
# ============================================================
# pytest 公共配置：把项目根加入 sys.path，使 `from src.xxx import ...` 可用
# ============================================================
import os
import sys
from pathlib import Path

PROJECT_ROOT = Path(__file__).resolve().parents[1]
if str(PROJECT_ROOT) not in sys.path:
    sys.path.insert(0, str(PROJECT_ROOT))

# src/gee/gee_init.py 在导入时解析项目ID；测试环境提供占位值，
# 避免依赖本机 config_local.json（该文件按约定不入库）
os.environ.setdefault("GEE_PROJECT", "test-project")
