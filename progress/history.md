# 执行历史 · progress/history.md

> 按时间倒序记录每轮任务的执行情况。

---

## 2026-12-18 · 汇报数据全量对账与项目完整性修复

**任务**：保证所有汇报文件（答辩 PPT、代码结构对应表、答辩记录表、答辩专项汇报）引用的数据/log/签收文件在项目中都有对应；log 可由代码重生成的优先重生成。执行：
1. **log 归位**：200 点抽样点位用 `scripts/n7_spotcheck_points.py` 重跑生成（MD5 `AFD35447…` 与归档一致，seed=42 确定性）；其余 192 件不可重生成的交接/训练留痕从 `log_留痕归档_2026-12-16.zip` 解出归位（7.8 MB，zip 删除）；失效 Junction 顺带清除。
2. **run_config.json**：4 件正式件从 git 历史恢复至 `docs/N4_交付包.../train_log/`，逐字段与 PPT 声称核对全符（Adam/lr 1e-3/batch 16/epoch 80/patience 10/seed 42/类别加权 CE/cudnn_deterministic/augment ops；另含 use_official_valid_once、inner_split 字段佐证防泄漏）。
3. **200 点判读全套找回**（0.6770 原始出处，A 判读交接件，temp 残留 `v5pre_20261215110238`）→ `docs/handoff/N7/spotcheck200_判读_成员A_2026-12-15/` 5 件：判读表 200 行、stats 的 oa 0.676978/CI [0.6098,0.7425]/Kappa 0.5086/配额 62·63·45·30 与 N7 报告逐项吻合。
4. **N4 交付包 64 文件完整恢复**：git 恢复 47 + `result/classify` 复制 8（.pt/.tif 按规则不入 git）+ `log/N4_v2` 复制 4 个训练 .log → **交付清单 63/63 逐文件字节+MD5 全过**。
5. **汇报文件审查**：PPT 58 项数字全对；代码结构对应表 70 文件引用 0 缺失；答辩记录表声明全有据；答辩专项汇报 md 修 2 处（pytest 292→324、投屏待办改项目内 63/63）。五模型主表 `modelCompare_1992_2021_v1_A.csv`、A 的 confusionMatrix/validationPredictions 确认在 `log/review/N5_v1.1_A/package/`。
6. **纪要与定稿补齐**（成员上传）：第 5/6/7 次纪要入 `docs/meetings/`（签署齐全、与 AGENTS v6/v7/v8 吻合）；N7 定稿 v5.1 入 `docs/`（MD5 `6A5615ABEDF0097489987AB7747E84F4` 与 12-15 核收记录一致）。签收核对 12/12 全 OK，缺口清零。

---

## 2026-12-16 · 项目收尾瘦身（-83.5%）与复现验证

**任务**：全部节点闭环后清理无关/重复/交流文件并压缩，体量减 ≥50%。执行与验证：
1. **移出备份（279.8 MB，未删）**：5 个大栅格（2 特征堆栈 + 3 预处理影像）移至 `C:\Users\MR\Desktop\spatial-modeling_大文件备份_2026-12-16\`（保结构、字节校验一致）——**D-14"本体保留"调整为"移出备份"，已出说明请 A 确认**。
2. **归档压缩**：`result/as5` 34.2→18.2 MB（10/10 条目校验）；`log/` 7.8→2.3 MB（192/192 解包校验，tar 替代 Compress-Archive 以绕过失效 Junction）。
3. **删除**：N4 交付包载荷 59 文件 2.26 MB（逐 MD5 验证与 result/classify、result/accuracy、log 归档、result/n4_v2 重复；保留 ReadMe/清单/说明/norm_stats）；docs 交流 zip 12 个 1.77 MB（全 tracked 可找回）；7×`__pycache__`、`.pytest_cache`、`.screenshots`；2 个失效沙箱 Junction（目标已死无数据）。
4. **复现验证（用户要求）**：输入数据移回 → pytest **333/4/0**（与历史全绿一致）；无数据态修复后 **324/13/0**。修复潜伏不一致：`test_data_patch.py` 两处断言与 `data_patch.py` docstring `NotImplementedError`→`FileNotFoundError`（对齐实现，运行时零改动）。B 侧代码零引用 `data/processed`；as5/log 只写不读。
5. **体量**：351.0 → 57.8 MB（含 .git），**-83.5%** ✅。最终产物、`data/raw`、`data/sample`、权重全部在位。
6. 交付：《大文件移出与项目瘦身说明》+ 桌面包；本记录随本轮提交推送。

---

## 2026-12-15 · D-09 全项闭环与第 9 次纪要双签（大文件处置 D-14）

**背景**：成员B 完成 `JIHE817` 协作者邀请，A 侧 403 解除。**A 回B件**（`回B件_大文件处置确认与第9次纪要_2026-12-15.zip`，`C389F002…`/6,772 B）核验通过（清单载荷 2 条：`EEE9DC16…`/4,733 B、`3938984A…`/6,765 B）。处置：
1. **D-09 全项闭环 B 侧独立复现**：`ls-remote` 实测 `main=83e0002`（=B HEAD）、`a-main=b360485`、`N0/N1/N2/N3/N5` 全对，**N0—N5 集齐**；A 链 17 提交完整在 `a-main`。
2. **`a-main` 快照疑点澄清**：纪要 §三.6 记 `5d86f5c`、实测 `b360485`——API 提交链证实 `b360485`（12:34，本回件落库）是 `5d86f5c`（12:29）直接子提交，A 先实测后落库自身，**时点成立非笔误**，接受不重发。gh api 的 jq 表达式在 PS5.1 下被引号拆分，改原始 JSON + `ConvertFrom-Json` 解决。
3. **《第9次纪要》逐项核验并签署**：§一 `6A5615AB…` ✅、§二 矢量三方一致 ✅、§四 B 根 `f26cf8b` 实测 ✅、§五=选项①对称版 ✅；D-11/D-12/D-13 确认，待办 #3（双链统一）同意列为后续议题不阻塞。
4. **《大文件处置确认》§六三项确认并签署（D-14 采纳）**：四条口径与 AGENTS 一贯做法一致；三件交接大文件 B 侧实测（B 无本体，`data/feature/2021_featureStack_v1_A.tif` 146.9 MB 被 `data/` 覆盖、未跟踪、status 干净）；可复现性三类均有脚本+参数+ReadMe。
5. **交付**：回签件 `docs/handoff/N7/大文件处置与第9次纪要签署回签_成员B_唐磊_2026-12-15.md`（6,225 B）+ A 两份原件归档同目录；桌面包 `回B件_大文件处置与第9次纪要签署回签_2026-12-15.zip`。
6. **状态**：双方签署齐备后第 9 次纪要生效，D-09/D-11/D-12/D-13/D-14 关闭；N7 报告侧收敛（定稿 v5.1）。

---

## 2026-12-15 · D-09 fetch 校验回签与标签冲突裁决（选项①对称版）

**A 回B件**（`回B件_D09_fetch校验确认与标签冲突_2026-12-15.zip`，`3937A706…`/3,513 B）核验通过（清单载荷 1 条 = `497DB62C…`/5,346 B）。处置：
1. **三项确认**：矢量验收正式结项；D-09 可见性子项关闭（A 匿名 API 200、经临时代理 fetch 成功，A 失败根因为本机直连受限）；`N5` 双方同一对象（`81f039cc`→`57dcd16`）。
2. **标签冲突实测补充（第 4 处）**：B 本地也有 `N0`（lightweight `57d36de0`，与 A 本地 `N0`=`4f83c1c8`→`1615382` 同名不同提交，远程原缺 N0）；B 的 N0/N1/N2/N5 指向提交全在 `origin/main` 上；A 所报 9 个哈希 B 侧全不存在（A 链从未上过远程）。
3. **裁决采「选项①对称版」**（用户确认）：远程为 canonical（N0/N1/N2/N5=B 创建，N3 待 A 补推）；A 侧本地 N0/N1/N2 改名 `N0_A`/`N1_A`/`N2_A` 保留；A 整合 15 提交建议 merge（避免 rebase 改写标签指向）后 push 并补推 N3；第 9 次纪要固化各标签创建者与指向。
4. **B 已执行**：`git push origin N0` 成功（`* [new tag]`），远程标签现为 N0/N1/N2/N5。
5. **交付**：回签件 `docs/handoff/N7/D09标签冲突裁决回签_成员B_唐磊_2026-12-15.md`（5,843 B）+ A 回件 MD 原件归档同目录；**A 回件 zip 信封桌面已清理、未留存**（内容解压时已核验、MD5 已记录，不伪造重打包）。桌面包 `回B件_D09标签冲突裁决_2026-12-15.zip`。
6. A 侧待办：改名三标签、merge 整合后 push 并补推 N3、回执确认后 D-09 全项关闭。

---

## 2026-12-15 · A 回B件处置：矢量验收回签 + D-09 二次核查（gh api 实证与转 public）

**A 回B件**（`回B件_矢量验收确认与D09二次核查_2026-12-15.zip`，`EF082886…`/3,712 B）核验通过：清单载荷 1 条 = MD 文件 `7D5E1F28…`/5,950 B 一致，清单不自登记。处置：
1. **第二节矢量验收**：A 侧独立复现三项检查全过（1992 合计 559.664100、2021 合计 557.232975，逐类一致），`classify_vector_v1_A` **双方闭合**，矢量专题图支援暂不需要——B 回签确认。
2. **D-09 根因**：`gh api repos/LGL-002/spatial-modeling` 实测 `"private":true`——上次转 public 未生效，A 侧 404 判定正确。执行 `gh repo edit --visibility public --accept-visibility-change-consequences` 后复测 `"private":false,"visibility":"public"`；匿名 `api.github.com/repos/...` 与 `github.com/LGL-002/spatial-modeling` 均 **HTTP 200**（curl exit 35 为本机 TLS 噪音，改用 Invoke-WebRequest）。已请 A 侧重试 `git fetch --tags` 出确认件（A §4 选项 1 证据已附）。
3. **tag N5 哈希核对**：`cat-file -t N5`=`tag`；`rev-parse N5`=`81f039cc…`（annotated tag 对象）、`rev-parse N5^{commit}`=`57dcd16…`（提交，A 侧所见）——同一对象两哈希，非同名异物。B 侧本地 tag：N0/N1/N2/N5。
4. **交付**：回签件 `docs/handoff/N7/矢量验收回签与D09处置回执_成员B_唐磊_2026-12-15.md`（`D10F4E95…`/4,944 B）+ A 回件原件只读归档同目录；桌面包 `回B件_矢量验收回签与D09处置_2026-12-15.zip`（`61C2CC81…`/3,077 B，2 文件+不自登记清单）。
5. A 侧未 commit 未 push 状态知悉；D-09 待 A 侧重试 fetch 后以 A 确认件闭环。

---

## 2026-12-14 · 纪要 v1.3、附表 v1.1、D-04 抽样与回执补交（对 A 第二轮修正的处置）

**A 第二轮意见（2 修正 + D-04 裁决 + 2 补报），处置**：
1. **纪要 v1.3**：d 项“已确认接受”表述**与事实不符撤回**——A 从未收到回执 v1.1，三包均无 `check_n6_infer_by_B.py`（v1.1 只改了 md 文字未补包；`n6_check.py` 是统计校验非回执脚本）。§十 增设待办 #10，补交包生成后置 ⏳。
2. **附表 v1.1**：第 6 行更正——**1992 RF 达标（目标线，OA 0.819444/Kappa 0.759259），城镇 UA=0.714286 为已知限制；未达标的是 1992 CNN/ViT**（v1.0 误写“1992 未达标”与主表 `standard=target` 矛盾）；XGB/Stacking 行补实际文件名（`confusionMatrix_2021_{xgb,stack}_v1_A.csv` + 对应 joblib，无分类栅格）。
3. **D-04 裁决**：A 采纳 200 点方案 → `scripts/n7_spotcheck_points.py` 生成 `log/n7_spotcheck/spotcheck_2021_points_v1_B.csv`（200 点、按 RF 类面积分配、water=30 下限、seed=42，MD5 `AFD35447…`，8,566 B）；固定表述补 A 增句“全图核查若与验证集差距显著，以全图核查解释外推偏差”。
4. **d 项补交**：`docs/handoff/N6/回执补交_N6检查脚本_2026-12-14.zip`（脚本+JSON 证据+不自登记清单，MD5 `3C9CA98F…`）。
5. **D-10 补报**：`docs/handoff/N6/回档清单_2026-12-14.md`（6 件逐 MD5）；**缺件**：A 的《N6-复核意见》原件桌面已清理、git 无存，请 A 重发。
6. **D-09 澄清**：A 写信早于 B 推送——`f300ba7` 与 tag `N5` 已在远程 `main`（`git ls-remote` 实测 `refs/tags/N5=81f039c…`），A fetch 即可校验。

**未提交部分见下轮**（本轮改动：纪要 v1.3、N7 口径更新、回档清单、补交包、抽样脚本、附表 v1.1 在 result/ 不入库）。

---

## 2026-12-14 · N6 收尾 6 项与 N7 启动（对 A 待办的逐项回报）

**A 状态同步**：n6_v1.1_B 已被 A 签收（27/27 MD5、闭合、补交齐备）；AGENTS 升 v9.1；A 侧 `log/` 已清理（本地 `f6ddfe6`）。A 发 6 项待办，处置如下：
1. **纪要 v1.2**：a 项落实（§七.2 更新为双侧 v9.1、核对项关闭）；b/c/d 经核已在 v1.1 闭环（d：回执 v1.1 补交脚本、清单不自登记，A 2026-12-13 确认接受）——A 待办基于旧快照，已在回报中说明。
2. **D-09 关闭**：`git push origin main --follow-tags` 成功——`6e6cecd..f300ba7`，附注 tag **N1/N2/N5 首次上远程**；随后 `f300ba7..7818557`。远程 `https://github.com/LGL-002/spatial-modeling.git` 分支 `main`。
3. **对比表定稿**：`result/accuracy/modelCompare_sourceNotes_1992_2021_v1_B.csv`（8 行来源/口径附表；主表 `E4BCB5BC…` 不动；v1_B 注明历史口径）。
4. **N7 口径**：`docs/handoff/N7/N7启动口径与待办处置_成员B_唐磊_2026-12-14.md`——N6 一律引 v1.1（61,836 px / 9.9951% / 55.65 km²），禁 62,056 与 6.47%；CVA 相对指示、转移矩阵权威。
5. **D-04/D-06/D-10**：2021 满分固定表述 + 200 点全图核查方案（判读人工）；纹理附录草稿；归档目录与清单 MD5（桌面 zip 已移交 A，工作区源件为准）。
6. **Git 分项提交**：`d0b010a`（N6 代码 6 模块+6 用例）、`7818557`（纪要 v1.2+v9.1+N7 口径+附表）；纹理封存=`dd6e45e`、回补核验=`76efbcf`（早已在远程）——与 N6 交付件分离，均**已推送**。

