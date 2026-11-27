# N2-sample 指导文件（成员B · 样本工程）

> 版本：v1　生成日期：2026-11-20　方向指导者：WorkBuddy（按 AGENTS.md v5 §六.4）
> 适用对象：成员B 唐磊（执行者）
> 上位依据：《数据与接口约定 v1》r5 §5、§6、§7、§9；AGENTS.md v5 §二、§三、§五、§七
> 冲突裁定顺序（AGENTS §八）：约定 r5 > AGENTS.md > AI 默认习惯 > 个人判断

---

## 1. 任务目标

为 1992、2021 两期**各生成一份样本集**（Shapefile，交接主件），并产出**采样说明**与**可分离性检验报告**，交成员A 做质量把关。

- 布点方式：分层随机布点 + ESA WorldCover 辅助预分类 + GEE 影像目视核检（标签最终以目视判读为准，WorldCover 仅作候选点引导，不作标签来源）。
- 约束：每类 ≥100、验证集每类 ≥30、采样点最小间距 ≥2 个像元（按各期自身网格：1992 期 30 m、2021 期 15 m）。
- 划分：每期独立、按 class_code 分层 7:3、random_state = 42（约定 §6）。
- 两期样本集是五组模型（A：RF/XGBoost/Stacking；B：CNN/Transformer）的**共用输入**，接口必须一次锁定，不留歧义。

## 2. 前置依赖

| 项 | 状态 |
|---|---|
| N0 tag | ✅ 已打（AGENTS §五） |
| N1 tag | ✅ 已打（`git tag -a N1` → 7e172eb，2026-11-19 冻结） |
| 两期 14 维特征堆栈入 `data/feature/`（只读） | ✅ 1992_featureStack_v1_A.tif / 2021_featureStack_v1_A.tif |
| 区界 v1 + 街道级边界 v2 入 `data/raw/`（只读） | ✅ 三项检查已通过（N1-回执 §三） |
| 特征堆栈 ReadMe（波段序、-9999 共掩膜） | ✅ readme_s3_v1_A.txt |
| 代理端口固定 + GEE 导出闭环（B 侧） | ✅ 127.0.0.1:7897，双路线通过 |

**前置均满足，无阻塞。**

## 3. 资料清单（执行前逐项核对）

| # | 资料 | 位置 | 用途 |
|---|---|---|---|
| 1 | 两期特征堆栈 | `data/feature/*_featureStack_v1_A.tif` | 有效掩膜（-9999 排除）与采样底图 |
| 2 | 特征堆栈 ReadMe | `data/feature/readme_s3_v1_A.txt` | 波段序、值域、掩膜口径 |
| 3 | 区界 v1 / 街道 v2 | `data/raw/longquanyi_boundary_v1.*`、`longquanyi_town_v2.*` | 采样范围裁剪 |
| 4 | 约定 r5 §5 类别编码 / §6 样本集接口 / §7 命名 / §9 N2 验收 | `docs/数据与接口约定_v1.docx` | 上位口径 |
| 5 | N4 骨架样本接口 | `src/dl/data_patch.py::load_samples`、`src/dl/constants.py` | 消费方接口对齐 |
| 6 | N1-回执 §六 | `docs/handoff/N1/N1-回执_成员B_唐磊_2026-11-19.md` | B 侧下一步口径来源 |
| 7 | ESA WorldCover（GEE 数据集，候选点引导） | GEE 在线 | **需人工核对**：数据集 ID（如 `ESA/WorldCover/v200`）、类别值映射、2021 期适用性 |

以上 1—6 均已在位（2026-11-20 实测核对）。**资料齐全，不触发"暂停等待"。**

## 4. 步骤拆解

> 先向成员A/本人确认本清单后再创建文件（AGENTS §六.3）。每步编号即 `progress/task-N2-sample.md` 的打勾项。

