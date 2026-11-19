# N1-signoff 指导文件 · N1 节点收尾与签署

> 生成：2026-11-19（方向指导者）｜ 执行者：Trae（成员B 侧）｜ 上位：`AGENTS.md` v4、《数据与接口约定 v1》r5
> 本文件依据 AGENTS.md §六.5 七节模板生成。成员B 已完成三项检查并签署，本文指导 Trae 完成剩余文件系统动作与节点冻结。

## 1. 任务目标

关闭 N1 节点前的最后几步，使 N1 具备打 tag 条件：
1. 将已由成员B 三项检查通过并签署的 A-S2/A-S3 交接物纳入项目规范目录；
2. 把受控文本（ReadMe、A-S3_params、history）提交版本库；
3. 完成剩余签署载体（第2、3次纪要 B 补签、手写签名）；
4. 全部满足后打 `N1` tag。

## 2. 前置依赖

- ✅ 成员B 已完成（2026-11-19）：EPSG:32648 / 14 波段顺序 / 值域与 -9999 三项检查、云残留目视复核、5 份 tif MD5 逐字节校验、`pytest tests` 130 通过；已在 `readme_s2_v1_A.txt`、`readme_s3_v1_A.txt`、`A-S3_params_v1_A.md` 三份文件签署电子确认。
- ⏳ 待补齐（阻塞 N1 tag，不阻塞提交）：
  - **第2、3次小组讨论纪要**：当前 `docs/meetings/` 与桌面均未见，需成员A 提供原件后由 B 补签。
  - **手写签名**：打印后签署（线下步骤）。
- ⚠️ 待核验（AGENTS.md §五"N1 前须完成"）：街道级边界 v2、代理端口固定、GEE 导出闭环验证。

## 3. 资料清单

| 资料 | 期望路径/来源 | 状态 | 缺失处理 |
|---|---|---|---|
| 1992/2021 sr、pan15（3 份） | 桌面 | 已核 MD5 一致 | 缺失则暂停 |
| 1992/2021 featureStack（2 份） | 桌面 | 已核 MD5 一致 | 缺失则暂停 |
| readme_s2_v1_A.txt（已签） | 桌面 | 已签 | — |
| readme_s3_v1_A.txt（已签） | 桌面 | 已签 | — |
| A-S3_params_v1_A.md（已签） | 桌面 | 已签 | — |
| 第2、3次纪要 | 待 A 提供 | **缺失** | 暂停该项，先提交其余 |
| 街道边界 v2 | 待 A | 未见 | 标注，tag 前确认 |

## 4. 步骤拆解（Trae 执行）

| 步 | 内容 | 类型 | 依据 | 验收 |
|---|---|---|---|---|
| N1-S1 | 建目录 `data/processed/`、`data/feature/`、`docs/handoff/N1/`（不存在则建） | Trae | AGENTS §四 | 目录存在 |
| N1-S2 | 复制 3 份 sr/pan15 + readme_s2 → `data/processed/`，设只读 | Trae | §四 data/processed | 文件在、只读 |
| N1-S3 | 复制 2 份 featureStack + readme_s3 → `data/feature/`，设只读 | Trae | §四 data/feature | 同上 |
| N1-S4 | 复制已签 `A-S3_params_v1_A.md` → `progress/` | Trae | 交接单 | 文件在 |
| N1-S5 | 复制已签 readme_s2/s3 → `docs/handoff/N1/`（版本控制留存，因 `data/` 被 gitignore） | Trae | 缺 ReadMe 视为未交付 | 文件在且未被 ignore |
| N1-S6 | 更新 `progress/history.md`（N1 交接条目，倒序置顶） | Trae | §四 | 有条目 |
| N1-S7 | 校验 `.gitignore`：`data/`、`*.tif`、`config_local.json` 仍被忽略 | Trae | §三.4 | `git status` 不含 tif/凭据 |
| N1-S8 | `git add` 受控文件 → `git commit`（**不 tag**） | Trae | §六.8 | 提交成功、工作区干净 |
| N1-S9 | 第2、3次纪要 B 补签（文件到位后执行；缺则暂停此项） | B 实操 | — | 两份签署完成 |
| N1-S10 | 手写签名（打印签署：3 份 readme/params + 纪要） | B 实操 | — | 纸质签署完成 |
| N1-S11 | 以上完成 + 街道边界 v2/端口/GEE 闭环核验通过 → `git tag N1` | Trae/裁决 | §五 | tag 存在 |

> 关键：N1-S8 只提交、不 tag；`N1` tag 必须以 N1-S9/N1-S10 完成为前提，避免"带未签署载体打的节点 tag"。

## 5. 验收标准

引用条款（不写"符合规范"）：
- AGENTS.md §五 接收三项检查（EPSG:32648、波段/字段一致、值域与 NoData 合理）——**已由 B 验证通过**。
- AGENTS.md §七 测试规范（`pytest tests` 通过）——**已 130 passed**。
- 约定 v1(r5) §4.2 十四维顺序——**波段名逐列一致**。
- N1 tag 条件（本项目裁决）：三份文件已签 + 第2、3次纪要 B 补签 + 手写签名 + 街道边界 v2 到位（或书面裁决延后）+ git 工作区干净。

## 6. 执行约束

- 不改锁定数据（`data/raw` 边界、本批 tif 只读）；不修改 `AGENTS.md` 与约定；GEE 项目ID 不硬编码（走 `GEE_PROJECT`/`config_local.json`）。
- `data/` 不入库，仅以 MD5 + ReadMe 作凭证；`config_local.json`、凭据、token 不入库。
- 新增依赖先改 `requirements.in` 再 `uv pip compile`，不绕过清单。
- 未明确要求不 `git push`；不改动他人已锁定交接物（改则发新版本）。

## 7. 审核记录（成员B 三项检查 · 2026-11-19）

**结论：✅ 通过（N1 交接物技术验收合格，可提交；N1 tag 待签署载体补齐）**

| 检查项 | 方法 | 结果 |
|---|---|---|
| EPSG:32648 | rasterio 读 WKT + pyproj 解析 | ✅ 全部 WGS84/UTM48N，pyproj=32648（rasterio.to_epsg 空属 WKT 缺 authority 码，非缺失） |
| 14 波段顺序 | 读 GeoTIFF 波段名 vs 约定 4.2 | ✅ BLUE,GREEN,RED,NIR,SWIR1,SWIR2,NDVI,NDWI,NDBI,MNDWI,GLCM_CON,GLCM_ENT,GLCM_HOM,GLCM_VAR |
| 值域与 -9999 | 逐波段 min/max/nodata/NaN | ✅ nodata=-9999，14 波段共掩膜，无 NaN；光谱 0-1 / 指数 [-1,1] / HOM [0,1] / CON·ENT·VAR ≥0 |
| 分辨率 | `ds.res` | ✅ 1992=30 m，2021=15 m |
| MD5 | `md5sum` vs ReadMe | ✅ 5/5 逐字节一致 |
| 云残留 | 真彩色快视目视复核 | ✅ 有效区内未见明显云/云影残留 |
| 代码测试 | `pytest tests` | ✅ 130 passed |
| 签字 | readme_s2 / readme_s3 / A-S3_params | ✅ 成员B 唐磊 2026-11-19 电子确认 |

**唯一缺件**：第2、3次小组讨论纪要（未在项目/桌面找到），B 补签需先提供原件；街道边界 v2 待成员A。