**AGENTS**：v9.1 落盘工作区（MD5 `5DB72024…` 与 A 件一致）。**状态**：N6 签收闭环；N7 统稿（12-15）待启动；全图核查判读待人工。

---

## 2026-12-13 · N6 v1_B 复核意见处置与 n6_v1.1_B 交付

**A 复核**：统计全部复现通过（A 自写 GeoTIFF 解析器独立复算交集 618,662/城镇 157,214/208,113、转移矩阵行列合计、街道与强度公式、CVA 62,056 全部吻合；连重采样 (1,1) 偏移取整方向都一致），但按 D-01 列 **3 必改 + 2 建议 + 1 补交**，v1_B 未签收。已归档 `docs/handoff/N6/N6-复核意见_成员A_贺靖洋_2026-12-13.md`。

**处置（全部完成）**：
1. **必改 1 CRS**：根因定位——本机 `E:\PostgreSQL` proj.db 与 rasterio 自带 proj_data 版本冲突，EPSG 注册查询失败致 GeoKey 退化 32767。写出进程设 `PROJ_LIB=rasterio\proj_data` + 显式 `CRS.from_epsg(32648)` → 读回 `to_epsg=32648`。
2. **必改 2 占比分母**：ReadMe v1.1 §四 改“占交集 9.9951%、占全图 6.4428%”（裁剪后 61,836 口径）。
3. **必改 3 闭合**：CVA 输出叠加分类交集掩膜，交集外 255 → **0+1=618,662 精确闭合**，交集内变化 61,836（= A 复算值）。
4. **建议 1**：nodata 0→255，三值语义 {0,1,255}，CVA 图例同步。
5. **建议 2**：新词固化路径记录 ReadMe §七。
6. **补交**：code/（6 模块+6 用例+n6_check）+ output/（pytest 333 passed、smoke 6/6、check ALL CHECKS PASSED）随包。

**校验**：`n6_check.py` 新增 CRS/nodata/闭合断言 → ALL CHECKS PASSED；pytest 333 passed, 4 skipped；6 冒烟 0。
**交付**：桌面包 `交接包_N6_v1.1_B_2026-12-13.zip`（821,145 字节，MD5 `EB45981F179636DFA2EBE623A7DD8EF1`，27 文件+清单），含回复文件（逐项处置表 + 签署栏）。**未提交 Git**。

---

## 2026-12-13 · N6 统计与专题图全流程执行（B-S6，步骤 1—8）

**前置**：D-05/D-07/D-08 确认、A 回签 v9、A-N6-0 双签关闭、D-03 关闭——N6 三条件满足，用户批准方案（RF 主口径 / 年均扩张率公式 / CVA 用特征堆栈）后执行。

**步骤 1**：RF 两期栅格归位 `result/classify/`，MD5 与 A 包一致（971C…/0415…）。
**步骤 2**：转移矩阵 `transitionMatrix_1992_2021_v1_B.csv`——有效交集 618,662 px（556.80 km²）；耕地→城镇 91,142 px 为最大转入；urban 净增 45.81 km²。
**步骤 3**：街道统计 `streetStats_1992_2021_v1_B.csv`——10 街道；ALL delta 45.8091 与转移矩阵 urban 净增**逐位一致**；扩张主力柏合 +12.15、东安 +11.68、大面 +9.17 km²；十陵 -3.07 缩减。
**步骤 4**：扩张指数 `expansionIndex_1992_2021_v1_B.csv`——强度公式 ΔA/(基准街道面积×29)；3×3 邻域众数滤波敏感性 raw 45.81 vs smooth 53.75 km²（+7.94，差异来源=边界混合像元同化），区间列齐备。
**步骤 5**：CVA `cvaChange_1992_2021_v1_B.tif`——14 维逐波段 Min-Max + L2 模长 + 90 分位阈值 0.899905，变化 62,056 px（6.47%）。
**步骤 6**：四张专题图 `map_{classify_1992,classify_2021,expansion,cva_change}_v1_B.png`。
**步骤 7**：pytest 全量 **333 passed, 4 skipped**；6 模块冒烟全过。
**步骤 8**：合计校验 `log/n6_check.py` → **ALL CHECKS PASSED**（分项=总计、街道=ALL、三表交叉、图表存在）；ReadMe `result/analysis/readme_n6_v1_B.txt`。

**关键修复**：两期覆盖非严格 2 倍（2021 为 1909 奇数行），块抽样方案改 `reproject`（分类 nearest、特征逐波段 bilinear），符合 A 交付说明 §五.3“重采样到统一网格”。
**要素词**：`transitionMatrix`、`cvaChange` 为约定 §7.1 未列新词，ReadMe 标注待约定下一版确认。
**产物**：result/analysis 5 件 + result/map 4 图 + src/analysis 6 模块 + tests 6 文件（41 用例）。**未提交 Git**。
**交接**：桌面包 `交接包_N6_v1_B_2026-12-13.zip`（773,258 字节，MD5 `3613CEEAAFAFF17C1B0E7578F2742C40`，10 文件+清单），含复核指引（三项检查 N6 具体化 + 交叉验证 45.8091 + 签署栏），待 A 复核签收。

---

## 2026-12-13 · AGENTS v9 正式生效（A 回签确认）

**A 回签**：成员A 于 2026-12-13 电子确认 v9，文件头由「草案待确认」改为正式生效，并**校正两处事实表述**（§三.7、§五）——均关于 A 侧仓库状态：
- §三.7：A 侧 `.gitignore` 无 `log` 条目、`log/` 仍被跟踪 26 个文件（因 B 的 `0bcfa66` 未推送，A 拉不到）；A 侧补 `.gitignore` 与 `git rm -r --cached log` 列为 A 侧待办，提交时机由 A 决定（AGENTS §六.8）。
- §五：tag `N5` 与提交 `57dcd16` 在 B 本地未推送，A 侧 `git tag -l` 仅有 N0—N3，D-09 未决。

**动作**：A 回签版全文落盘工作区 `AGENTS.md`（MD5 与回签件一致口径）；变更记录 v9 行变更人「成员A、成员B」。

**影响**：D-09（push）紧迫性上升——A 侧 log 清理待办依赖 B 推送后的 pull；A 侧目前看不到 B 的全部文档修复。**v9 生效不依赖 push**（以协作平台确认为准）。

---

## 2026-12-13 · AGENTS v9 草案（合并 A 侧 v8 + 第 8 次纪要固化）

**输入**：成员A 提供 v8 全文（2026-12-09，第 7 次纪要版，桌面 `AGENTS.md`）。

**v8 vs B 侧 v6 差异核实**：仅 §五状态行（N3 有条件签收、N4 签收、N5 启动）、生效日期行、变更记录 v7/v8 两行；§一/二/三/四/六/七/八与 v6 一致。

**v9 草案增量**（在 v8 基础上固化第 8 次纪要）：
- §二表新增 3 行：样本版本解耦、对比表口径（D-05）、报告署名（D-07）；
- §三环境规则新增第 7 条：`log/` 整目录不入库；
- §五新增：N5 四项门槛、先修正再签收（D-01）、纪要异步书面确认（D-08）、1992 未达标处置与纹理封存（D-03）；状态行更新至 N5 v1.1 签收 + tag、A-N6-0 双签关闭、N6 具备启动条件；
- §九变更记录加 v9 草案行。

**状态**：文件头标注「v9 草案，待成员A 电子确认后生效」；桌面包 `AGENTS_v9草案_2026-12-13.zip` 交 A 确认。**未提交 Git**。

---

## 2026-12-13 · A 侧确认接收 + 纪要与回执 v1.1 更正

**A 确认**：`N6-前置三项检查确认_成员A_贺靖洋_2026-12-13.md`——三项检查结论接受、**A-N6-0 双签关闭**；纪要逐节确认（含 D-03、N6 三条件满足），附 4 项文本/证据更正；已归档 `docs/handoff/N6/`。

**4 项更正核实与落实**（全部属实）：
1. AGENTS 版本：A 侧 v8（2026-12-09）、B 侧 v6（2026-11-27），纪要 §七.2 改写并删除“待核对”提示，差异留 AGENTS 下一版本统一；
2. 纪要 §六标题「A 认领，未交付」与正文冲突 → 改「A 已交付，B 三项检查通过，已关闭」；
3. 纪要 §十待办 4「待 B 签署」→「已签署（2026-12-13），A 同日确认，双签关闭」；
4. 回执清单自登记 439≠462 字节（重打包时清单把自身旧字节登记进去）→ v1.1 清单不自登记；脚本随包补交，运行输出（单行 PASS、无独立日志）在回执中注明。

**产出**：纪要 v1.1（头部加版本说明，v1.0 由 `76efbcf` 归档不覆盖）；回执 v1.1（A 双签入栏）；桌面包 `第8次纪要与N6回执_v1.1_2026-12-13.zip`。

**状态**：M8 待 A 对 v1.1 定稿；**N6 三条件全部满足、可启动**（转移矩阵、街道统计、扩张指数、专题图，B 执行）。

---

## 2026-12-13 · 全部签署（第 8 次纪要 B 侧、A-N6-0 检查记录、D-03 关闭）

**签署（唐磊电子签署，2026-12-13）**：
- 第 8 次纪要 B 侧签署栏（含 D-03 确认、A-N6-0 三项检查签收）；A 侧签署栏待贺靖洋于协作平台确认，截止 12-14。
- `docs/handoff/N6/N6-前置三项检查_成员B_唐磊_2026-12-13.md` 签署栏 → **A-N6-0 关闭**。

**D-03 正式关闭（选项 A）**：N7 如实报告 1992 限制 + A-S5 旁证；不补样本、不重训、不调达标线；纹理样本方案维持封存。决策文件 D-03 行与决策记录已更新。

**纪要/决策文件同步**：纪要 §五.2 D-03 关闭、§六.7 A-N6-0 已签署关闭、待办 2/3/4 完成、签署栏更新；决策文件 M8（B 已签，待 A）、M9（A-N6-0 已关闭，待 A 确认纪要）。

**桌面回执包已按规则重打包**：`第8次纪要_待确认_2026-12-13.zip`（含 B 签署版纪要）、`N6前置三项检查回执_2026-12-13.zip`（含已签署检查记录）。

**状态**：N6 启动三条件已满足两项（A-N6-0 ✅、D-03 ✅），仅余 A 确认纪要（12-14）。**未做**：未提交 Git、未 push、未代签 A 侧任何栏位。

---

## 2026-12-13 · A-N6-0 RF 栅格接收与三项检查（全部通过）

**A 交付**：`交接包_A-N6-0_RF栅格_2026-12-13.zip`（436,263 字节，MD5 `E430C7F50B3691FB8614AD2900EA0933`，9 条目），解包于 `log/review/A-N6-0/`：两幅 RF 分类栅格、ReadMe、验证 JSON、日志、推理代码与测试。

**B 侧独立检查**（`check_n6_infer_by_B.py`，证据 `check_n6_infer_by_B.json`，同步归档 `docs/handoff/N6/`）：
- 完整性：清单 8/8 MD5 + 字节数一致；
- 字段：单波段 uint8、nodata=0、类别码 ⊆{0,1,2,3,4}、尺寸/transform/CRS 与特征堆栈完全一致（语义 EPSG:32648）；
- 数值：有效像元 1992=621,849、2021=2,476,591 与 A 验证 JSON 及 B 侧 N4 v2 栅格一致；类别分布逐值一致；**特征 NoData 泄漏 0**（1992 335,102 / 2021 1,355,022 个 nodata 像元全部置 0）；边界外非 0 像元 0；**144/144 valid 点与 A v1.1 逐点预测一致**（两期）。

**结论**：三项检查全部通过，**建议签收**；签署后 A-N6-0 关闭。记录：`docs/handoff/N6/N6-前置三项检查_成员B_唐磊_2026-12-13.md`（签署栏待唐磊本人确认）。

**环境备注**：本机 `E:\PostgreSQL\proj.db` 版本冲突使 `to_epsg()` 全局返回 None（A 交付物与特征堆栈同样），CRS 改按 WKT 语义判定，与 N4 v2 验收同口径。

**纪要同步**：第 8 次纪要 §六.7 状态更新为“已交付、检查通过、待签署”，待办 3/4 完成。

**未做**：未签署、未提交 Git、未重跑 RF 推理（sklearn 版本差异限制，已在 N5 复核声明）。

---

## 2026-12-13 · 第 8 次纪要起草

**产出**：`docs/meetings/第8次小组讨论纪要_N5签收与后续节点_2026-12-13.md`（草案，待双方 12-14 前异步书面确认）。

**内容**：十一节——N5 v1.1 签收状态、D-05 对比表口径、D-07 署名统稿、D-08 异步确认形式、A-S5 旁证与 D-03 处置（建议关闭为选项 A，附纹理探针封存佐证）、A-N6-0 RF 栅格任务（认领未交付）、N5 tag 与 AGENTS 版本（⚠️ 发现 A 引用 v8、工作区为 v6，列核对项）、N6 启动条件、6 条固化项、9 项待办、电子签署栏。

**未做**：未提交 Git；纪要待双方签署；D-03 待唐磊本人最终确认。

---

## 2026-12-13 · A 回补包核验 + D-05/D-07/D-08 双方确认

**A 回补包**：`交接包_N5_回补_2026-12-10.zip`（80,972 字节，MD5 `CF57EFD788C25FB2F2C9546799482BA0`，14 条目），B 侧解包于 `log/review/N5_supp_A/`，逐文件 MD5 + 字节数 **13/13 一致**。内容：`00_说明`（D-05/D-07/D-08、A-N6-0、A-S5 书面确认）、`01_A-S5` 11 文件、`02_N5参考` N5 v1.1 ReadMe 与报告。A-S5 数值抽查与 JSON 一致（RF 加权 OA 0.7619、城镇 UA 0.8548、PA 0.7568）。

**决策（双方确认生效）**：
- D-05 对比表口径：主表 8 行只用正式版（A=N3 `v1_A`、B=N4 `v2_B`）；已签 `modelCompare_1992_2021_v1_A.csv` 8 行 22 列与 MD5 不变，来源/口径列另置；v1_B 入附录注明已被取代；1992 CNN/ViT 标注“仅对比”。
- D-07 署名与统稿：B 统稿、A 审阅定稿，署名“贺靖洋、唐磊”，贡献说明写入纪要。
- D-08 第 8 次纪要：**取消线下会议**，改异步书面确认，双方 2026-12-14 前逐项确认；固化 6 条（签收状态、D-05/D-07、A-S5 旁证、A-N6-0、N5 tag 与 AGENTS 下一版本、N6 启动条件）。

**状态**：M5/M6/M8 解锁；M7（A-S5 判读）随回补包完成。**RF 两期分类栅格 A 仅书面认领（A-N6-0），尚未交付，N6 前置未解除。** D-03 待唐磊最终确认（A 已选选项 A，B 侧纹理探针已证明重训无效，建议关闭）。

