# N0 交付指导文件（N0-delivery-guidance）

> **角色声明**：本文件由方向指导者（WorkBuddy）依据最新 `AGENT.md` v2 生成。所有文件系统改动（复制 / 删除 / 覆盖 / 建目录 / 校验 / 改名 / git 操作）均由**执行者（Trae / 成员B）**执行，方向指导者不替代操作。执行者每轮仅处理本任务，先读 §3 资料清单，齐全后生成步骤清单并请求确认，再执行（见 `AGENT.md` 六.1~6）。

---

## 1. 任务目标

完成 N0 交接节点交付，使项目正式进入 N1。具体包括：

- 指令文件整合：`AGENT.md` v2 生效，停用旧 `AGENTS.md` 与 `WORK_BUDDY.md`；
- 约定文档升级到 r4 定稿版（2026-11-03）；
- 研究区边界文件交付与只读锁定；
- N0 交接纪要签署（含第6项街道边界补充确认）；
- 选题与分组材料底稿归档（第5项，成员A 已完成）；
- N0→N1 衔接项：GEE 项目ID 读取方式改造、环境版本回填、ASCII 要素词改名、git 初始化。

最终关闭 N0 节点，打 tag `N0`。

---

## 2. 前置依赖

| # | 依赖项 | 状态 | 说明 |
|---|---|---|---|
| D1 | 源文件 `C:\Users\MR\Downloads\AGENT.md`（v2 最新） | 已具备 | 将作为项目根 `AGENT.md` |
| D2 | 源文件 `C:\Users\MR\Downloads\数据与接口约定_v1 (2).docx`（r4 定稿版） | 已具备 | 覆盖 `docs/` 同名文件 |
| D3 | 选题与分组材料底稿（图第5项） | **成员A 已完成** | 待落位到 `docs/` |
| D4 | 边界文件 `longquanyi_boundary_v1.{shp,shx,dbf,prj,cpg}` + `boundary_readme_v1.txt` | **待成员A 交付** | N0 验收硬缺口 |
| D5 | r4 签署栏 + 纪要签署栏手写签字（A、B） | 待手写 | 见 §3 / §4-D |
| D6 | 用户裁决：边界文件是否入库（当前 `data/` 被 `.gitignore` 忽略） | 待裁决 | 见 §4-C4 |

---

## 3. 资料清单

| 类别 | 文件 / 产物 | 状态 | 负责人 | 备注 |
|---|---|---|---|---|
| 已有-源 | `Downloads/AGENT.md` v2 | 已具备 | 用户 | 复制到项目根 |
| 已有-源 | `Downloads/数据与接口约定_v1 (2).docx`（r4） | 已具备 | 用户 | 覆盖 `docs/` 同名 |
| 待创建 | `AGENT.md`（项目根） | 待创建 | 执行者(Trae) | 复制自 D1 |
| 待删除 | `AGENTS.md`（根） | 待删除(需用户确认) | 执行者 | 内容已被 v2 覆盖，无独有约束 |
| 待删除 | `WORK_BUDDY.md`（根） | 待删除(需用户确认) | 执行者 | 内容已被 v2 吸收 |
| 待升级 | `docs/数据与接口约定_v1.docx` | 待覆盖为 r4 | 执行者 | 当前为 2026-11-02 旧版 |
| 待交付 | `data/raw/longquanyi_boundary_v1.*` + `boundary_readme_v1.txt` | 待A交付→执行者校验 | A → Trae | MD5 `f19bf76b9fc0caee917102160cc12730` |
| 待创建 | `docs/meetings/N0_handoff_minutes.md` | 待创建 | 执行者 | 含签字栏 + 第6项确认 |
| 待归档 | `docs/选题与分组材料_v1_A.md` | 待A提供→落位 | A → Trae | 第5项已完成 |
| 待修订 | `src/gee/gee_init.py` | 待改为读环境变量 | 执行者 | N1 前必办，不阻塞 N0 |
| 待回填 | `docs/env_versions.txt` | 待B回填6包版本 | 执行者 | N1 前必办 |
| 待扫描 | 项目内中文要素词存量文件 | 待改名 | 执行者 | N1 前必办 |

