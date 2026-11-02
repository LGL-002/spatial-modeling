# ENV-prep-guidance.md · 环境/工具准备技术文档

> 文档类型：**技术文档（Technical Doc）** — 对应协同场景「技术文档」(scene #59)
> 面向对象：**Trae（成员B 执行者）**
> 角色边界：本文件由 Work Buddy（方向指导者）生成，只给规范与骨架，**不替代 Trae 执行**；系统级安装、GEE 认证等需成员B 手动完成。
> 关联约定：文档三《双成员执行指南》§1.1 环境准备清单、步骤 A-S1；文档一《任务内容提取》本地开发环境；AGENTS.md 环境管理规则；WORK_BUDDY.md 项目固定约定。

---

## 1. 任务目标

为成员B 建立**可复现的「GEE 为主 + 本地 Python/GDAL 为辅」混合开发环境**，作为后续 B-S1、B-S3 等任务的开工前提。本任务对应文档三的 **M0 环境与约定 / 步骤 A-S1 环境与基线约定**。

交付物：
- `requirements.txt`（项目 Python 依赖**唯一来源**）
- `scripts/verify_env.py`（环境校验脚本）
- `src/gee/gee_init.py`（GEE 项目ID 统一入口）
- 首份 `progress/env.md`（环境核验记录）
- 《AI 辅助编程台账》首条记录

---

## 2. 前置依赖

| 项 | 状态 | 处理 |
|---|---|---|
| Git 仓库已初始化 | ✅ 已存在 `.git` | 直接复用 |
| 研究区边界文件（龙泉驿区，用于 EPSG:32648 复核与裁剪） | ⚠️ 待成员A 在 M0 提供 | **缺失时暂停等待**（见 §3 资料清单第1项） |
| GEE 账号与 OAuth 凭据 | ⚠️ 成员B 手动申请/认证 | 缺失则先走本地备选路线（文档一 §5.5、文档三 A-S1） |
| 项目根目录 `.gitignore` | ✅ 已存在 | 需补充忽略项（见 §6） |

> 说明：本任务即 M0 环境约定本身，主要硬前置是「研究区边界文件」与「GEE 连通性」。其余依赖由本任务创建。

---

## 3. 资料清单（关键节 — Trae 判断能否开工的唯一依据）

| # | 资料名称 | 期望路径 / 格式 | 由谁提供 | 缺失时处理 |
|---|---|---|---|---|
| 1 | 研究区边界文件（龙泉驿区） | `data/边界/龙泉驿区.{shp\|gpkg\|geojson}`，含坐标系信息 | 成员A（M0） | **暂停等待** — 用途：§4 步骤8 投影复核、§4 步骤裁剪依据；提供前不得假定坐标系 |
| 2 | GEE 账号 + OAuth 凭据 | 成员B 本地 `~/.config/earthengine/` 或个人浏览器授权；**不入库** | 成员B 手动 | **可降级执行** — 先走本地备选路线（USGS 下载 + GDAL），中间产物格式保持一致 |
| 3 | `requirements.txt` | 项目根目录 | **本任务创建**（骨架见 §4 步骤3） | 可降级：先建最小集（numpy/pandas/scikit-learn/xgboost/rasterio），其余后续补 |
| 4 | `scripts/verify_env.py` | `scripts/verify_env.py` | **本任务创建**（骨架见 §4 步骤6） | 可降级：手动核对替代 |
| 5 | `src/gee/gee_init.py` | `src/gee/gee_init.py` | **本任务创建**（骨架见 §4 步骤5） | 可降级：脚本内临时常量，待 ID 确定后迁移 |
| 6 | 《AI 辅助编程台账》模板 | `progress/ai_coding_log.md` | **本任务给出字段规范**（§4 步骤9） | 可降级：先用纯文本 |

> **核对项标注**：GEE 数据集标识、波段名、边界文件原生坐标系，凡涉及均标注「**需人工核对**」，不当作确定事实写入代码。

---

## 4. 步骤拆解

| 步骤 | 内容 | 类型 | 验收标准 | 参考章节 |
|---|---|---|---|---|
| 1 | 安装系统级工具：Miniforge/Mamba、uv、Git（若本机缺失） | 我实操 | `conda --version`、`uv --version`、`git --version` 均可执行 | AGENTS.md 环境管理规则 |
| 2 | 用 Miniforge 新建环境 `spatial-modeling`，`python=3.10` | 我实操 | 激活后 `python --version` ≥ 3.10 | 文档三 §1.1（Python 3.10 及以上） |
| 3 | 编写 `requirements.txt`（唯一依赖来源），按 §3 资料3 骨架 | AI代做（给完整清单+注释） | 文件存在，`uv pip compile` 可解析无报错 | 文档三 §1.1、文档一本地开发环境、AGENTS.md |
| 4 | 用 uv 锁依赖并安装：`uv pip compile requirements.in -o requirements.txt` → `uv pip sync requirements.txt` | 我实操 | 各核心包 `import` 无异常；生成 `requirements.txt` 锁文件 | AGENTS.md 依赖管理 |
| 5 | 创建 `src/gee/gee_init.py`（统一 GEE 项目ID 入口） | AI代做（给骨架） | 模块含 `PROJECT_ID` 常量与 `init_ee()`；脚本从本模块导入，无硬编码其他ID | AGENTS.md GEE项目ID规则 |
| 6 | 创建 `scripts/verify_env.py`（版本/GEE连通/栅格可读校验） | AI代做（给骨架） | `python scripts/verify_env.py` 退出码0；输出写入 `progress/env.md` | AGENTS.md 环境变更规则 |
| 7 | GEE 账号认证：`earthengine authenticate` + `init` | 我实操（手动，凭据不入库） | `ee.Image` 可调用；或明确「GEE 不可达」并切本地备选路线 | 文档三 A-S1、文档一 §5.5 |
| 8 | 与成员A 书面确认 M0：坐标系 EPSG:32648、分辨率(1992=30m/2021=15m)、类别编码(1城镇/2植被/3耕地/4水域)、命名规范、Git 目录 | 我实操 | `progress/` 留确认记录；边界文件原生坐标系复核结论落档 | 文档四 对接约定、WORK_BUDDY 固定约定 |
| 9 | 建立《AI 辅助编程台账》首条（字段见下） | 我实操 | `progress/ai_coding_log.md` 含首条：日期/工具/提示要点/生成内容/人工复核与修改点 | 文档三「允许工具」 |

### 4.1 骨架文件规范（Trae 直接落地）

#### (a) `requirements.txt`（最小可运行骨架，注释标明分组）
```text
# === 数值与数据 ===
numpy>=1.24
pandas>=2.0
scipy>=1.10

# === 机器学习（B 独立：RF+XGBoost+SVM 的基学习器）===
scikit-learn>=1.3
xgboost>=2.0

# === 栅格/矢量 IO（GDAL 优先 conda-forge，失败再 pip wheel）===
rasterio>=1.3
# GDAL>=3.6        # 建议 conda-forge 安装，避免二进制不匹配
geopandas>=0.14
shapely>=2.0
pyproj>=3.5

# === GEE 交互 ===
earthengine-api>=0.1.330
geemap>=0.14

# === 可视化 / 工具 ===
matplotlib>=3.7
seaborn>=0.12
joblib>=1.3
tqdm>=4.65
pyyaml>=6.0
python-dotenv>=1.0
jupyter>=1.0        # 交互式打样本/制图
```
> 约束：GDAL/rasterio 在 Windows 上若 `uv pip sync` 失败，**允许**先 `conda install -c conda-forge gdal rasterio`，再 sync 其余纯 Python 依赖；最终仍以 `requirements.txt` 为唯一声明来源。

#### (b) `src/gee/gee_init.py`（骨架）
```python
# src/gee/gee_init.py
# GEE 项目ID 唯一入口：所有 GEE 脚本必须从本模块导入，禁止硬编码其他项目ID。
PROJECT_ID = "your-gee-project-id-here"   # 【需人工核对】填入你的 GEE 项目ID

def init_ee(project_id: str = PROJECT_ID):
    """初始化 Earth Engine。返回 ee 模块。"""
    import ee
    try:
        ee.Initialize(project=project_id)
    except Exception as e:   # 首次需 earthengine authenticate
        raise RuntimeError("GEE 初始化失败，请先 `earthengine authenticate`") from e
    return ee

if __name__ == "__main__":
    ee = init_ee()
    print("GEE initialized for project:", PROJECT_ID)
```

#### (c) `scripts/verify_env.py`（骨架）
```python
# scripts/verify_env.py
# 环境校验：Python 版本、核心包、GEE 连通、栅格可读。输出追加到 progress/env.md
import sys, importlib, datetime, pathlib

REQUIRED = {
    "numpy": "1.24", "pandas": "2.0", "scikit-learn": "1.3",
    "xgboost": "2.0", "rasterio": "1.3", "geopandas": "0.14",
    "earthengine-api": "0.1.330", "geemap": "0.14",
}
rows = []

def check_py():
    ok = sys.version_info >= (3, 10)
    rows.append(("Python>=3.10", f"{sys.version.split()[0]}", "通过" if ok else "未通过"))
    return ok

def check_pkgs():
    all_ok = True
    for name, minv in REQUIRED.items():
        try:
            m = importlib.import_module(name)
            ver = getattr(m, "__version__", "?")
            rows.append((name, ver, "通过"))
        except Exception as e:
            rows.append((name, "缺失", f"未通过:{e}"))
            all_ok = False
    return all_ok

def check_gee():
    try:
        from src.gee.gee_init import init_ee
        init_ee(); rows.append(("GEE 连通", "ok", "通过"))
        return True
    except Exception as e:
        rows.append(("GEE 连通", "—", f"降级:{e}（可走本地路线）"))
        return False   # 非致命：GEE 不可达时允许本地备选

def main():
    ok_py, ok_pkg = check_py(), check_pkgs()
    check_gee()
    md = pathlib.Path("progress/env.md")
    ts = datetime.datetime.now().strftime("%Y-%m-%d %H:%M")
    with open(md, "a", encoding="utf-8") as f:
        f.write(f"\n## 环境核验 {ts}\n\n")
        f.write("| 项 | 版本/状态 | 结论 |\n|---|---|---|\n")
        for r in rows:
            f.write(f"| {r[0]} | {r[1]} | {r[2]} |\n")
    critical = ok_py and ok_pkg
    print("环境核验完成，详见 progress/env.md；关键项:", "全部通过" if critical else "存在未通过")
    sys.exit(0 if critical else 1)

if __name__ == "__main__":
    main()
```

#### (d) 《AI 辅助编程台账》字段规范（`progress/ai_coding_log.md`）
| 字段 | 说明 |
|---|---|
| 日期 | 操作日期 |
| 工具 | 所用 AI 工具（如 Trae / WorkBuddy） |
| 提示要点 | 关键 prompt 或指令 |
| 生成内容 | 产出的文件/代码片段 |
| 人工复核与修改点 | 人工改动与复核结论 |

---

## 5. 验收标准

**必须满足（否则本任务不通过）：**
- Python ≥ 3.10，且位于 `spatial-modeling` 环境；
- `requirements.txt` 存在，`uv pip sync` 可成功，核心包（earthengine-api、geemap、rasterio、geopandas、scikit-learn、xgboost）均可 `import`；
- `scripts/verify_env.py` 跑通，关键项退出码 0，并写入 `progress/env.md`；
- GEE 连通性已验证 **或** 已明确「GEE 不可达」并选定本地备选路线（中间产物格式不变）；
- 项目根目录**未提交**任何凭据、token、本地缓存目录。

**力争达到：**
- QGIS 3.x 已安装并验证（仅 B 使用，A 不安装）；
- 《AI 辅助编程台账》首条已建；
- 与成员A 的 M0 书面确认（坐标系/分辨率/类别编码/命名/Git 目录）已留痕。

---

## 6. 给 Trae 的执行约束

1. **不替代成员B 做系统级操作**：Miniforge/uv/Git 安装、GEE OAuth 认证由成员B 手动完成，Work Buddy 不代劳。
2. **依赖唯一来源**：`requirements.txt` 为唯一声明来源；新增依赖必须走 `uv pip compile` 重锁 + `uv pip sync`，**不得直接 `pip install`**。
3. **GEE 项目ID 集中管理**：只在 `src/gee/gee_init.py` 定义，脚本统一从模块导入，禁止硬编码其他项目ID。
4. **凭据管控**：不得在项目根生成或提交凭据、token、本地缓存目录；`.gitignore` 需补充忽略 `*.token`、`__pycache__/`、`src/gee/_local.py`、`progress/env.md` 之外的临时产物。
5. **需人工核对项**：GEE 数据集标识、波段名、边界文件原生坐标系（EPSG:32648 以所用边界文件原生坐标系复核为准），写入代码前标注「需人工核对」。
6. **模型归属（环境层约定）**：成员A 的 RF 属基线组；B 独立训练 Stacking 基学习器（RF+XGBoost+SVM），**不复用 A 的模型对象**，仅共享 N1 特征堆栈与 N2 样本划分。

---

## 7. 审核记录（Trae 执行后由 Work Buddy 追加）

### 2026-11-02 · Work Buddy 审查（基于 Trae 交付物）

**审查依据**：`progress/task-ENV-prep.md`、`progress/env.md`（6 次核验）、`progress/history.md`、`progress/ai_coding_log.md`、`requirements.txt`、`scripts/verify_env.py`、`src/gee/gee_init.py`、`.gitignore`。

**必须满足项（§5）**
| # | 项 | 结论 | 说明 |
|---|---|---|---|
| 1 | Python ≥ 3.10（spatial-modeling 环境） | ✅ 通过 | env.md 终态 3.10.22；早期 16:52 误用 base 环境(3.12.1)已纠正 |
| 2 | requirements.txt 存在 + uv sync 成功 + 核心包可 import | ✅ 通过 | requirements.txt 由 `uv pip compile` 生成（锁文件）；env.md 终态 12 项核心包全部 ✅ |
| 3 | verify_env.py 跑通、退出码0、写 progress/env.md | ✅ 通过 | 脚本含 sys.path 修复、GEE 非致命降级；终态退出码 0 |
| 4 | GEE 连通已验证 或 已明确本地备选 | ✅ 通过 | env.md 19:35/19:36 两次 GEE 连通 ok；OAuth 已认证 |
| 5 | 根目录未提交凭据/token/缓存 | ✅ 通过 | .gitignore 已覆盖 `.config/`、`credentials`、`*.token`、`.env`、`src/gee/_local.py` 等；git 未跟踪任何凭据 |

→ 必须满足项 **5/5 全部通过**。

**力争达到项（§5）**
| 项 | 结论 | 说明 |
|---|---|---|
| QGIS 3.x 安装/验证 | ⚠️ 未落实（非强制） | 全程未提及；若样本采集走代码方式(GEE/geemap)可不装，走桌面 GIS 方式则须补 |
| 《AI 辅助编程台账》首条 | ✅ 通过 | `progress/ai_coding_log.md` 已建，4 条记录含全部规定字段 |
| M0 书面确认留痕 | ⏳ 待边界文件 | 步骤8 阻塞于成员A 边界文件未交付，属已知阻塞、非 Trae 责任 |

**需人工核对 / 待你确认事项**
1. **GEE 项目ID** `spatial-modeling-513506`（`gee_init.py`）需你核对是否为真实 GEE 项目ID（代码已标「需人工核对」）。
2. **AGENTS.md 被更新**：从旧「AI编程协作者」草稿改为「执行者」正式版（与环境管理规则、缺资料暂停格式一致）。固定约定内容未变，属正向对齐，请确认是否由你本人修订。
3. **M0 书面确认**（坐标系 EPSG:32648、1992=30m/2021=15m、类别编码、命名、Git 目录）待边界文件到位后由你与成员A 完成。
4. **QGIS** 是否安装由你定夺（与采样方式绑定）。

**整体结论**：ENV-prep（任务一）**✅ 通过（含 3 项待办/待确认）**。必须满足项全部达标；待办 = QGIS（非强制）、M0 确认（待边界文件）、GEE 项目ID 核对。建议在边界文件到位后回头补齐步骤8并完成 M0 书面确认。

**下一步**
- 你确认后，`task-ENV-prep.md` 步骤8 维持 `[ ]` 直至边界文件交付；其余步骤可视为正式打勾。
- 可推进下一项任务编号（如 B-S1 样本工程）；注意 M0 未闭合项（坐标系/类别编码）是后续任务的硬前置。