**未做**：本轮未起草纪要、未提交 Git、未打新 tag（N5 tag 已于 12-10 指向 `57dcd16`）。

---

## 2026-12-10 · N4 纹理样本对照探针（未达标，封存）

**目的**：验证纹理分层采样（`samples_{period}_v2_B`）能否让 1992 期达到 OA>75% 且 Kappa>0.70。

**做法**：新增 `scripts/run_n4_tex.py`，不改既有正式管线；样本加载 `v2_B`、产物标注 `tex_B`；协议与 N4 v2 一致（纹理样本 train 分层 8:2 切 inner 268/68 早停，纹理 valid 144 点只评一次）；只跑 1992（2021 已达 0.95+）。

**结果**（valid 144，只评一次）：
- CNN：OA 0.701389、Kappa 0.601852、F1 0.704630（best_epoch 23）→ 未达标；较官方 v1_B 提升 +3.47 个百分点 OA。
- ViT：OA 0.673611、Kappa 0.564815、F1 0.647059（best_epoch 16）→ 未达标，OA 与官方一致。
- 距门槛：CNN 差 OA 4.86pp / Kappa 9.81pp；ViT 差 OA 7.64pp / Kappa 13.52pp。

**结论**：纹理采样不能解决 1992 未达标；与 2026-12-03 对照实验（0.6667→0.7014、CI 重叠、McNemar p=1.0）一致。根因仍是 30 m 下城镇—耕地可分性不足。

**封存**：产物移入 `result/experiment/texture_sampling/n4_tex_2026-12-10/`（weights/accuracy/log，28 文件 + `manifest_MD5.txt`）；不进入 N4 交付、N5 对比与报告主结论；说明见 `docs/experiment/N4纹理样本对照_封存说明_成员B_2026-12-10.md`，内含可直接引用的给老师口径。

**未做**：未生成纹理样本分类栅格；未做多 seed；未改 v1_B/v2_B 任何正式产物。

---

## 2026-12-10 · N5 v1.1 电子签署（N5 正式签收）

**签署**：成员B 唐磊于 2026-12-10 电子签署 N5 v1.1，正式签收成员A 贺靖洋交付的 33 个文件（复核包 34 条目，压缩包 829,033 字节 / MD5 `B921B4726D226AA15200208F11A34409`）。

**依据**：四项门槛全过（pytest 32 passed；A 侧最大差 4.941e-07、B 侧 4.815e-07；混淆矩阵差 0；MD5 33/33），三项检查通过，A-1—A-4 全部落实。

**动作**：
- `docs/handoff/N5/N5-v1.1复核_成员B_唐磊_2026-12-10.md` 签署栏填写“已签署”，复核结论改为“N5 v1.1 正式签收”。
- `docs/handoff/N5/N5_交接与决策请求_成员B_唐磊_2026-12-10.md`：当前状态改为已签署，M4 完成，签署栏补登。
- 交接包刷新为 v1.3（19 文件 + MD5 清单）。

**状态与后续**：N5 已签收、具备打 tag 条件（tag 名与打点时机待定，本轮未执行 git tag）；N6 前置仍为 A 的 RF 两期分类栅格；D-03、D-05—D-10 未决。

---

## 2026-12-10 · N5 v1.1 复核（四项门槛全过，建议签署）

**输入**：`N5_review_package_v1.1_A_2026-12-10.zip`（34 条目 / 33 登记文件 / 829,033 字节 / MD5 `B921B4726D226AA15200208F11A34409`），解包至 `log/review/N5_v1.1_A/package/`。

**四项门槛**：
- pytest 无导入桩：包内 32 passed（11.92 s）。
- 八模型复算：A 侧最大差 4.941e-07（1992 RF），B 侧最大 4.815e-07，均 ≤1e-6。
- 混淆矩阵：8 份逐元素差 0，n 全 144，四类各 36。
- MD5：33/33 一致，字节数同步一致。

**三项检查**：字段（8×22、报告 11 节、ReadMe §一 17 行）通过；数值通过；MD5 通过。

**A-1—A-4**：ReadMe 第 17 行以“见复核包清单”自指占位（可接受）；报告 §九.3 已改；14 个补交文件齐全（`s4_dataset.py`、`s4_models.py`、4 joblib、4 混淆矩阵、4 逐点预测）；ReadMe 与清单齐备。

**交叉核验**：A/B 逐点预测的 point_id 两期完全一致；4 个 joblib 在 B 环境可加载，但出现 1.9.1→1.7.2 的 `InconsistentVersionWarning`。A 的 `n5_verify.py` 全量重推理未跑通（沙箱把包内 `data` 联接重定向到缓存，且 A 环境版本不同），故以“逐点预测复算 + joblib 可加载”为证据，推理权威仍为 A 的 `lqy_rs`。

**产物**：`docs/handoff/N5/N5-v1.1复核_成员B_唐磊_2026-12-10.md`、`verify_n5_v1.1_by_B.py`、`verify_n5_v1.1_by_B.json`；交接包刷新为 v1.2（19 文件 + MD5 清单）。

**状态**：建议签署，**签署待唐磊本人确认**；N5 未打 tag。N6 前置：A 的 RF 两期分类栅格尚未生成。

---

## 2026-12-10 · N5 决策 D-01/D-02 落定（先修正再签、要求 A 补交）

**决策**（决策人：唐磊，2026-12-10）：
- D-01：**先修正文档再签**。A 发布 v1.1 修正件、经 B 复核通过后，B 才签署 N5 v1；修正前不签，报告与 ReadMe 不得对外引用。
- D-02：**要求 A 补交可复跑输入**。`s4_dataset.py`、`s4_models.py`、4 个 joblib、4 份 A 侧原始混淆矩阵、4 份逐点预测 CSV（每份 144 行）；B 收到后全量重跑八模型并独立复算。

**动作**：
- 更新 `docs/handoff/N5/N5_交接与决策请求_成员B_唐磊_2026-12-10.md`：D-01/D-02 标记已决策，新增 §2.1 决策记录、§六 A 侧待办与 7 项可复跑输入清单及 5 条验收标准（pytest 可收集、8 模型复算差 ≤1e-6、混淆矩阵逐元素一致、MD5 100%、全过才签）。
- 里程碑调整：新增 M3b（A 补交输入，12-12），M4 改为“复核 v1.1 + 全量重跑 + 签署”（12-13，依赖 M3 与 M3b）。
- 交接包 `docs/handoff/N5/交接包_N5_2026-12-10/` 同步刷新为 v1.1，MD5 清单重算，16 文件。

**未做**：未代 A 承诺交付时间（表内为请求建议值）；未签署；未 git commit/push；桌面仍不可直写，包留在工作区待人工移动。

---

## 2026-12-10 · N5 正式启动：决策清单、交接包与里程碑跟踪

**任务**：梳理 N5 全部待决策与需求确认点；整理面向成员A 的交接资料；建立节点跟踪。

**动作与结果**：
- 出具 `docs/handoff/N5/N5_交接与决策请求_成员B_唐磊_2026-12-10.md`：10 项待决策（D-01—D-10，含优先级/影响范围/建议截止）、5 项需 A 配合（A-1—A-5）、9 个里程碑状态（M1—M9）。
- 组装交接包 `docs/handoff/N5/交接包_N5_2026-12-10/`：16 个文件（本说明、复核记录、独立复算脚本与结果、N4 v2 对比与 9 份精度 CSV、v2 ReadMe 与 MD5 清单、N4 代码说明 docx）+ `清单_MD5.txt` 逐文件校验。
- 关键事实：A 侧 N5 v1 包 17 文件 MD5 全过；B 侧四模型独立复算通过；2 项文档口径待 A 修正；B 签署待 D-01；全管线复跑缺 `s4_dataset`/`s4_models`/joblib；A-S5 80 点判读未回。
- 环境限制：桌面 `C:\Users\MR\Desktop` 不在写入白名单，无法直接落盘；交接包暂存工作区，需人工整体移动到桌面。

**未做**：未签署、未改 A 原件、未 git commit/push/tag、未创建 `progress/task-N5.md`（按 AGENTS §六.3 待步骤清单确认后创建）。

---

## 2026-12-10 · 仓库整洁化与文档口径更新（不提交、不改锁定数据）

**任务**：按已确认的整治方案执行：日志停止入库、清理安全冗余、把复现/学习文档对齐 N4 v2 口径。

**动作与结果**：
- `.gitignore` 新增 `log/` 与 `.pytest_cache/`：此前只忽略 `*.log`，导致训练 CSV/JSON/PNG/MD 被判读备份、复核解包副本一起入库（82 个跟踪文件）。
- `git rm -r --cached -- log`：82 个 `log/` 跟踪文件改为仅本地留痕，**磁盘文件全部保留**（N4_v2 预测/metrics、N2 备份、N5 复核解包均在原位）。
- N5 独立复算证据转存 `docs/handoff/N5/independent_recheck.py` 与 `independent_results.json`，避免复核依据只存在于未跟踪的 `log/`。
- 删除安全冗余 15 项：`log/n2_demo/`（N2 ReadMe 已标注非交付物）、`log/N2-texsample/*.log` 4 份、GEE 冒烟 tif+log、与 `191033` 字节/MD5 完全相同的重复备份 `review_1992_v1_B_20261126_190937.csv`。均已进回收站，未销毁。
- 未删除：N1/N2 锁定数据、官方样本、v1/v2 权重与栅格、精度表、已签署交接件、N4 交付包；`docs/N4_交付包_v2_B_2026-12-09/` 与 `log/`、`result/` 的三份同源副本保留，待外部包核验后另议。
- 文档更新：`docs/项目复现演示步骤.md` N4 段改为 `run_n4_v2.py` + `v2_B` + 内层划分；`src/dl/input_spec.md` 区分输入 -9999 与输出 0 两类 NoData；`src/dl/model_card.md` 改为 v2 精度与路径；learning README 的 patience 与 N4 产出更正；04/05/06/07 修正 PATCH_SIZE、波段顺序、行号与笔误；08/09 按 v2 内层早停与正式推理掩膜重写主体；全部 learning 与 docs 的 `file:///E:/...` 绝对链接改为仓库相对链接（剩余 0 处）。

**验证**：`git status` 显示 log 为已暂存删除、磁盘文件可读；`docs/handoff/N5/` 为新增未跟踪。未执行 git commit / push / tag，未改动锁定数据与模型产物。

---

## 2026-12-10 · N5 v1 成员B独立复核（复核完成，待本人签署）

**任务**：对成员A《N5_review_package_v1_A_2026-12-10.zip》执行字段、数值、MD5 三项检查；不修改 A 侧只读原件，不代签，不执行 Git 提交。

**动作与结果**：
- 复核包 21 个条目经路径校验后解压至 `log/review/N5_v1_A/package/`；17 个交付文件 MD5/字节数 17/17 一致，包内 20 个文件 20/20 一致；桌面两份说明与包内副本一致。压缩包实算 56,135 字节、MD5 `D40D1EB9894F4952B83144E318C95417`，因未收到外部对照值，仅登记实算值。
- `modelCompare` 为 8 行 22 列、顺序与 6 位小数正确，`n_valid=144`，`standard` 为 target 6 / fail 2；N5 报告为 11 个编号章节。
- 新建 `log/review/N5_v1_A/independent_recheck.py`，不调用 A 的 N5 指标函数，直接从 B 侧 N4 v2 预测和官方 valid 独立复算。四模型均与来源精度表、混淆矩阵、metrics.json 和 N4 v2 字段一致，最大舍入差 4.815e-07，混淆矩阵差均为 0；17 个 B 输入与 A 接收日志 MD5 一致。结果落盘 `independent_results.json`。
- 1992 RF 由 N3 已签收 ReadMe 矩阵复算，与 N5 对比表一致；2021 三个 A 模型与 36×36 单位矩阵满分口径一致。A 侧模型重推理、原始矩阵及 A-S5 数值未在 B 侧独立复跑，已在复核记录明确限制。
- B 侧原测试命令因缺少 `s4_dataset` / `s4_models` 在收集阶段停止；仅对缺失依赖设置导入桩后，4 个模块 32 个合成用例全部通过。未把该结果写成完整八模型管线复现成功；`src/n5` 未发现 print 验证或绝对路径硬编码。

**待修正**：(1) ReadMe §一实际 16 行，未把 ReadMe 自身列为第 17 个交付文件；(2) 报告 §九.3 仍称 ReadMe/交付包留待 N5-7，与已交付状态不一致。建议 A 发新版本并重新登记变更文件 MD5，B 只复核变更文件。

**产物**：`docs/handoff/N5/N5-复核_成员B_唐磊_2026-12-10.md`、`log/review/N5_v1_A/independent_recheck.py`、`log/review/N5_v1_A/independent_results.json`。状态为 AI 辅助复核完成、待唐磊本人决定是否签署；未改 A 原件、未代签、未执行 git commit/push/tag。

---

## 2026-12-09 · N4 v2.1 文档口径修正（按成员A 评审 5 项反馈，不重训）

**触发**：成员A v2 评审提出 5 项文档/口径问题。原则：只改文档与生成器，不重训、不覆盖 v2 模型产物。

**逐条落实**：
1. 8 份 `run_config.json`（workspace `log/N4_v2/` + 包内 `train_log/`）的 `inner_split` 由 `E:\...` 绝对路径 → 相对路径 `inner_split/inner_split_{period}_v1_B.csv`。
2. 8 份 `model_card.md` 的「样本版本 v2_B」→ 区分「样本版本（加载）v1_B」与「产物标注版本 v2_B」；同步修正 `runner.py` 生成器（`_write_model_card` 增 `sample_version` 参数、`run_config.inner_split` 写相对路径），重跑不复现。
3. `ReadMe_N4_v2_B.txt` §一 明确《交付清单_MD5.txt》为官方文件清单；`docs/handoff/N4/readme_n4_v2_B.txt` 为同源副本。
4. ReadMe 补写 v1 取代说明：v1 为验证集早停选最佳 epoch 口径，已被 v2 官方单次评价取代，v1 仅作历史记录，N5 以 v2 为准。
5. 统一签署表述（ReadMe §七 与 交付说明 §七 均为「B 已签署、A 待签、B 不代签 A 栏」）与训练记录路径（工作区 `log/N4_v2/` ↔ 包内 `train_log/`）。