| 步 | 内容 | 产出 |
|---|---|---|
| N2-S0 | 建 `data/sample/`、`docs/handoff/N2/`；新建 `progress/task-N2-sample.md` 步骤清单 | 目录 + 清单 |
| N2-S1 | 实现采样模块 `src/sample/sampling.py`（或按现有 src 结构落位）：① rasterio 读特征堆栈 → 有效掩膜（任一波段 = -9999 即排除）∩ 区界 v1；② 分层随机候选点（每类配额×冗余系数）；③ 最小间距过滤（grid 哈希或 cKDTree，间距按各期像元数：1992 期 ≥2×30 m、2021 期 ≥2×15 m）；④ `train_test_split(stratify=class_code, test_size=0.3, random_state=42)` 每期独立 → `split` 字段 | 采样模块 |
| N2-S2 | WorldCover 辅助：GEE 取 2021 期 WorldCover（裁到区界），按类别映射给候选点打**预标签**（Built-up→1、水体→4、耕地类→3、植被类→2，映射表随采样说明登记，**需人工核对**数据集 ID 与类别值）；1992 期无同期产品，用 GEE 1992 影像（TM 真彩/假彩）目视判读定标签，WorldCover 仅作空间分布引导（避免点位向 2021 景观偏置） | 候选点 + 预标签 |
| N2-S3 | 目视核检：GEE Code Editor / geemap 逐点叠加判读，剔除/改判错误点，补足每类配额；判读依据与改判数量写入采样说明 | 确认标签 |
| N2-S4 | 可分离性检验：两期分别按 14 维特征计算各类间 Jeffries–Matusita（JM）距离矩阵（或 Transformed Divergence，二选一并在说明中固定），输出 CSV 报告。**项目未定义 JM 通过阈值，只报告不判定，阈值标"待项目确认"** | 可分离性检验报告 |
| N2-S5 | 输出样本集：交接主件 `samples_1992_v1_B.shp`、`samples_2021_v1_B.shp`（GeoPandas 写出，EPSG:32648）+ 同内容 CSV 副本（供脚本消费，命名 `{period}_samples_v1_B.csv`，双格式在 ReadMe 声明）；字段严格按约定 §6 | 样本集两期 |
| N2-S6 | 同步生成 `tests/test_sampling.py`（AGENTS §七.2，随代码同步生成不等待确认）：正常（字段/数量/间距/划分比例）、边界（空掩膜、最小尺寸、间距=0 输入）、异常（period 非法、掩膜全无效应报错）；`src/sample/` 保留纯断言 `__main__` 冒烟块 | pytest 用例 + 冒烟 |
| N2-S7 | 采样说明 ReadMe → `docs/handoff/N2/readme_samples_v1_B.txt`：布点方法、WorldCover 映射表与数据集 ID、目视改判统计、间距与配额实测值、JM 结果、字段与划分复核 | ReadMe |
| N2-S8 | 交接：三项检查（坐标系 EPSG:32648 / 字段与编码 / 数值与划分合理性）+ 电子签署回执 → 成员A 质量把关（AGENTS §五 v5） | 回执 |
| N2-S9 | `progress/history.md` 倒序追加本轮记录 | 历史 |

**消费方接口对齐（随 N2-S5 一并完成）**：`src/dl/data_patch.py::load_samples` 的预留注释与实际路径按定稿样本集修正——注意三处口径修正：① 路径改 `data/sample/` 定稿名；② `split` 取值约定 §6 为 **train/valid**（现注释写 "train/val"，以约定为准）；③ `period` 为整型。这是上位文件与 N4 骨架注释的既有偏差，本轮顺带对齐。

## 5. 验收标准（逐条引用条款）

