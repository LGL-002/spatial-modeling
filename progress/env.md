# 环境基线记录（成员A）

## 2026-11-11　建立依赖声明源

| 项目 | 值 |
| --- | --- |
| 环境 | Anaconda `lqy_rs` |
| 解释器 | `D:\Anaconda\envs\lqy_rs\python.exe` |
| Python | 3.11.18 |
| GDAL / rasterio | 3.12.3 / 1.4.4 |
| pyproj / geopandas / shapely | 3.7.2 / 1.2.0 / 2.2.0 |
| numpy / pandas / scipy | 2.4.6 / 3.1.0 / 1.17.1 |
| scikit-learn / xgboost | 1.9.1 / 3.2.0 |
| earthengine-api / geemap | 1.7.50 / 0.37.2 |
| google-api-python-client / google-auth | 2.201.0 / 2.62.0 |

说明：`requirements.txt` 已建立，GDAL 系二进制栈仍走 conda-forge，纯 Python 包按清单安装。`lqy_rs` 未安装 tqdm、openpyxl、python-docx，本轮脚本不引用这三个包。

## 2026-11-11　GEE 与网络

| 项目 | 值 |
| --- | --- |
| GEE 项目 | `gee-rs-lqy`（由 `GEE_PROJECT` 或 `config_local.json` 读取） |
| 认证 | 有效，凭据在 `%USERPROFILE%\.config\earthengine\credentials` |
| 代理 | SOCKS/HTTP 端口 7897，脚本只读环境变量 |
| 连通性 | `ee.Number(1).add(1)` 返回 2 |

## 2026-11-19　测试依赖与 tests/ 目录（AGENTS v4 第七节）

| 项目 | 值 |
| --- | --- |
| pytest | 9.2.0 |
| pytest 依赖 | iniconfig 2.3.1、pluggy 1.7.0 |
| 安装命令 | `python -m pip install pytest`（代理 7897） |
| 声明文件 | 新建 `requirements.in`；`requirements.txt` 追加 pytest 三行 |
| 版本登记 | `docs/env_versions.txt` 追加 iniconfig、pluggy、pytest 三行 |
| 用例 | `tests/conftest.py`、`tests/test_s3_features.py`，共 13 项 |
| 验证 | `pytest tests -v` 13 passed；`python tests/test_s3_features.py` 13 passed；`python src/gee/s3_features.py` 退出码 0 |

说明：pytest 仅进入 A 侧测试环境，不影响运行时代码；A-S4 起新模块按第七节随代码同步生成 `test_{模块名}.py`。`.pytest_cache/` 已加入 `.gitignore`。

## 2026-11-27　N2 验收时的解释器调用方式

| 项目 | 值 |
| --- | --- |
| 现象 | 直接运行 `D:\Anaconda\envs\lqy_rs\python.exe` 时，`numpy.dot`、`numpy.linalg.det`、`numpy.cov` 触发 Windows 0xc06d007f；`numpy.einsum`、RandomForest、XGBoost 正常 |
| 原因判断 | 未激活环境时 DLL 搜索顺序可能命中 base 的 OpenBLAS，与本环境 numpy 2.4.6 不匹配；属调用方式问题，非包损坏 |
| 规避方式 | 统一用 `D:\Anaconda\Scripts\conda.exe run -n lqy_rs python <脚本>`，或先 `conda activate lqy_rs` |
| 影响 | A-S4 若使用 `np.dot`、`np.linalg` 或逻辑回归元学习器，必须走上述方式；rasterio、geopandas、pytest 直接调用不受影响 |

说明：该现象在 N2 验收的 JM 复算中实测；A-S4 起所有含线性代数的脚本统一用 `conda run` 执行，避免误判为数据或代码错误。