---

## 4. 步骤拆解

> 以下 A~G 全部由**执行者(Trae)**执行；方向指导者不操作文件系统。

### A. 指令文件整合（对应图第4项）
- **A1.** 将 `C:\Users\MR\Downloads\AGENT.md` 复制到项目根，命名为 `AGENT.md`（文件管理器或 `copy` / `cp`）。
- **A2.** 比对确认旧 `AGENTS.md`、`WORK_BUDDY.md` 的内容已被 v2 覆盖：v2 已含角色定义（六节）、双机环境规则、目录机制、七节模板，无独有约束。
- **A3.** **经用户明确确认后**，删除根目录 `AGENTS.md`、`WORK_BUDDY.md`。
- **A4.** 验证：项目根仅保留 `AGENT.md` 为唯一指令文件；`git status` 不误跟踪凭据。

### B. 约定文档升级到 r4
- **B1.** 将 `C:\Users\MR\Downloads\数据与接口约定_v1 (2).docx` 覆盖到 `docs/数据与接口约定_v1.docx`（同名覆盖，保留文件名）。
- **B2.** 打开确认：版本标注为 **r4 定稿版（2026-11-03）**，含 3.3 边界锁定（MD5 `f19bf76b9fc0caee917102160cc12730`、面积 559.66 km²、EPSG:32648）。
- **B3.** 保留 `docs/数据与接口约定_v1-成员B核对确认单.md`（B 已提交，签名栏待手写）。

### C. 边界文件交付与锁定（N0 验收硬缺口）
- **C1.** 接收成员A 交付的 `longquanyi_boundary_v1.{shp,shx,dbf,prj,cpg}` 与 `boundary_readme_v1.txt`，放入 `data/raw/`。
- **C2.** 三项校验：① MD5 = `f19bf76b9fc0caee917102160cc12730`；② 面积 ≈ 559.66 km²；③ 投影 EPSG:32648（`prj` 文件或 `rasterio`/`geemap` 读取）。任一不符 → **暂停并报告**，不得猜测。
- **C3.** 校验通过后，对 shp 系列 + readme 设只读（Windows `attrib +R` 或 `chmod 444`）。
- **C4.** （待用户裁决）是否将 `data/raw` 边界文件入库：当前 `data/` 被 `.gitignore` 忽略，**建议保持忽略**，以 MD5 + ReadMe 作一致性凭证；若需入库，先从 `.gitignore` 放行边界相关项后再 `git add`（仅边界文件）。

### D. 纪要与签署（对应图第1、6项）
- **D1.** 新建 `docs/meetings/`，创建 `N0_handoff_minutes.md`，结构含：N0 交接概述、签字栏（成员A 签名 + 日期、成员B 签名 + 日期）、第6项确认栏（"研究区街道级边界由成员A 补充，成员B 接收后用于 N6 街道统计与扩张分析"——A/B 确认回复）。
- **D2.** r4 文档自身签署栏：A、B 手写签名 + 日期后，r4 进入只读基线（按约定变更控制）。

### E. 选题与分组材料（对应图第5项｜成员A 已完成）
- **E1.** 接收成员A 提供的选题与分组材料底稿，落位 `docs/`（建议 `docs/选题与分组材料_v1_A.md`）。
- **E2.** 在 `docs/meetings/N0_handoff_minutes.md` 记录"第5项已归档"。