| # | 标准 | 条款依据 |
|---|---|---|
| F-1 | 字段齐全且取值合法：class_code 整型 1—4、class_name 四类中文、period 整型 1992/2021、split ∈ {train, valid} | 约定 §6 |
| F-2 | 每期每类 ≥100、valid 每类 ≥30（实测值写进 ReadMe） | 约定 §6 |
| F-3 | 每期独立、按 class_code 分层 7:3、random_state=42，且 train:valid 实测比例与分层一致 | 约定 §6；AGENTS §二 |
| F-4 | 采样点最小间距 ≥2 像元，按各期网格实测复核 | 约定 §6 |
| F-5 | 命名 `samples_{期}_v1_B.shp`，位置 `data/sample/`，要素词 ASCII | 约定 §7 |
| F-6 | 所有点落在区界 v1 内且 14 波段均非 -9999（有效掩膜内），复核脚本留痕 | readme_s3 §六.4 |
| F-7 | 两期可分离性检验报告齐全（JM 矩阵 + 类别对明细），仅报告不设通过线 | 约定 §9 N2 |
| F-8 | `pytest tests/test_sampling.py -v` 全通过（正常/边界/异常三类覆盖）；`python -m src.sample.sampling` 冒烟静默、退出码 0 | AGENTS §七.3/5 |
| F-9 | 无 print 验证、pathlib 相对路径、GEE 项目 ID 不硬编码、无凭据入库 | AGENTS §三、§七.1 |
| F-10 | 交接 = 文件本体 + ReadMe + 版本号，A 三项检查通过并电子签署 | AGENTS §五 v5 |

## 6. 执行约束

1. `data/feature/`、`data/raw/` 只读，不得改动；样本产出只写 `data/sample/`。
2. 未经明确要求不 `git commit` / `git push`（AGENTS §六.8）。
3. 每次 GEE 调用前人工开 VPN，代理 `127.0.0.1:7897`（B 侧已固定）。
4. WorldCover 数据集 ID、类别值映射 **需人工核对** 后才可用于预分类（AGENTS §六.6）。
5. 不得编造目视判读结论与 JM 结果；改判数量如实登记。
6. 测试不得依赖网络与真实大文件：采样核心逻辑用小尺寸合成堆栈测试，真实数据路径未就绪时按 AGENTS §七.4 用 skip + 显式报错断言。
7. 五组模型共用同一样本集：任何字段调整必须先与 A 电子确认，再发新版本（交接后原件只读）。

**待项目确认（不阻塞起步，但阻塞定稿）**
- ① 命名顺序：约定 §7 示例为 `samples_2021_v1_B.shp`（要素_期次_…），与 AGENTS §二"期次_要素_…"顺序相反（featureStack 示例即期次在前）。按裁定顺序本指导取**约定 §7 原文**，请 A 电子确认，避免 N3 复算时路径不一致。
- ② 交接主件格式：约定 §7 示例为 .shp；为方便 A 侧树模型与精度脚本复算，本指导加出 CSV 副本（双格式），需 A 认可。
- ③ JM 距离通过阈值：项目未定义，只报告不判定（AGENTS 红牌规则：不得套用跨项目默认阈值）。
- ④ 每类样本配额建议 120（84/36）起步、留改判冗余，最终以 A 质量把关意见为准。

**遗留提示（不属本轮）**：`progress/guidance/N4-dl-framework-guidance.md` 仍为 15×15/21×21 旧口径（history 2026-11-05 未决项），待指导者另轮更新；工作区尚有 2026-11-16 未提交改动（AGENTS.md、docs/learning/04、src/dl/*），待双方裁决是否并入下次提交。

## 7. 审核记录

| 日期 | 审核人 | 结论 | 证据 |
|---|---|---|---|
| 2026-11-20 | WorkBuddy（方向指导者） | 指导文件 v1 生成；前置依赖与资料清单实测核对通过；未执行任何文件创建/命令 | history.md、git tag N0/N1、`data/feature` 与 `data/raw` 在位清单（本文件 §2、§3） |
| （待填） | | 执行完成后按 F-1—F-10 逐条审核，结论固定"✅通过 / ❌未通过 + 违反条款 + 下一步建议" | 需路径、命令、日志、指标 |

---

*本文件为方向指导文件，执行者不得代为修改 §1—§5；执行中发现口径冲突先报告裁决（AGENTS §八）。*
