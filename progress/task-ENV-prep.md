# 任务清单 · ENV-prep 环境准备

> 指导文件：`progress/guidance/ENV-prep-guidance.md`
> 生成日期：2026-11-02
> 状态：✅ 已完成（步骤 8、9 待用户手动补齐）

---

## 资料清单复核

| # | 资料名称 | 状态 | 备注 |
|---|---|---|---|
| 1 | 研究区边界文件（龙泉驿区） | ⏳ 待补齐 | 用户说明自行解决成员A交付，步骤8补齐 |
| 2 | GEE 账号 + OAuth 凭据 | ✅ 已完成 | OAuth 认证成功，凭据存 `~/.config/earthengine/credentials`（已在 .gitignore 中） |
| 3 | `requirements.txt` | ✅ 已创建 | 完整锁文件，由 `uv pip compile requirements.in` 生成 |
| 4 | `scripts/verify_env.py` | ✅ 已创建 | 含 sys.path 修复，GEE 连通测试正确 |
| 5 | `src/gee/gee_init.py` | ✅ 已创建 | PROJECT_ID = "spatial-modeling-513506"，含测试块 |
| 6 | 《AI 辅助编程台账》模板 | ✅ 已创建 | `progress/ai_coding_log.md` |
| 额外 | `.gitignore` | ✅ 已更新 | 追加凭据、缓存、GEE 本地缓存忽略规则 |

---

## 步骤清单

| 编号 | 内容 | 类型 | 参考章节 | 验收标准 | 状态 |
|---|---|---|---|---|---|
| 1 | 检查系统级工具：Miniforge/Mamba、uv、Git | 我实操 | 指导 §4 步骤1、AGENTS.md | `conda --version`、`uv --version`、`git --version` 均可执行 | [x] ✅ |
| 2 | 用 Miniforge 新建环境 `spatial-modeling`，`python=3.10` | 我实操 | 指导 §4 步骤2、文档三 §1.1 | Python 3.10.22 (conda-forge, MSC v.1944 64bit) | [x] ✅ |
| 3 | 编写 `requirements.in` + compile → `requirements.txt` | AI代做 | 指导 §4 步骤3 + §4.1(a) | 顶层依赖声明 → 完整锁文件，12 核心包 + 传递依赖可 import | [x] ✅ |
| 3.1 | 补充 `.gitignore` 忽略项 | AI代做 | 指导 §6 约束4 | `*.token`、`.config/`、`credentials`、`src/gee/_local.py` 等 | [x] ✅ |
| 4 | uv compile → sync 锁依赖安装 | 我实操 | 指导 §4 步骤4、AGENTS.md | 所有包 import 成功，无缺失传递依赖 | [x] ✅ |
| 5 | 创建 `src/gee/gee_init.py` + 填入 PROJECT_ID | AI代做 + 用户实操 | 指导 §4 步骤5 + §4.1(b) | `PROJECT_ID = "spatial-modeling-513506"`，gee_init.py 自测试通过（2212500 影像） | [x] ✅ |
| 6 | 创建 `scripts/verify_env.py` | AI代做 | 指导 §4 步骤6 + §4.1(c) | 4 项全部 ✅，退出码 0，结果写入 progress/env.md | [x] ✅ |
| 7 | GEE OAuth 认证 | 我实操 | 指导 §4 步骤7 | `ee.Authenticate()` + `ee.Initialize()` 均成功 | [x] ✅ |
| 8 | M0 书面确认（坐标系/分辨率/类别） | 我实操 | 指导 §4 步骤8 | 待成员A 交付边界文件后补齐 | [ ] ⏳ |
| 9 | 《AI 辅助编程台账》首条 | 我实操 | 指导 §4 步骤9 + §4.1(d) | `progress/ai_coding_log.md` 已创建，首条已填 | [x] ✅ |

---

## 遗留问题

| 问题 | 处理 |
|---|---|
| 研究区边界文件缺失 | 用户说明自行解决，步骤8补齐 |
| Python 3.10 将在 2026-10-31 后停止更新（conda notice） | 后续可升级到 3.11，当前 3.10.22 完全可用 |
| Google 提示 Python 3.10 非受支持版本 | 非阻塞 warning，后续可升级 |

---

## 踩坑记录（本次执行中遇到的问题）

| 问题 | 根因 | 解决 |
|---|---|---|
| `uv pip sync requirements.txt` 后包显示"未安装" | uv 要求完整锁定文件，直接给顶层依赖会裁掉传递依赖 | 改走 `requirements.in` → `uv pip compile` 生成完整锁文件 |
| `scripts/verify_env.py` 中 `from src.gee.gee_init import` 报 ModuleNotFoundError | 运行脚本时 `sys.path[0]` 是 scripts/ 目录，项目根不在 path 里 | 在 verify_env.py 开头加 `sys.path.insert(0, str(_PROJECT_ROOT))` |
| Landsat-8 影像 ID 当成单个 Image | `LANDSAT/LC08/C02/T1_TOA` 是 ImageCollection | 用 `.first()` 取首景影像 |
| conda activate 在 PowerShell 不生效 | PowerShell 需 `conda init powershell` hook | 用完整路径 `E:\MiniForge\envs\spatial-modeling\python.exe` 调用 |