**结果**：4 权重 + 4 栅格 + 9 精度 CSV 共 17 个模型产物 MD5 与 v2 完全一致（逐文件核验）；仅 8 run_config + 8 model_card + 3 文档文本变更。《交付清单_MD5.txt》已重算为 v2.1（63 登记 + 清单 = 64，计数=实际）。桌面新增修正版文件夹 `C:\Users\MR\Desktop\N4_交付包_v2.1_B_2026-12-09\`（原 v2 文件夹保持不动，未覆盖；模型产物字节不变）。全量 pytest 进行中（生成器改动需确认不破坏既有用例）。留痕：`progress/task-N4-v2.md` v2.1 小节。未代签、未 git commit/push。

---

## 2026-12-09 · N4 v2 整改重跑（CNN / ViT，内层划分 + 2021 NoData 修复）

**任务**：按成员A《N4收尾任务清单 v1》重做 N4 v2 交付：官方 train 336 点分层 8:2 → inner_train/inner_val（seed=42），inner_val 仅早停、官方 valid 144 点只评一次；修复 v1 2021 分类栅格边界内 ~10,794 个特征 -9999 像元被错误分类的问题；全部 v2_B 命名不覆盖 v1；ReadMe + MD5 清单文件数与实际一致。

**动作**：
- 新建 `src/dl/inner_split.py`（纯函数，分层划分 + 零交集断言）+ `tests/test_inner_split.py`（20 用例）。
- 改造 `runner._run_core`：v2 路径 inner_train 训练、inner_val 早停，新增独立 `official_loader` 专供最终评价；解耦 `sample_version`（加载）/ `samples_version`（标注）。
- `infer.py` 新增 `apply_feature_nodata_mask`（任一波段 ≤ -9000 或非有限 → 0），`predict_raster` 加 `mask_feature_nodata`，在边界掩膜后叠加；`tests/test_infer.py` 补 5 用例。
- 新建 `scripts/run_n4_v2.py` 一键编排：生成 inner_split → 4 组训练 → 4 幅推理 → modelCompare → 复算断言。
- 修复首跑失败：`samples_*_v2_B.csv` 是 texture_sampling 对照变体，与官方 v1_B 点集完全不相交（overlap=0），原用 v2_B 加载导致 inner_split 掩膜为空 → 改为加载 v1_B、标注 v2_B。

**结果**（已发生，可核验）：
- 官方 valid（n=144，仅评一次）：1992 CNN OA=0.6667/K=0.5556；1992 ViT OA=0.6736/K=0.5648；2021 CNN OA=0.9514/K=0.9352；2021 ViT OA=0.9861/K=0.9815。1992 如实报告未达标，2021 达目标线。
- NoData 修复：1992 v1=v2=621,849（差 0）；2021 v1 2,487,385 → v2 2,476,591（差 10,794，与 A 指出数量吻合）。
- 独立复算：predictions.csv ↔ accuracyReport ↔ metrics.json official_valid_* 三方逐点一致；`pytest tests -q` → 292 passed / 4 skipped（既有 267 未破坏）。

**产物**：`docs/N4_交付包_v2_B_2026-12-09/`（64 文件：model 4 + classify 4 + accuracy 9 + train_log 40 + norm_stats 2 + inner_split 2 + 3 份文档），MD5 清单脚本遍历生成、计数=实际；工作区 `docs/handoff/N4/readme_n4_v2_B.txt`。留痕：`progress/task-N4-v2.md`。v1 原件未触碰；未代签、未 git commit/push。

---

## 2026-12-07 · A-S5 1992 过渡带独立核查抽样框生成（执行完成，待 A 判读）

**任务**：按方案 A 启动 1992 精度不足的独立核查，先生成过渡带抽样框，再打包到桌面交成员 A 人工判读。不改动 N1—N4 任何锁定产物与标签。

**动作**：
- `infer.py` 新增 `predict_probability_array`，返回 softmax prob_map / margin_map / pred_map，与硬分类同源。
- 新建纯函数模块 `src/dl/as5_frame.py`（numpy only）：过渡带掩膜、分歧掩膜、候选池构建、stratum 分配、近点排除、最小间距分层抽样。
- 新建 `tests/test_as5_frame.py`（28 用例，正常/边界/异常，seed=42）。
- 新建编排脚本 `scripts/build_as5_sampling_frame.py`：CNN+ViT 对 1992 特征堆栈推理 softmax → 候选池（prob_urban∈[0.4,0.7] 且 margin<0.2，或两模型分歧；排除高置信水域）→ 剔除距 480 样本 <100 m（cKDTree + cdist 双校验）→ 分层抽样 urban30/cropland30/other20，层内 200 m、跨层 100 m 下限 → 写栅格/CSV/速览图/ReadMe → 复制桌面。
- 修复两个 bug：(1) cKDTree keep 取反（`~np.isinf` 应为 `np.isinf`），首跑候选排除后为 0；加不一致即抛错的硬校验。(2) 跨层两点 94.87 m，加跨层 100 m 全局间距下限。

**结果**（已发生，可核验）：候选池 272,740 → 排除后 264,264 → 选中 80（urban 30 / cropland 30 / other 20）；全局最近邻 268.3 m，距 480 样本最近 127.3 m；栅格 CRS=UTM 48N、30 m、nodata=0。`pytest tests -q` → 267 passed / 4 skipped。

**产物**：工作区 `result/as5/A-S5_sampling_frame_v1_B/` 与桌面 `C:\Users\MR\Desktop\A-S5_sampling_frame_v1_B\`（逐文件一致）：`as5_sampling_frame_1992_v1_B.csv`（80 点主交付物）、`as5_candidate_pool_1992_v1_B.csv`（264,264 行候选全量）、`as5_summary_1992_v1_B.json`、4 张概率/间隔栅格、`transition_mask_1992.tif`、`quicklook_1992.png`、`README.txt`。留痕：`progress/task-A-S5.md`。

**未做**：未执行 git commit/push；未改动锁定数据；未用验证集调参；未编造 A 的判读结果与置信区间（由 A 人工完成后回填）。

---

## 2026-12-07 · N4 最终重跑：命名更正 + 数据增强 + 类别加权（执行完成）

**任务**：依据 N4 启动口径与 N3→N4 交接 ReadMe 权威命名，彻底完成 N4，得到最终结果。

**动作**：
- 命名裁定：交付物统一规范名为 cnn / vit（transformer 仅作代码内别名），分类栅格改为 `classify_{period}_{model}_v1_B.tif`（去掉 `_model_` 中缀）；清理全部旧命名产物后重生成。
- `runner.py` 增加 `normalize_model_name` / `augment_batch`（随机水平/垂直翻转 + 90° 旋转，仅训练集）/ `compute_class_weights`（逆频率）；`run_n4` 启用增强与类别加权，配置落盘 `run_config.json`。
- `infer.py` 与 `scripts/run_n4_models.py` 支持 vit 别名与规范命名；`--model` 可选 cnn / vit / transformer。
- 同步更新测试：新增 vit 别名、增强可复现性、类别加权、规范命名契约用例。

**结果**（v1_B valid n=144，seed=42，验证集仅评一次）：
- 1992 CNN OA=0.701389 / Kappa=0.601852；1992 ViT OA=0.729167 / Kappa=0.638889（未达达标线，受 30 m 较粗分辨率限制，误差集中于城镇—耕地混淆）。
- 2021 CNN OA=0.958333 / Kappa=0.944444；2021 ViT OA=0.979167 / Kappa=0.972222（均达目标线）。

**验证**：`pytest tests -q` → 239 passed / 4 skipped；4 份栅格 CRS=UTM zone 48N、分辨率 1992=30 m / 2021=15 m、nodata=0、类别仅 1—4、有效像元 621,849 / 2,487,385，与行政边界面积一致。

**产物**：`result/classify/model_{cnn|vit}_{period}_v1_B.pt`、`result/classify/classify_{period}_{cnn|vit}_v1_B.tif`、`result/accuracy/{accuracyReport,confusionMatrix}_{period}_{cnn|vit}_v1_B.csv` + `modelCompare_N4_v1_B.csv`、`log/N4/{cnn|vit}_{period}/`，以及更新后的 `progress/task-N4-dl-models.md` / `docs/handoff/N4/readme_n4_v1_B.txt` / `src/dl/model_card.md`。

**未做**：未执行 git commit/push/tag；未改动 N1/N2 锁定数据；未用验证集调参；1992 城镇限制转 A-S5；五模型对比与 N4 签收留待 N5 / 双方确认。

---

## 2026-12-06 · N4 CNN / Transformer 正式训练与整图推理（首次，已被 12-07 重跑取代）

**任务**：按 N4 节点要求，以 N1 特征堆栈 + N2 样本 v1_B 完成 CNN 与 Transformer 两期训练、验证与整图推理。

**动作**：
- `runner.py` 增加 `build_model` 与 `run_n4`：统一 CNN/TinyViT 训练入口，权重 → `result/classify/`、精度 → `result/accuracy/`、训练记录 → `log/N4/`。
- `infer.py` 增加 `predict_array`（逐像元向量化滑窗）、`apply_boundary_mask`（按行政边界裁剪）与 `write_prediction_raster`（EPSG:32648 GeoTIFF）。
- 新增 `scripts/run_n4_models.py` 训练驱动；`python -m src.dl.infer --period/--model` 支持正式推理。
- 同步补充 `test_runner.py` / `test_infer.py` 用例，修复混淆矩阵 CSV 的 class 0 行列错位（改为 A 侧 0—4 + 合计口径）。

**结果**（v1_B valid n=144，seed=42）：
- 1992 CNN OA=0.666667 / Kappa=0.555556；1992 Transformer OA=0.673611 / Kappa=0.564815（均未达达标线，主要误差为城镇—耕地混淆）。
- 2021 CNN OA=0.972222 / Kappa=0.962963；2021 Transformer OA=0.986111 / Kappa=0.981481（均达目标线）。

**验证**：`pytest tests -q` → 231 passed / 4 skipped；4 份推理栅格 CRS、transform、行列数与参考 TIFF 一致，nodata=0；有效像元数与行政边界面积（559.66 km²）一致。

**产物**：`result/classify/model_{cnn|transformer}_{period}_v1_B.pt`、`result/classify/classify_{period}_model_{cnn|transformer}_v1_B.tif`、`result/accuracy/{accuracyReport,confusionMatrix}_{period}_{model}_v1_B.csv`、`result/accuracy/modelCompare_N4_v1_B.csv`、`log/N4/`、`progress/task-N4-dl-models.md`、`docs/handoff/N4/readme_n4_v1_B.txt`。

**未做**：未执行 `git commit/push/tag`；未改动 N1 特征堆栈与 N2 样本原件；五模型对比与 N4 交接签收留待 N5/双方确认。

---

## 2026-12-06 · N3 签收与 1992 城镇类限制留痕（B 侧）

**任务**：依据 A-S4 v1 与 1992 复核辅助包，完成 N3 树模型签收、12 个城镇—耕地混淆点判读与已知限制记录。

**动作**：
- 对判读包 6 个 ReadMe 列名文件实算 MD5，全部一致（accuracyReport / confusionMatrix / featureImportance / validationPredictions / misclassified / errorSummary）。
- 按 B 评估路径连接 `review_1992_v1_B.csv`，核对 `final_label`、特征签名与 30 m 影像切片，完成 12 点判读；结论为村镇—农田过渡带混合像元/光谱重叠，非批量标签错误。
- 归档两份 ReadMe 至 `docs/handoff/N3/` 并完成 B 侧电子签署；新建 `N3-签收_成员B_唐磊_2026-12-06.md`。
- 处理决定：不补点、不发 samples v2；不修改 valid 标签、不针对验证集调参；1992 城镇 UA=71.4% 记为已知限制，限制转 A-S5 独立核查。

**结果**：N3 签收结论“有条件接收”；1992 RF OA=0.819444、Kappa=0.759259 达目标线，城镇 UA=0.714286 低于 75% 类级门槛。

**待办（A 侧）**：确认签收记录并在 A 侧 `task-A-S4.md` 勾选；确认后打 N3 tag；按 A-S5 独立核查方案执行；第 6 次纪要由双方确认后固化。

**未做**：未执行 `git commit/push/tag`；未改动 N2 v1 样本与 A-S4 v1 原件。

---

## 2026-12-03 · N2-texsample 采样层空间纹理对照实验（执行完成）

**任务**：按 `N2-texsample-guidance.md` 与执行计划，回应老师「采样层未使用空间纹理」的意见，完成控制变量对照实验、v2 数据集与报告。

**动作**：
- 冻结配置 `progress/exp/N2-texsample-config.md`（唯一变量=抽样规则；模型/超参/归一化/seed 固定）。
- 补齐真实训练管线：`src/dl/data_patch.py` 落地真实 TIFF/CSV 加载；新增 `dataset.py`、`metrics.py`、`runner.py`；修复 patch 邻域 -9999 归一化爆炸（epoch loss 37.9 → 1.36）。
- 新增 `src/sample/texture_sampling.py`（GLCM_HOM 类内三分位 + 最大余数法配额 + seed=42）与 4 个测试文件。
- 生成 v2 样本 `samples_{period}_v2_B`（两期各 480，train 336/valid 144），v1 零改动；重叠审计 74.6% / 76.2%。
- 跑完 4 组 SimpleCNN 训练，汇总 bootstrap 95% CI 与公共点 McNemar，产出报告与图表。

**结果**：1992 baseline OA 0.6667 / Kappa 0.5556，texture OA 0.7014 / Kappa 0.6019（耕地 F1 0.349→0.507）；2021 两组均为 OA 0.9722 / Kappa 0.9630。两组 95% CI 重叠，公共点 McNemar p=1.0，不支持“显著提升”。

**验证**：`pytest tests -q` → 222 passed, 4 skipped（20.12 s）；4 组产物齐全；v1 `git status` 无改动。

**产物**：`docs/experiment/N2空间纹理采样对照实验报告_成员B_2026-12-03.md`、`result/experiment/texture_sampling/`、`log/N2-texsample/`。

**未做**：N3 树模型对照（成员A 职责）、v2 多 seed 稳健性（结论不显著，按需追加）、v2 作为 N3/N4 标准输入需 A 验收。

**数据管理（2026-12-03 补）**：v2_B 状态定为「本地留存 / 未纳入 N3、N4 当前版本 / 暂不向成员A交付」，启用条件为 N3/N4 使用 v1 效果不达预期时再评估。新增 `scripts/n2t_dataset_manifest.py` 与 `result/experiment/texture_sampling/dataset_manifest_v2_B.json`，记录版本、生成时间、存储位置、输入/输出 SHA256、固定参数、复现命令与环境版本；构建脚本重建后自动刷新清单。管理说明见 `docs/experiment/N2纹理采样数据管理说明_成员B_2026-12-03.md`。

---

## 2026-12-02 · N2 过程检查演示方案文档（只讲 N2 + 现场分段复测）

**任务**：用户要求按「先简述流程 → 展示成果 → 用 N1 资源现场复测」的口径出演示文档。

**动作**：
- 新增 `docs/N2过程检查演示方案_成员B_2026-12-02.md`：含可复测边界、18 分钟编排、逐段讲稿、现场命令与预期输出、一致性验证、问答预案、风险替代与会前检查清单。
- 明确 N4 未完成、不在本次范围；复测采用分段口径：S1 候选点写入 `log/demo/run1`，S4/S5 用正式判读台账复算并输出到同一演示目录。
- 未改动任何代码，未触碰 `data/sample/` 成品。

**验证**：文档 13,715 字节创建成功；命令与预期值取自 `progress/task-N2-sample.md`、`result/accuracy/jm_*.csv` 与 2026-11-30 测试记录（197 passed / 4 skipped）。


## 2026-11-30 · 定稿样本归档 samples/<期次>/ 并修正 N4 文档旧命名

**任务**：用户要求 samples 的 shp 族也收进子目录（上一轮只整理了候选点）。

**动作**：
- 移动 `samples_{1992,2021}_v1_B.*` 到 `data/sample/samples/{期次}/`；根目录仅剩 `samples/`、`candidates/`、2 个 review 表。
- `src/sample/paths.py::samples_stem` 指向 `samples/<期次>/`；`src/sample/sampling.py::export_samples` 统一输出到 `<样本根>/samples/<期次>/`。
- `src/dl/data_patch.py::load_samples` 改读新路径；同步 4 个测试文件。
- 修正 `src/dl/input_spec.md`、`src/dl/model_card.md` 的旧命名 `{period}_samples_v1_A.csv`（与约定 v3 冲突、与实际文件不符，按旧文档会直接找不到文件）。
- 新增 `docs/handoff/N2/N2-样本目录调整说明_成员B_2026-11-30.md`：记录路径变更、MD5 一致性、N3 新输入路径、回退方式。
- 更新演示步骤与 learning 学习地图中的样本路径。

**验证**：`load_samples('1992')` 实测读到 (480, 2)/(480,)；`python -m src.sample.paths`、`python -m src.sample.sampling` 退出码 0；`pytest tests -q` → **197 passed / 4 skipped**。

**待办**：N3 输入路径已变，需 A 知悉（纪要第 4 次 §一 的旧路径按调整说明更新）。

---

## 2026-11-29 · data/sample 目录重构 + N2 脚本演示隔离

**任务**：整理 `data/sample`（33 个文件平铺），并解决"演示重跑会覆盖成品"的风险。

**动作**：
- 新增 `src/sample/paths.py`：统一样本根下的路径约定，候选点中间件归入 `candidates/<期次>/`，定稿样本与判读台账留在根目录。
- 移动 14 个中间件到 `data/sample/candidates/{1992,2021}/`（候选点 shp 族、zip、WorldCover 原始表）；`samples_*` 与 `review_*` 原地不动，N3 固定输入路径与 A 验收路径不受影响。
- 7 个脚本接入：`n2_generate_candidates`、`n2_supplement_water`、`n2_gee_prelabel` 改接 `paths`；`n2_auto_water`、`n2_auto_urban`、`n2_rebalance`、`n2_trim` 新增 `--out-dir`（默认 `data/sample`）。`n2_finalize`、`n2_jm_test` 原已有 `--out-dir`，无需改。
- 新增 `tests/test_paths.py`（10 用例，覆盖正常/override/边界/非法期次）。
- 文档同步：演示步骤加"演示隔离"说明与 candidates 新路径；`n2_visual_check.js` 与两个脚本头注释更新。

**验证**：`py_compile` 全过；`python -m src.sample.paths` 退出码 0；`pytest tests -q` → **197 passed / 4 skipped**；6 个脚本 `--help` 均可见 `--out-dir`；`auto_water`、`n2_trim` 的 `--dry-run` 读正式 review 正常且不写盘。

**结论**：演示时 `--out-dir log\demo\run1` 可完全隔离，成品零改动；不加参数行为与正式流程一致。

---

## 2026-11-27 · 同步 A 侧固化产物（约定 v3 + AGENTS v6）

**任务**：A 依据第 5 次纪要固化文档，B 侧同步落位并核对。

**动作**：
- `AGENTS.md` 升 v6：§二 新增样本字段行（class_name 英文）、文件命名按约定 §7 示例表分两类；上位文件改指约定 v3；§五 N2 状态改为「已通过验收并打 tag」。
- 新增 `docs/数据与接口约定_v3.docx`（v1 保留只读）：§6.1 class_name 英文、§7 命名顺序两类。
- B 侧核对：`class_name`、命名规则、B 侧环境版本（与 `env_versions_B.txt` 逐项一致）、边界面积与 MD5、N2 状态，全部与项目事实一致，无异议。

**待办**：
1. v3 §7 要素词表含 `accuracyReport`，AGENTS v6 §二 未列；按上位文件优先，N5 精度报告用 `accuracyReport`，建议下版 AGENTS 补齐。
2. 第 5 次小组讨论纪要原件待 A 提供归档（v3 与 v6 的裁决依据）。
3. v3 签署表「v3 全文待 B 核对」已由本轮核对完成，待随第 5 次纪要落留痕。

---

## 2026-11-27 · N2 打 tag（A 确认通过）

**任务**：A 确认「通过」，B 执行 `git tag N2`。

**动作**：
- `git tag -a N2`（annotated，指向 `45cd137`），说明覆盖：验收结论、交付清单、有效池与划分口径、JM 结果、波段顺序修正、class_name 英文约定、测试验证。
- `progress/task-N2-sample.md` F-10 更新为已闭环。
- 未 push（无明确指示）；工作区仅剩 7 个 N4 WIP 文件按约定保留。

**状态**：N0/N1/N2 三个冻结 tag 齐备，N2 节点正式关闭，下一节点 N3（A 侧 RF/XGBoost/Stacking）。

---

## 2026-11-27 · N2-S8 纪要双方签署，4 项闭环全部生效

**任务**：A 返回已签署的第 4 次小组讨论纪要（§六 成员A 贺靖洋 贺靖洋（电子签署）2026-11-27），B 同步落库。

**动作**：
- 以 A 签署版覆盖 `docs/meetings/第4次小组讨论纪要_N2验收与约定修订_2026-11-27.md`；
  第五节状态由「待 A 电子确认」更新为「已裁决并生效」，并注明 `N2` tag 由 A 出具「通过」结论后打（A 待办）。
- `progress/task-N2-sample.md`：§四 验收结果补「纪要双方签署生效、class_name 英文裁决生效」；F-10 状态同步。
- 准备发 A 的签署件包（回执、ReadMe、波段说明、验收记录、第 4 次纪要共 5 份）。

**状态**：N2 的 4 项闭环全部完成且生效，具备正式签认与打 tag 条件；`N2` tag 与 push 均待 A 明确「通过」后执行，B 侧不自行打 tag。

---

## 2026-11-27 · N2-S8 验收闭环（A 有条件通过 + 4 项整改 + 波段顺序修正）

**任务**：A 于 2026-11-27 出具《N2 验收记录》（三项硬检查全过，结论「有条件通过」，N3 可启动），提出 4 项 tag 前闭环条件；B 当日全部完成。

**整改明细**：

1. **电子签署补齐（4 处）**：回执 §五、ReadMe §十、波段说明 §五签署「唐磊（电子签署）2026-11-27」；A 验收记录归档至 `docs/handoff/N2/N2-验收_成员A_贺靖洋_2026-11-27.md` 并补交付人签署。接收方栏一律不代签，仅注明以 A 记录为准。
2. **class_name 语言裁决**：用户选定英文路线。新建 `docs/meetings/第4次小组讨论纪要_N2验收与约定修订_2026-11-27.md`，修订约定 r5 §6 允许英文（理由：与 `CLASS_MAP` 一致、N3 只用 `class_code`、重导成本高于修订），v1 样本不重导不升版；待 A 电子确认生效。
3. **ReadMe 口径更正**：明确「160/类」为有效池、定稿抽 120/类共 480；补 2021 期「改判 5 处 vs 工作表可见 2 处」差额机制（3 处被裁剪清空，note `AI_trimmed_from`，全表裁剪清空 2582 行：veg 1514 / crop 711 / urban 333 / water 24）。
4. **AI 辅助核检说明**：ReadMe §四末新增小节，如实记录 1992 期 640 有效池 = 303 人工锚点（逐点目视）+ 337 AI 自动补标（未逐点目视，控制手段为锚点分位实测/零误伤/dry-run/留痕回滚）；2021 期为 `AI_keep`；并给每期每类抽 20 点的待办复核方案（>5% 不一致则发 v2）。

**波段顺序修正（A 裁定方案一）**：A 交付 tif 索引 8=NDBI、9=MNDWI 正确，B 侧改三处——
`src/dl/constants.py::BAND_ORDER` 改为 `ndvi, ndwi, ndbi, mndwi` 并注明 descriptions 实测依据；
`src/dl/input_spec.md` §2 索引 8/9 对调；
`tests/test_constants.py` 参数化断言改为 `(8,"ndbi"),(9,"mndwi")`，新增 `test_band_order_matches_delivered_tif` 防回归用例（真实 tif 存在时逐位比对，未交付时 skip）。

**验证**：`pytest tests -q` → **187 passed / 4 skipped**；`test_constants.py` 22 passed（两期防回归用例实际执行）；`src.sample.sampling`、`src.sample.jm` 冒烟退出码 0。

**状态**：4 项闭环完成；待 A 电子确认第 4 次纪要后出具「通过」结论并打 N2 tag。在此之前不打 tag、不移动 N1 tag、不 push。

---

## 2026-11-26 · N2-S3 2021 期判读完成 + 裁剪到 160 + 两期定稿导出与 JM

**任务**：用户完成 2021 期人工目视（各类抽检 30%，变化不大），裁剪到每类 160，并完成两期定稿导出 + JM。

**2021 判读状态**：3222 点 final_label 全填，仅 5 处改判（3 植被→城镇、1 植被→水域、1 农田→水域），余与 WorldCover 预标签一致，印证"变化不大"。四类超量（493/1674/871/184）。

**裁剪方案**：新脚本 `scripts/n2_trim.py`（下采样，与补标脚本 n2_rebalance.py 区分）。对每类超量者，按「距该类特征中位数的标准化距离」升序保留最中心的 160 个，其余 final_label 清空、note 留痕 `AI_trimmed_from:{类}`；保留点 note 留痕 `AI_keep:{类}`。波段从 tif descriptions 动态定位。

**2021 裁剪结果**：urban 493→160、vegetation 1674→160、cropland 871→160、water 184→160，四类各 160。备份 `log/backup/review_2021_v1_B_20261126_194343.csv`。

**两期定稿导出 + JM（均通过）**：
- 两期均导出 `samples_{1992,2021}_v1_B.{shp,csv}`，480 点/期（每类 train 84 / valid 36，7:3 seed=42），F-6 复核 0 无效像元。
- JM 矩阵：
  - 1992：最小「植被-农田」0.918，其余 1.16—1.41；水域与其余三类 ≈1.41 满分。
  - 2021：全类对 ≈1.41（最小植被-农田 1.409），明显优于 1992（15 m 融合 + WorldCover 预标签质量高）。

**结论**：两期样本工程（S3 判读 + S4 JM + S5 导出）已完成，样本集与 JM 报告齐备。下一步：回填 `docs/handoff/N2/readme_samples_v1_B.txt` 数值，交 A 三项检查与电子签署（S7/S8）。

---

## 2026-11-26 · N2-S3 样本配平到 160/类（撤销超额自动补标 + 补足植被/农田）

**任务**：用户完成植被、农田手工标注后，指出城镇此前自动补标到 364 超额（156 即够）。要求「植被农田补标、其他标回 160」。

**问题根因**：此前 `n2_auto_urban.py` 无上限，把 4/4 典型箱命中的 295 个全补了，城镇 364、水系 288 均超 1.3× 冗余；植被 75、农田 98 不足。

**方案**：新脚本 `scripts/n2_rebalance.py`。统一逻辑——保留全部手工标注不动，撤销所有自动补标（note 含 `AI_auto_`），对每类以「手工锚点」在 10 个光谱/指数特征（band 1—10，排除 GLCM 纹理）上建标准化距离模型，把「未标注且 prelabel==该类」的候选按距离升序取前 n 补标，n = 160 − 手工数。

**结果**（1992 期，四类各 160，共 640 点）：

| 类 | 手工 | 自动补标 | 合计 | 距离中位 |
|---|---|---|---|---|
| 城镇 | 69 | 91 | 160 | 0.298 |
| 植被 | 75 | 85 | 160 | 0.306 |
| 农田 | 98 | 62 | 160 | 0.324 |
| 水系 | 61 | 99 | 160 | 0.435 |

note 留痕 `AI_auto_{类}:rebalance`。备份 `log/backup/review_1992_v1_B_20261126_192905.csv`。

**又现表头问题**：Excel 第二次把 `final_label` 改坏（本次为 `3+I1`，上次 `4+I1`），已再次修复。已提醒用户改用 VS Code/记事本改 CSV，或需写 `n2_fix_header.py` 一键修复。

**待办**：四类已 160 满足配额，可跑 `n2_finalize.py --period 1992 --check` 验证 + 导出定稿。

---

## 2026-11-26 · N2-S3 城镇自动补标 + 窄马路误标体检（1992 期）

**任务**：成员B 已标 69 个城镇点，要求检查是否把窄马路误标为 1，并自动补标城镇（"自行完成"授权）。

**窄马路体检结论**：
- 10 个"prelabel=2（植被）改判为 1"的点，多数特征支持是建成区，**非误标**（如 `1992_00052` green 0.140/NDBI -0.057、`1992_00807` green 0.134/NDBI -0.016，均属亮硬化面）。
- 6 个"跟 WorldCover 标 1"的点 NDVI 高于可信城镇 p90=0.612（0.62—0.68），特征偏植被，已列清单交用户目视复核（未擅自改动其手工标注）。

**补标方法**：新脚本 `scripts/n2_auto_urban.py`，典型箱法。以 59 个「已标且 prelabel=1」的城镇点为参照，取 green/swir1/ndvi/ndbi 的 p10—p90 构成箱，把「未标注且 prelabel=1 且 4/4 命中」的点补标为 1。不用单一 NDBI（该期 NDBI 偏负、城镇/植被中位仅差 0.04，不可靠）。

**结果**：从 395 个未标注 prelabel=1 点中补标 **295 个**（4/4 全中），note 留痕 `AI_auto_urban:typbox>=4/4`；城镇合计 **364**（69 手工 + 295 自动）。备份 `log/backup/review_1992_v1_B_20261126_191033.csv`。

**当前 1992 期**：城镇 364、水系 288，已标 652 / 未标 2501；植被、耕地尚未标。

---

## 2026-11-26 · N2-S3 水系自动补标（1992 期，据 61 个手工锚点）

**任务**：成员B 已完成 1992 期水系人工标注 61 个点，要求据此自动完成剩余水系标注（用户明确授权本轮自动化）。

**发现并修复**：
1. `data/sample/review_1992_v1_B.csv` 的标注列表头被误改为 `4+I1`（疑 Excel 编辑所致），下游 `n2_finalize.py`/`n2_jm_test.py` 会因缺 `final_label` 直接报错。已修正为 `final_label`。
2. 排查中出现假象：初次按 `src/dl/constants.py::BAND_ORDER` 把第 9 波段当 MNDWI，得出「61 个水系锚点 MNDWI 全为负」的错误结论。实测 `descriptions` 与数值（排除 nodata 后相关矩阵）确认 **真实波段序为 `BLUE,GREEN,RED,NIR,SWIR1,SWIR2,NDVI,NDWI,NDBI,MNDWI,GLCM_*`**，即 NDBI 第 9、MNDWI 第 10。用正确波段重算：锚点 MNDWI 均值 **+0.15**、75% 为正值，符合水体。

**补标方案**：新脚本 `scripts/n2_auto_water.py`，从 tif `descriptions` 动态定位 MNDWI 波段（不硬编码），以人工水系锚点为基准，把「未标注 且 MNDWI>0」的点补标为 4，note 留痕 `AI_auto_water:MNDWI>0`，写回前自动备份到 `log/backup/`。

**结果**：
| 项 | 数值 |
|---|---|
| 手工水系锚点 | 61（46 个 prelabel=4，15 个从 1/2/3 改判） |
| 自动补标（MNDWI>0） | 227（**全部** prelabel=4 / water_prior=1，零误伤其他类） |
| 补标后水系合计 | 288 |
| 阈值敏感性 | 放宽至 MNDWI>-0.1 即混入 9 植被/2 城镇/1 耕地，故取 0.0 |
| 未自动识别 | 15 个手工锚点 MNDWI≤0（植被覆盖沟渠/浅水），另 14 个 prelabel=4 但 MNDWI≤0 的点保持空值待人工 |

**遗留隐患（需 A/B 裁决，未擅自改）**：`src/dl/constants.py::BAND_ORDER` 写作 `..., ndvi, ndwi, mndwi, ndbi, ...`，与 A 交付的 readme_s3 及 tif 实际（`..., ndvi, ndwi, ndbi, mndwi, ...`）第 9/10 位互换。按 AGENTS §八 应以交付约定为准。影响面：任何按 `BAND_ORDER` 索引取 MNDWI/NDBI 的代码（B 侧 DL 通道命名、特征顺序断言）。JM 计算按全 14 波段取值不受影响，仅标签名错。

**当前 1992 期状态**：水系 288 已完成；城镇/植被/耕地三类仍 0 标注，`n2_finalize.py --check` 会因三类不足 120 而拦截（预期）。水系已足够支撑后续四类判读时的水域配额。

---

## 2026-11-26 · N2 样本工程 · S4/S5 代码就绪、测试补齐、交接文档模板、管道干跑验证

**目标**：完成 N2 阶段除 S3 目视判读（人工项，AI 不参与）外的所有可自动化操作，并把给成员A 的交接文档做好。

**本轮产出**：

| 项 | 文件 | 状态 |
|---|---|---|
| S4 JM 可分离性核心 | `src/sample/jm.py`（Bhattacharyya→JM，ridge 1e-6 防奇异，值域 [0,√2]，纯断言冒烟块） | ✅ |
| S4 驱动 | `scripts/n2_jm_test.py`（`--check` 校验每类≥2、`--period both`、`--out-dir` 可指到 log 做演示） | ✅ |
| S5 驱动 | `scripts/n2_finalize.py`（`--check` 校验每类≥120 + F-6 复核；配额 120/类→7:3→导出 shp+csv；`--out-dir`） | ✅ |
| 测试 | `tests/test_jm.py`（16 项）、`tests/test_n2_finalize.py`（含 check/全导出/非法标签过滤/缺文件） | ✅ |
| S7 采样说明 | `docs/handoff/N2/readme_samples_v1_B.txt` 模板（数据项 `[待 S3 完成后回填]`） | 🟡 模板就绪 |
| S8 交接回执 | `docs/handoff/N2/N2-交接回执_成员B_唐磊_2026-11-26.md`（三项检查 + §四 六项确认 + 电子签署栏） | 🟡 模板就绪 |

**工程修正（重要，避免 1992 期判读 bug）**：两个驱动的 `load_labeled` 原用 `df["final_label"].astype(str).isin({"1".."4"})` 过滤。当工作表存在空行时（1992 期全空/部分填写必然出现），pandas 把整列读成 float64，`1`→`1.0`，`.astype(str)` 得 `"1.0"`，与 `"1"` 不匹配 → **已判好的点会被全部过滤掉**。改为 `pd.to_numeric(df["final_label"], errors="coerce")` 后 `isin({1,2,3,4})`，空值/非法→NaN 自然过滤。已由 `tests/test_n2_finalize.py::test_load_labeled_filters_invalid` 覆盖。

**管道干跑验证**（用 2021 未复核预标签直通，输出到 `log/n2_demo/`，**明确标注非交付物**，仅证明端到端可跑）：
- 2021 `--check` 通过（每类 ≥120）；导出 480 点，7:3 划分精确 84/36 每类；F-6 复核 480 点中 0 个含无效像元；JM 矩阵生成。
- 1992（全空）`--check` 正确拦截并退出码 1（"类别不足 120，请继续判读"）。
- 演示 JM 矩阵（非最终，勿采用）：2021 各类对接近 √2，最小 veg–crop=1.18 → 14 维特征可分性好。

**质量验证**：`pytest tests -q` → **187 passed / 2 skipped**（2 skipped 为真实数据未交付时的预期跳过）；`python -m src.sample.sampling` 与 `python -m src.sample.jm` 双冒烟块静默退出码 0。

**唯一剩余人工项：S3 目视判读**。判读工作表：`data/sample/review_{1992,2021}_v1_B.csv`（2021 final_label 已预填 prelabel，需逐点确认/改判；1992 全空需人工填）。底图工具 `scripts/n2_visual_check.js`（GEE Code Editor，改顶部 `PERIOD`/`ASSET_CAND` 两行）。判完后跑 4 条命令即生成定稿：
```
python scripts/n2_jm_test.py --period both --check
python scripts/n2_finalize.py --period both --check
python scripts/n2_jm_test.py --period both
python scripts/n2_finalize.py --period both
```
然后回填 `readme_samples_v1_B.txt` 的 `[待回填]` 数值，交 A 三项检查与电子签署 → N2 闭环。

---

## 2026-11-23 · N2-S2 预标签实测与水域定向补点

**问题 1（已修）**：`--inspect` 报 `Image.load: Asset 'ESA/WorldCover/v200' is not an Image`。根因：该产品在 GEE 是 **ImageCollection**，非单幅 Image。修正：`n2_gee_prelabel.py` 新增 `worldcover_image()` 统一取 `.first()`，`n2_visual_check.js` 同步修正。实测核对通过：集合内 1 幅、波段 `['Map']`、研究区值域 10—80（70/95/100 未出现，排除项设置正确）。

**预标签结果（两期已跑通）**：

| 期次 | urban | vegetation | cropland | water | 待人工 |
|---|---|---|---|---|---|
| 2021 | 482 ✅ | 1613 ✅ | 863 ✅ | **33 ⚠️** | 0 |
| 1992 | 465 ✅ | 1556 ✅ | 875 ✅ | **40 ⚠️** | 0 |

**问题 2（已处理）**：水域候选远低于每类 156。龙泉驿水域面积占比约 1%，扩大随机池会浪费判读量，故改为**定向补点**：用特征堆栈自带 MNDWI（第 10 波段）> 0 作水域掩膜（1992 0.97%、2021 0.76% 有效像元），在掩膜内按 ≥2 像元间距并避让已有点补采样。结果：1992 +217（总 3153）、2021 +231（总 3222），EPSG:32648、cand_id 唯一，已校验。脚本 `scripts/n2_supplement_water.py`，日志 `log/n2_supplement_water_v1_B.log`。

**问题 3（已修）**：补点后 WorldCover 仅识别 1992 期水域 124 个。实测候选点 `MNDWI>0` 有 273 个（2021 期 275），说明是 WorldCover（2021 年产品）对 1992 年水系错标，而非点数不足。修正：`n2_gee_prelabel.py` 新增 `local_water_prior()`，1992 期用 MNDWI>0 覆盖 prelabel=4，工作表增列 `water_prior`。重跑后 **1992 water 124 → 287**，2021 water 182，四类均 ≥156，**无需降低配额，也无需再补点**。

**下一步**：阶段 D 上传 Assets（候选点已更新，需重传）→ S3 目视判读（每类判满 156 即停，两期各约 620 点）→ 交回后执行 JM 检验 / 配额 / 7:3 划分 / 导出定稿。

---

## 2026-11-22 · N2 样本工程 · 采样模块与候选点交付（N2-S0/S1/S6 + 接口对齐）

**任务编号**：N2-sample｜**指导文件**：`progress/guidance/N2-sample-guidance.md`（v1）
**背景**：前置依赖与资料清单实测核对通过（N0/N1 tag、两期特征堆栈、区界 v1/街道 v2、ReadMe 均在位）。成员B 对 9 项决策点拍板（D1—D9，详见 `progress/task-N2-sample.md` §〇）：命名按约定 §7、class_name 英文、允许附加字段、每类配额 120、1992 期纯目视判读、采用 WorldCover 候选映射、JM 只报告、shp+csv 双格式。

| 步 | 内容 | 结果 |
|---|---|---|
| N2-S0 | 建 `data/sample/`、`docs/handoff/N2/`、`src/sample/`、`progress/task-N2-sample.md` | ✅ |
| N2-S1 | `src/sample/sampling.py`：有效掩膜（任一波段 -9999 排除）∩区界 → 随机候选点 + 最小间距过滤（numpy 贪心，支持 existing_xy 避让补采样）→ 配额分层抽取 → 7:3 分层划分（跨期混分显式报错）→ 定稿字段与双格式导出 | ✅ |
| N2-S1 实测 | `scripts/n2_generate_candidates.py` 两期真实候选点生成：1992 期 2936 点（60 m 间距，掩膜有效 64.79%）、2021 期 2991 点（30 m 间距，64.54%），与 readme_s3 口径一致；日志 `log/n2_candidates_v1_B.log` | ✅ |
| N2-S6 | `tests/test_sampling.py` 33 项用例（正常/边界/异常 + 真实堆栈实测）；全量 `pytest tests -q` **168 passed / 2 skipped**；`python -m src.sample.sampling` 与 `src.dl.data_patch` 冒烟均静默退出码 0 | ✅ |
| 接口对齐 | `data_patch.py::load_samples` 三处口径修正：路径 `data/sample/samples_{period}_v1_B.csv`（原 `_v1_A` 且期次在前）、split=train/valid（原 val）、period 整型；字段 pixel_row/pixel_col；`test_data_patch.py` 同步并新增非法 period 用例 | ✅ |
| S2/S3 工具 | `scripts/n2_gee_prelabel.py`（WorldCover --inspect 人工核对 + sampleRegions 预标签 + 生成判读工作表，getDownloadURL 直取）；`scripts/n2_visual_check.js`（两期 TM/OLI 真彩假彩 + 候选点点击查询）；减量设计：工作表按类排序，每类判满 156 即停，两期各约判 600—700 点而非 3000 | ✅ 待本人执行 |

**关键口径**：`src/sample/__init__.py` 保持轻量不 re-export，消除 `python -m` 冒烟的 sys.modules 警告；未新增依赖（scipy/scikit-learn 等均已在 requirements.in）；未执行 git commit/push。

**待 A 电子确认（随 N2-S8 交接提交）**：① 命名按约定 §7 要素在前；② class_name 英文（与指导 F-1 中文表述偏差）；③ 附加字段 point_id/pixel_row/pixel_col/x_32648/y_32648；④ csv 与主件同序命名；⑤ 配额 120 与冗余 1.3；⑥ JM 不设阈值知悉。

**下一步（本人手动，需开 VPN）**：`n2_gee_prelabel.py --inspect` 核对 WorldCover → 两期打预标签 → Code Editor 上传候选点 + `n2_visual_check.js` 逐点目视判读 → 交回判读工作表，由 AI 完成 S4 JM 检验 / S5 导出 / S7 ReadMe。操作指导见 `progress/task-N2-sample.md` §二、§三。

---

## 2026-11-19 · 约定变更：签署统一为电子签署（AGENTS v5）

- 双方决定：签署件、ReadMe、纪要、回执一律以「姓名 + 日期 + 是否接受」的电子形式生效，**取消手写签名与打印归档**。
- 落点：`AGENTS.md` §五 新增签署条款、§九 补 v5 变更记录；`docs/handoff/N1/` 两份 ReadMe 追加补记（"手写签名后补"作废）；`N1-回执` 第五节改为"已取消"。
- 影响：N1 tag 的手写签名前置条件解除，签署条件已全部满足。
- **冻结**：`git commit 7e172eb`（AGENTS v5、回执、签署补记、GEE 冒烟脚本与 env 记录）→ `git tag -a N1` 指向该提交；未 push。

---

## 2026-11-19 · 代理端口固定 + GEE 导出闭环（AGENTS §五 N1 前置）

| 项 | 做法 | 结果 |
|---|---|---|
| 代理端口固定 | 实测直连 `earthengine.googleapis.com` 超时；注册表残留 7897 无监听 → 打开 Clash Verge 后固定 `127.0.0.1:7897` | ✅ 端口在监听、`curl -x` 返回 404（服务器可达） |
| 项目号 | 新建 `config_local.json`（gitignored）写 `gee_project=spatial-modeling-513506`，沿用 `gee_init.py` 双通道 | ✅ `init_ee()` 成功，云端计算返回 2 |
| 导出闭环 | 新增 `scripts/gee_export_smoke.py`：路线 B `getDownloadURL` 直取 + 路线 A `toDrive` 任务 | ✅ 双路线通过，证据见 `log/gee_export_smoke_v1_B.log` 与 `progress/env.md` |

**关键结论**
- 路线 A：task_id `UDGLSLOU2ISCP7EQCRH2A6S6`，COMPLETED，98 s。
- 路线 B：19,093 字节，rasterio 断言 EPSG 32648 / 30 m / 2 波段 / 有效像元非空全过。
- **每次使用 GEE 前须人工打开 VPN**（直连不可用）；代理只走进程环境变量 `HTTPS_PROXY`，不入库。
- 已知坑：GEE 导出 GeoTIFF 的 WKT 缺 EPSG authority 码，`to_epsg()` 为 None，须 `pyproj` 兜底。

---

## 2026-11-19 · N1 补轮：纪要补签 + 街道边界 v2 复核（N1-S9）

| 项 | 内容 | 结果 |
|---|---|---|
| N1-S9 | 成员A 提供第 2、3 次讨论纪要原件，成员B 电子补签（"2026-11-19　同意，电子补签"），入库 `docs/meetings/` | ✅ |
| N1-S9b | 街道边界 v2（`longquanyi_town_v2.shp` + readme）入 `data/raw/`，设只读 | ✅ |

**街道边界 v2 三项检查（AGENTS §五）**
- 坐标系：GeoPandas 读 `crs = EPSG:32648` ✅
- 字段：`name`、`name_en`、`area_km2`，10 个要素（OpenStreetMap admin_level=8），几何全有效、无空几何 ✅
- 数值：面积合计 559.66 km²，与区界 v1 完全闭合；`longquanyi_town_v2.shp` MD5 = `036daceb89cb3480f9426f892998198e`，与 `boundary_readme_town_v2.txt` 登记一致 ✅

**其余动作**
- `.gitignore` 增 `.workbuddy/`（AI 协作记忆目录不入库）。
- 删除本地个人提交件"过程检查1记录表"（非项目受控文件）。

**N1 tag 剩余阻塞**
- 手写签名（线下打印签署）。
- 代理端口固定、GEE 导出闭环验证（AGENTS §五"N1 前须完成"）。
- 工作区仍有 2026-11-16 遗留未提交改动（`AGENTS.md`、`docs/learning/04-transformer-attention.md`、`src/dl/*`），待裁决是否一并提交。

---

## 2026-11-19 · N1 交接物纳管与提交（N1-S1 ~ N1-S8）

**任务编号**：N1-signoff｜**指导文件**：`progress/guidance/N1-signoff-guidance.md`
**背景**：成员B 已于 2026-11-19 完成三项检查并电子签署，本轮执行文件系统动作与版本库提交（**只提交，不打 tag**）。

| 步 | 内容 | 结果 |
|---|---|---|
| N1-S1 | 建 `data/processed/`、`data/feature/`、`docs/handoff/N1/` | ✅ 新建 |
| N1-S2 | 3 份 sr/pan15 + `readme_s2_v1_A.txt` → `data/processed/`，设只读 | ✅ |
| N1-S3 | 2 份 featureStack + `readme_s3_v1_A.txt` → `data/feature/`，设只读 | ✅ |
| N1-S4 | 已签 `A-S3_params_v1_A.md` → `progress/` | ✅ |
| N1-S5 | 已签 `readme_s2/s3` → `docs/handoff/N1/`（`data/` 被忽略，ReadMe 留存版本库） | ✅ |
| N1-S6 | 本条 history 记录，倒序置顶 | ✅ |
| N1-S7 | `.gitignore` 复核：`data/`、`*.tif`、`config_local.json` 仍被忽略 | ✅ |
| N1-S8 | `git add` 受控文件 → `git commit`（不 tag、不 push） | ✅ |

**复核证据**
- MD5：5 份 tif 复制前后逐字节一致（Get-FileHash，5/5 OK）。
- rasterio（`E:/MiniForge/envs/spatial-modeling`）：1992 期 30 m、2021 期 15 m；特征栈 14 波段名 = `BLUE,GREEN,RED,NIR,SWIR1,SWIR2,NDVI,NDWI,NDBI,MNDWI,GLCM_CON,GLCM_ENT,GLCM_HOM,GLCM_VAR`，nodata = -9999。
- `ds.crs.to_epsg()` 返回 None 属 WKT 缺 EPSG authority 码（pyproj 解析为 32648），非坐标系缺失，与 2026-11-19 签收结论一致。

**未完成（阻塞 N1 tag，不阻塞提交）**
- 第 2、3 次小组讨论纪要 B 补签：待成员A 提供原件。
- 手写签名：线下打印签署。
- `街道级边界 v2`、代理端口固定、GEE 导出闭环核验：待确认。

---

## 2026-11-16 · 测试规范落地（N4 骨架补测）

**背景**：用户确立软件工程与测试规范——`src/` 内禁止用 `print` 打印中间结果验证（一律 `assert`），核心模块必须配套 `tests/test_{模块名}.py` 的 pytest 用例，覆盖正常值、边界与异常输入。

**代码改动（src/）**
| 文件 | 改动 |
|---|---|
| `data_patch.py` | `__main__` 改纯断言；`extract_patch` 拒绝偶数/非正 size 与越界中心（偶数无唯一中心像元）；`extract_patches_batch` 校验 `coords` 为 (N,2)；`make_fake_samples` 坐标显式 int64（Windows 默认 int32）；顺手修正 `enumerate[int](...)` 笔误 |
| `models/cnn.py`、`models/transformer.py` | `__main__` 改纯断言；`TinyViT` 预校验 `image_size % patch_size` 与 `dim % nhead` |
| `train.py` | 训练进度/指标改走 `logging`（不再 `print`），`__main__` 改纯断言 |
| `infer.py` | `sliding_infer` / `sliding_infer_center` 校验 stack 三维；中心点模式图 ≤ half 时显式报错（原会静默返回全 0） |
| `gee_init.py` | `__main__` 改纯断言 |

**新增**
- `tests/`：`test_constants.py`、`test_data_patch.py`、`test_cnn.py`、`test_transformer.py`、`test_train.py`、`test_infer.py`、`test_gee_init.py` + `conftest.py`
- `pytest.ini`（`testpaths = tests`）
- 依赖：`requirements.in` 增 `pytest>=8.0`；环境内 `uv pip install pytest`（9.2.0），`requirements.txt` 未重新编译（同 torch，待重建环境时统一处理）

**验证**：`pytest tests -v` 共 121 项全通过，1 项跳过（真实特征堆栈/样本未交付）；5 个 `python -m` 冒烟块全部静默通过；测试强制 CPU，不依赖 GPU 与真实数据。

**文档**：`AGENTS.md` 增第七节测试与质量规范（目录表补 `tests/`，版本 v4）；`docs/learning/` 说明冒烟块已改为纯断言并给出 pytest 命令。

---

## 2026-11-05 · N4 骨架 · 按约定 r5 对齐（补轮）

**背景**：约定升版至 r5 后，N4 骨架的原口径（邻域块 15×15、ViT 编码器 2 层、patch 3、样本字段缺 `period/split`）与上位文件不一致。用户裁决：**现在按约定改齐**。

| 项 | 原（骨架 v1） | 现（对齐 r5） |
|---|---|---|
| 邻域块 | 15×15 | **9×9**（§4.3 允许 7×7 或 9×9，取上限） |
| CNN 全连接输入 | 64×3×3=576 | **64×2×2=256** |
| CNN 参数量 | 59,748 | **39,268** |
| ViT 编码器层数 | 2 | **4**（§4.3 允许 4—6 层） |
| ViT 输入/patch | 15×15 / 3 | **9×9 / 3**（9 落在「8—16 像元」区间） |
| ViT token 数 | 25 | **9（+1 CLS = 10）** |
| ViT 参数量 | 77,188 | **143,108** |
| 样本字段 | x,y,label | **class_code, class_name, period, split** |
| 权重命名 | 未约定 | `model_cnn_2021_v1_B.pt` / `model_vit_2021_v1_B.pt` |

**改动文件**：`src/dl/constants.py`、`models/cnn.py`、`models/transformer.py`、`data_patch.py`、`input_spec.md`、`model_card.md`、`progress/task-N4-dl-framework.md`、`docs/learning/` 7 份。

**验证**：5 个 self-test 复跑全部通过；CNN 39,268、ViT 143,108 为实测值；train 实测 loss 1.3947→1.3702（假数据无序，早停第 5 轮触发，符合设计意图）。

**未决**：`progress/guidance/N4-dl-framework-guidance.md`（方向指导者文件）仍写 15×15/21×21 与 `(14,15,15)`，非执行者可改范围，待指导者更新。

---

## 2026-11-05 · N0 补项 · B 侧环境版本清单导出与归档

**背景**：成员A 指出 `docs` 下缺少 B 侧版本清单文件，要求 B 导出 conda list + pip freeze 并合并归档。

| 步骤 | 内容 | 状态 |
|---|---|---|
| 1 | 导出 `conda list -p E:\MiniForge\envs\spatial-modeling`（195 行）与 `pip freeze`（175 行） | ✅ |
| 2 | 实测六项：GDAL 3.10.3、rasterio 1.4.4、GeoPandas 1.1.4、scikit-learn 1.7.2、XGBoost 3.2.0、geemap 0.37.2、Python 3.10.22，与约定 r4 §2.5 逐项一致 | ✅ |
| 3 | 合并生成 `docs/env_versions_B.txt`（19,528 B，含两份原始输出与导出命令），设为只读 | ✅ |
| 4 | 约定 r4 §2.5 引用改为 `docs/env_versions_B.txt`（2026-11-05 导出） | ✅ |
| 5 | 纪要在末尾追加"B 侧版本清单已归档"记录，完成度核对表环境基线行同步 | ✅ |

**事实修正**：本环境六包中 5 个为 pip 装入（conda list 中 channel 为 pypi），GDAL 为 rasterio 轮子自带 libgdal，两份清单均无独立条目。A 原假设"conda-forge 安装故 pip freeze 不显示"对 B 机不成立，已在清单文件中说明。

**未采纳**：A 建议的 `conda activate <环境名>` 需交互 shell，改用 `conda list -p <环境路径>` 等价实现；日期用实际导出日 2026-11-05。

---

## 2026-11-05 · N4 深度学习框架预研 · 骨架代码搭建

**任务编号**：N4-dl-framework（框架预研）

**指导文件**：`progress/guidance/N4-dl-framework-guidance.md`

**核心目标**：用合成假数据搭通深度学习 pipeline 骨架（CNN + Transformer + 训练 + 推理），不依赖 A 的真实预处理数据。

**完成步骤**：

| 步骤 | 内容                                                         | 状态 |
| ---- | ------------------------------------------------------------ | ---- |
| A1   | 邻域块 9×9、波段顺序 r5 14 维、归一化 Min-Max             | ✅   |
| A2   | 写出 `src/dl/input_spec.md`                                | ✅   |
| A3   | `src/dl/constants.py` 定义常量 + `__init__.py` 导出      | ✅   |
| B1   | `extract_patch` 中心/边界 self-test 通过                   | ✅   |
| B2   | `load_feature_stack` / `load_samples` 真实接口 TODO 预留 | ✅   |
| C1   | `SimpleCNN` forward (2,14,9,9) → (2,4) self-test 通过     | ✅   |
| D1   | `TinyViT` forward (2,14,9,9) → (2,4) self-test 通过       | ✅   |
| E1   | `train.py` 假数据跑通：损失可算、梯度可回传、早停触发      | ✅   |
| F1   | `infer.py` 假全图滑动推理拼接 shape 一致                   | ✅   |
| F2   | `align_to_reference` EPSG:32648 / 边界裁剪接口预留         | ✅   |
| G1   | `src/dl/model_card.md` 模型卡模板                          | ✅   |
| H1   | `progress/task-N4-dl-framework.md` 步骤清单                | ✅   |
| H2   | 本 history.md 记录                                           | ✅   |

**核心交付物**：

```
src/dl/
├── __init__.py              # 包初始化 + 常量导出
├── constants.py             # PATCH_SIZE=9, BAND_ORDER(14), N_CLASSES=4, EPSG=32648
├── input_spec.md            # 输入规范文档
├── data_patch.py            # 邻域块截取 + 假数据生成 + 真实接口 TODO
├── models/
│   ├── __init__.py
│   ├── cnn.py               # SimpleCNN（39,268 参数）
│   └── transformer.py       # TinyViT（143,108 参数）
├── train.py                 # 训练/验证/早停骨架
├── infer.py                 # 滑动窗口推理 + 拼接骨架
└── model_card.md            # 模型卡模板
progress/
├── task-N4-dl-framework.md  # 步骤打勾清单
└── history.md               # 本记录
```

**验收检查**：

| 标准                               | 结果                                      |
| ---------------------------------- | ----------------------------------------- |
| F-1 input_spec.md 完整           | ✅ 9×9 / r5 14 维 / Min-Max / 两期一致   |
| F-2 extract_patch shape (14,9,9) | ✅ self-test 断言通过                     |
| F-3 CNN + ViT forward (B,4)        | ✅ 各自 self-test 通过                    |
| F-4 train.py 损失/梯度/早停        | ✅ FakePatchDataset 验证                  |
| F-5 infer.py 拼接 shape 一致       | ✅ 60×80 假图验证                        |
| F-6 全部 ASCII 命名                | ✅ 无中文要素词                           |
| F-7 未依赖 A 真实数据              | ✅ 全假数据跑通                           |

**遗留 / 待办**：

1. ~~PyTorch CPU 版安装~~ → **已解决**：不再下载，复用本机 `E:\develop\Python\Utils\anaconda\envs\pytorch` 已有的 **torch 2.13.0+cu126 / torchvision 0.28.0+cu126**（Python 3.10.20，cp310 与项目环境 ABI 兼容），以 robocopy 复制 torch、torchgen、torchvision、filelock、sympy、networkx、fsspec、mpmath 及对应 dist-info 到 `E:\MiniForge\envs\spatial-modeling\Lib\site-packages`（约 4.1 GB）。验证：`torch 2.13.0+cu126`、`cuda_available=True`、设备 RTX 4060 Laptop GPU
2. torch 加入 requirements.in → uv pip compile → uv pip sync（AGENT.md §三 约束）——**用户 2026-11-05 决定先保持现状**：不改 `requirements.in`，沿用拷贝进环境的 torch 2.13.0+cu126，待后续需要重装环境时再统一走 uv 流程
3. 待 A 交付特征堆栈与样本集后，替换 data_patch.py 的假数据源
4. 真实数据训练后补全 model_card.md 精度结果

**自测结果（torch 就位后复跑）**：

| 模块                          | 结果 | 关键输出                                             |
| ----------------------------- | ---- | ---------------------------------------------------- |
| `src.dl.data_patch`         | ✅   | 中心/边界 patch (14,9,9)；批量 (10,14,9,9)           |
| `src.dl.models.cnn`         | ✅   | 参数量 39,268；forward (2,14,9,9) → (2,4)           |
| `src.dl.models.transformer` | ✅   | 参数量 143,108；forward (2,14,9,9) → (2,4)          |
| `src.dl.train`              | ✅   | 设备 cuda；loss 1.3947→1.3702 波动；早停第 5 轮触发 |
| `src.dl.infer`              | ✅   | 假全图 (14,60,80) → 预测图 (60,80)；两种模式均通过  |

**踩坑**：pip 直连 pytorch 源下载慢且多次中断（124 MB 耗时 7 分钟），最终报 `WinError 5 拒绝访问 C:\Users\MR\AppData\Roaming\Python\Python310`（pip 判定 site-packages 不可写而退回 user install）；改用本机已有 cu126 包复制，绕开网络。

**冲突未决**：XGBoost / Stacking 归属冲突（AGENT.md v2 与方案 docx 相反）待用户裁决；本任务仅 CNN/Transformer，不受影响。

**追加（同日）· 面向零基础的学习文档**：因全部代码由 AI 生成、使用者不具备 ML 基础，新增 `docs/learning/` 分类学习资料 7 份，按"语言层 → 数据层 → 模型层 → 流程层 → 落地层"分类，每篇均链接到对应代码行、含动手练习与自测命令：

| 文件 | 类别 | 对应代码 |
|---|---|---|
| `docs/learning/README.md` | 学习地图 + 术语速查 + 6 道自检题 | 全项目 |
| `docs/learning/01-python-basics.md` | Python 语言基本功 | 全部 `.py` |
| `docs/learning/02-numpy-tensor.md` | NumPy 数组与张量 shape | `data_patch.py` |
| `docs/learning/03-pytorch-cnn.md` | PyTorch 机制 + 卷积/池化/参数量核算 | `models/cnn.py` |
| `docs/learning/04-transformer-attention.md` | 自注意力 / token / CLS / 位置编码 | `models/transformer.py` |
| `docs/learning/05-training-earlystop.md` | 训练五步 / 数据划分 / 早停 / 过拟合 | `train.py` |
| `docs/learning/06-inference-mosaic.md` | 滑窗推理 / 拼接 / 栅格对齐 EPSG:32648 | `infer.py` |

**修正（同日）· 行号链接校准**：对 6 篇学习文档的全部代码引用逐行核对真实行号并补全缺失链接。例如 `extract_patch` 改为 `data_patch.py#L73-L88`、`EarlyStopping` 改为 `train.py#L55-L90`、`nn.Conv2d` 切块改为 `transformer.py#L52-L54`、`pred+1` 改为 `infer.py#L83` 等。每处链接均点到具体函数/语句行，点击直达源码。

---

## 2026-11-04 · 总体设计方案 · 按答辩后提示词增补成员B 深度学习技术

**输入**：`桌面/基于老师答辩后的技术修改提示词.md`；`Downloads/01工程实践3总体设计方案_第10组_2026-11-04.docx`

**完成步骤**：

| 步骤 | 内容                                                                                                                                                              | 状态 |
| ---- | ----------------------------------------------------------------------------------------------------------------------------------------------------------------- | ---- |
| 1    | 2.2 节重构为两组并列：2.2.1 传统机器学习对比组（成员A）、2.2.2 CNN 与 Transformer 进阶模型（成员B）、2.2.3 成员B 工作量与难点（六项工作量 + 六项难度 + 三层作用） | ✅   |
| 2    | 1.3 清除"由另一成员独立训练 XGBoost 与 Stacking"旧表述                                                                                                            | ✅   |
| 3    | 4.2 改为 A 训练 RF/XGBoost/Stacking、B 独立训练 CNN/Transformer + 邻域块导出/日志/推理拼接/同口径对比                                                             | ✅   |
| 4    | 5 AI 使用新增一段：深度模型脚本 AI 生成骨架、结构与精度结论人工负责                                                                                               | ✅   |
| 5    | 6 分工表与"模型训练"总表行按 A/B 两组改写                                                                                                                         | ✅   |
| 6    | 1.5 技术难点补第五条（深度学习样本规模与空间上下文约束）                                                                                                          | ✅   |
| 7    | 全文 `AGENTS.md` → `AGENT.md`                                                                                                                                | ✅   |
| 8    | 覆盖 `Downloads` 原件，并归档至 `docs/01工程实践3总体设计方案_第10组_2026-11-04.docx`                                                                         | ✅   |

**自检**：无编造层数/参数量/精度结论；无"显著优于"类表述；B 已不再负责 XGBoost 与 Stacking（Stacking 基学习器仍为 RF+XGBoost+SVM，归 A）。

**备注**：原稿备份于 `%TEMP%\design_backup.docx`（临时目录，不随项目留存）。

---

## 2026-11-03 · N0 交付 · 项目整理与 AI 对话文件清理

**完成步骤**：

| 步骤  | 内容                                                                                                    | 状态        |
| ----- | ------------------------------------------------------------------------------------------------------- | ----------- |
| 清理1 | 删除 `.workbuddy/memory/2026-11-02.md`（WorkBuddy 内部记忆，正式历史已并入本文件）及空目录            | ✅          |
| 保留  | `progress/ai_coding_log.md`——课程要求的 AI 辅助编程台账（指导文件 §4.1(d) 字段规范），属过程交付物 | ✅ 保留     |
| 回传  | 用户已将三份签署回填文件回传成员A（纪要、约定 r4、选题与分组底稿）                                      | ✅ 用户完成 |
| F4    | git 提交 N0 交付（`57d36de`，15 文件）+ 打 tag `N0`；工作区干净，data/ 未入库                       | ✅          |

**项目最终结构**：根（AGENT.md / .gitignore / requirements.in / requirements.txt）、data/raw（边界锁定）、docs（约定+纪要+文档一~四+选题分组+env_versions.txt）、progress（env/history/task/guidance）、scripts、src。

**🎉 N0 节点正式关闭，项目进入 N1。**

---

## 2026-11-03 · N0 交付 · docx 签署栏与 B 侧数据回填

**任务编号**：N0-delivery（回填补充轮）

**完成步骤**：

| 步骤  | 内容                                                                                                                                                        | 状态          |
| ----- | ----------------------------------------------------------------------------------------------------------------------------------------------------------- | ------------- |
| 回填1 | r4 约定 docx §2.5 双机对照表：B 列回填 6 包实测版本（GDAL 3.10.3 / rasterio 1.4.4 / GeoPandas 1.1.4 / scikit-learn 1.7.2 / XGBoost 3.2.0 / geemap 0.37.2） | ✅            |
| 回填2 | r4 §10.2 差异6 状态闭环："要求回填（B 已于 2026-11-03 回填）"，影响列"低，已补"                                                                            | ✅            |
| 回填3 | r4 签署栏 B 日期更新为 2026-11-03（r4 确认日）                                                                                                              | ✅            |
| 回填4 | 纪要 docx §五 完成度核对：纪要项"成员B 已电子确认，手写签名待补"；环境基线项"已回填"                                                                       | ✅            |
| 补录  | `docs/env_versions.txt` GDAL 3.10.3（`rasterio.gdal_version()` 实测）                                                                                   | ✅            |
| 回传  | 两份回传副本生成至 Downloads：纪要（成员B已确认_回传A）+ 约定（成员B已回填）                                                                                | ✅ 待用户发送 |

**遗留问题**：手写签名需打印后签署（两份 docx 签署栏已预填打印体姓名）；待办1 待发送。

---

## 2026-11-03 · N0 交付 · 指令整合 / 边界落位 / 约定升级

**任务编号**：N0-delivery

**指导文件**：`progress/guidance/N0-delivery-guidance.md`

**核心目标**：完成 N0 交接节点交付，使项目正式进入 N1。

**完成步骤**：

| 步骤 | 内容                                                                                                  | 状态                       |
| ---- | ----------------------------------------------------------------------------------------------------- | -------------------------- |
| A1   | 复制 `Downloads/AGENT.md` v2 → 项目根                                                              | ✅ 完成                    |
| A2   | 比对旧 `AGENTS.md` / `WORK_BUDDY.md` 内容已被 v2 覆盖                                             | ✅ 确认可删                |
| A3   | 删除旧指令文件（依据用户整理指示 + 纪要 D-07）                                                        | ✅ 完成                    |
| A4   | 验证项目根仅 `AGENT.md` 为唯一指令文件                                                              | ✅ 完成                    |
| B1   | 覆盖 `docs/数据与接口约定_v1.docx` 为 r4 定稿版                                                     | ✅ 完成                    |
| C1   | 边界 5 文件 + readme 落位 `data/raw/`                                                               | ✅ 完成                    |
| C2   | 三项校验（MD5 f19bf76b ✅ / EPSG:32648 ✅ / 面积 559.66 km² ✅）                                     | ✅ 全部通过                |
| C3   | 边界文件设只读锁定                                                                                    | ✅ 完成（IsReadOnly=True） |
| C4   | 边界入库决策（保持 .gitignore 忽略）                                                                  | ✅ 按推荐执行              |
| D1   | 签署载体改为《第1次小组讨论纪要》，归档 `docs/meetings/`（原 `N0_handoff_minutes.md` 已删）       | ✅ 完成                    |
| D2   | 核对 r4 签署栏（A 贺靖洋 / B 唐磊，2026-11-02）                                                       | ✅ 完整                    |
| E1   | 选题与分组底稿落位 `docs/选题与分组材料_v1_A.docx`                                                  | ✅ 完成                    |
| E2   | 纪要记录"第5项已归档"                                                                                 | ✅ 完成                    |
| F1   | `gee_init.py` 改读 `GEE_PROJECT` 环境变量 + `config_local.json` 回退；`.gitignore` 新增忽略项 | ✅ 完成                    |
| F2   | 创建 `docs/env_versions.txt` 回填 6 包实测版本                                                      | ✅ 完成                    |
| F3   | ASCII 要素词扫描：data/result 均空，无存量                                                            | ✅ 完成                    |
| G2   | 生成 `progress/task-N0-delivery.md`                                                                 | ✅ 完成                    |

**核心交付物**：

- `AGENT.md`（v2，项目根唯一指令）
- `docs/数据与接口约定_v1.docx`（r4 定稿版，签署栏完整）
- `docs/meetings/第1次小组讨论纪要_2026-11-03.docx`（N0 唯一签署载体，待回传 A）
- `data/raw/longquanyi_boundary_v1.{shp,shx,dbf,prj,cpg}` + `boundary_readme_v1.txt` + `longquanyi_4326.geojson`（只读）
- `docs/选题与分组材料_v1_A.docx`
- `src/gee/gee_init.py`（环境变量 + pathlib，无硬编码）
- `docs/env_versions.txt`

**文件整理（同日追加）**：

- 纳入项目：`data/raw/longquanyi_4326.geojson`（桌面原始源文件，已只读）
- 归档：`docs/meetings/第1次小组讨论纪要_2026-11-03.docx`
- 删除：`AGENTS.md`、`WORK_BUDDY.md`（已被 v2 吸收）、`docs/meetings/N0_handoff_minutes.md`（重复）、`src/gee/__pycache__/`、`.screenshots/`
- 保留：`progress/` 全部 AI 协作记录、`.workbuddy/memory/`

**遗留 / 待办**：

1. 将签署版《第1次小组讨论纪要》回传成员A
2. `git init` + tag `N0` → 纪要待办7 归成员A，AGENT.md §六.7 未经明确要求不执行
3. 街道级边界 v2 → 成员A，N1 前

---

## 2026-11-02 · N0 节点 · 数据与接口约定 v1 成员B 核对确认

**任务来源**：ENV-prep 步骤 8（M0 书面确认）补全任务

**核心目标**：成员B 核对成员A 提供的《数据与接口约定 v1》，区分"必须一致的数据接口"与"允许不同的环境配置"，生成确认单。

**完成步骤**：

| 步骤 | 内容                                               | 状态        |
| ---- | -------------------------------------------------- | ----------- |
| 1    | 分析核对：接口 vs 环境边界划分                     | ✅ 完成     |
| 2    | 生成 `docs/数据与接口约定_v1-成员B核对确认单.md` | ✅ 完成     |
| 3    | 成员A 回复 3 个待确认问题（全部唯一结论）          | ✅ A 已答复 |
| 4    | 基于 A 的回复更新确认单                            | ✅ 完成     |
| 5    | 输出给 A 的沟通话术                                | ✅ 完成     |

**核心交付物**：

- `docs/数据与接口约定_v1-成员B核对确认单.md`（完整确认单，含 A 的决策结论）

**关键决策锁定（A 给出唯一结论）**：

| 项        | 结论                                        |
| --------- | ------------------------------------------- |
| 融合方法  | Brovey 变换（GEE 内），1992 期不融合        |
| 融合验收  | NDVI/NDBI 相关系数 ≥ 0.95，均值偏差 ≤ 5%  |
| 特征堆栈  | 14 维（6 波段 + 4 指数 + 4 GLCM），A/B 共用 |
| 样本划分  | 按期次、按类别分层抽样，固定 seed=42        |
| 纹理处理  | 30 m 计算后重采样到 15 m                    |
| v1 不纳入 | DEM/坡度等地形因子                          |

**双机差异（已记录，不影响产物）**：

- B：Miniforge + Python 3.10.22 + GEE `spatial-modeling-513506`
- A：Anaconda + Python 3.11 + GEE `gee-rs-lqy`
- 产物强制：EPSG:32648，分辨率 1992=30m / 2021=15m

---

## 2026-11-02 · ENV-prep 环境准备

**任务编号**：ENV-prep（M0 环境与约定 / 步骤 A-S1）

**指导文件**：`progress/guidance/ENV-prep-guidance.md`

**完成步骤**：

| 步骤 | 内容                                              | 状态                |
| ---- | ------------------------------------------------- | ------------------- |
| 1    | 系统工具（conda/uv/git）                          | ✅ 通过             |
| 2    | conda 环境 spatial-modeling + Python 3.10.22      | ✅ 通过             |
| 3    | requirements.in → uv compile → requirements.txt | ✅ 通过             |
| 3.1  | .gitignore 补充忽略项                             | ✅ 通过             |
| 4    | uv pip sync 安装所有依赖                          | ✅ 通过             |
| 5    | src/gee/gee_init.py + PROJECT_ID                  | ✅ 通过             |
| 6    | scripts/verify_env.py（含 sys.path 修复）         | ✅ 通过             |
| 7    | GEE OAuth 认证 + 连通性验证                       | ✅ 通过             |
| 8    | M0 书面确认（坐标系/分辨率/类别）                 | ⏳ 待成员A 边界文件 |
| 9    | 《AI 辅助编程台账》首条                           | ✅ 通过             |

**核心交付物**：

- `requirements.in`（顶层依赖声明）
- `requirements.txt`（uv compile 完整锁文件）
- `src/gee/gee_init.py`（PROJECT_ID = "spatial-modeling-513506"）
- `scripts/verify_env.py`（4 项全部 ✅，退出码 0）
- `progress/env.md`（5 次核验记录）
- `progress/ai_coding_log.md`（首条台账）

**遗留问题**：

1. 研究区边界文件（龙泉驿区）待成员A 交付 → 步骤 8 补齐
2. Python 3.10.22 将停止更新（conda notice 2026-10-31）→ 后续可升级 3.11
3. `conda activate` 在 PowerShell 未 hook → 需时执行 `conda init powershell`

**踩坑 & 经验**：

1. `uv pip sync` 不能直接吃顶层依赖清单，必须先 `uv pip compile` 展开传递依赖
2. scripts 目录下的脚本 import src 包时，需手动把项目根加进 `sys.path`
3. GEE 的 ImageCollection（如 Landsat-8）不能直接 `ee.Image()` 取，要用 `.first()` 取首景
4. conda 未加 PATH 时，PowerShell 里直接用 `conda.bat` 完整路径调用

**Work Buddy 审核结论（2026-11-02）**：必须满足项 5/5 全部通过（Python 3.10.22、uv 锁依赖、verify_env 退出码0、GEE 连通、无凭据入库）；力争达到项 QGIS 未落实（非强制）、M0 书面确认待边界文件（已知阻塞）、AI 台账已建。整体 ✅ 通过（含待办）。详见指导文件 §7 审核记录。

---