### F. N0→N1 衔接（不阻塞 N0 签字，列为 N1 前必办）
- **F1.** 修订 `src/gee/gee_init.py`：删除硬编码 `PROJECT_ID` 常量，改为从环境变量 `GEE_PROJECT` 读取；未设置时读取本机 `config_local.json`；该文件加入 `.gitignore`（`AGENT.md` 三.3）。
- **F2.** 检查 `docs/env_versions.txt`：不存在则创建；成员B 回填 6 包实测版本（GDAL、rasterio、GeoPandas、scikit-learn、XGBoost、geemap），数值取自 `progress/env.md`。
- **F3.** ASCII 要素词改名：扫描项目内（尤其 `data/`、`result/`）含中文要素词的文件，按 `AGENT.md` 第二节要素词表改名（如 `2021_特征堆栈_v1_B.tif` → `2021_featureStack_v1_B.tif`）；当前 `data/` 为空则记录"无存量中文要素词文件"。
- **F4.** git 初始化（N1 前待办）：`git init`；N0 节点闭合后打 tag `N0`（不打 `final` 类）；`AGENT.md` 六.7：未经明确要求不 `git commit`/`push`，等用户指令。

### G. 进度归档
- **G1.** 执行完成后在 `progress/history.md` 按时间倒序追加本任务记录（日期、动作、结果）。
- **G2.** 生成 `progress/task-N0-delivery.md` 步骤打勾清单（执行者据本指导生成详细步骤并逐条确认）。

---

## 5. 验收标准

### 必须满足（全部通过方可关闭 N0）
- **N0-1** ✅ `AGENT.md` v2 项目根就位；`AGENTS.md`、`WORK_BUDDY.md` 已移除（经用户确认）。
- **N0-2** ✅ `docs/数据与接口约定_v1.docx` 为 r4 定稿版（2026-11-03），含边界锁定。
- **N0-3** ✅ 边界文件落位 `data/raw/`，MD5 / 面积 / 投影三项校验通过且只读锁定。
- **N0-4** ✅ `docs/meetings/N0_handoff_minutes.md` 含 A、B 手写签字 + 日期，且含第6项街道边界补充确认。
- **N0-5** ✅ 选题与分组材料底稿已归档 `docs/`。
- **N0-6** ✅ r4 签署栏 A、B 手写签字 + 日期。

### 力争达到（N1 前必办，不阻塞 N0 验收）
- **N1-1** ⏳ `gee_init.py` 改读 `GEE_PROJECT` 环境变量 + `config_local.json`。
- **N1-2** ⏳ `env_versions.txt` 回填 6 包实测版本。
- **N1-3** ⏳ ASCII 要素词改名无遗漏（或记录无存量）。
- **N1-4** ⏳ `git init` + tag `N0`。
- 注：QGIS 3.x 非强制（样本采集可走 GEE/geemap 代码方式）。

---

## 6. 执行约束

- **角色边界**：方向指导者只写本指导文件与验收标准，不替代执行者操作文件系统；执行者每轮仅处理本任务，先读 §3，齐全后生成步骤清单并请求确认再执行（`AGENT.md` 六.1~6）。
- **资料缺失**：若成员A 未交付边界文件或源文件不在 `Downloads`，执行者输出"缺少资料，暂停执行"，不得猜测（六.2）。
- **GEE 项目 ID 不得硬编码**（三.3）；改动 `gee_init.py` 时严格遵守。
- **凭据 / token / 代理 / 缓存一律不入库**（三.5）；`config_local.json` 加入 `.gitignore`。
- **脚本路径使用 `pathlib`**、以项目根为基准，禁止 `D:\` / `E:\` 绝对路径（三.4）。
- **文件命名** `期次_要素_版本_负责人.ext`，要素词一律 ASCII，禁止中文要素词（二、要素词表）。
- **交接物只读**，修改发新版本；接收方三项检查（EPSG:32648、波段/字段一致、数值范围与 NoData 合理）（五）。
- **未经明确要求不 `git commit`/`push`**，不创建凭据，不改动锁定数据（六.7）。
- 涉及 GEE 数据集标识、波段名、投影参数时，标注"需人工核对"（六.6）——本指导中边界 MD5 / 面积 / 投影为 r4 已锁定值，接收时仍建议复核。

---

## 7. 审核记录（Trae 执行后由方向指导者追加）

> 待 Trae 贴回执行反馈与 `history.md` 记录后，在此追加：日期、通过项、未通过项、原因、下一步建议。
> 格式：`通过 / 未通过 + 原因 + 下一步`。
