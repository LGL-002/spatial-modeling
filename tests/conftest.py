"""pytest 公共配置：把 src/gee 与 src/models 加入 sys.path，供测试导入。"""

import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "src" / "gee"))
sys.path.insert(0, str(ROOT / "src" / "models"))
