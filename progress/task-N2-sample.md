# 任务清单 · N2 样本工程（成员B 唐磊）

> 任务编号：N2-sample
> 指导文件：`progress/guidance/N2-sample-guidance.md`（v1，2026-11-20）
> 创建日期：2026-11-22
> 状态：🟢 已完成（S0—S9 全流程完成：两期 S3 判读、S4 JM、S5 导出、S7 ReadMe 回填、S8 交接回执已备；待 A 三项检查 + 电子签署闭环）

---

## 〇、本轮决策记录（2026-11-22，成员B 拍板）

| #  | 决策点          | 结论                                                                                                                                   |
| -- | --------------- | -------------------------------------------------------------------------------------------------------------------------------------- |
| D1 | 推进方式        | 按正常顺序 S0→S9；WorldCover 由 AI 提供使用指导，目视判读人工执行                                                                     |
| D2 | 命名            | 按约定 §7：`samples_{period}_v1_B.{shp,csv}`（要素在前，期次在后）                                                                  |
| D3 | class_name      | **英文**（urban/vegetation/cropland/water，与 src.dl.constants.CLASS_MAP 一致；与指导 F-1"中文"表述有偏差，**待 A 确认**） |
| D4 | 附加字段        | 允许 point_id / pixel_row / pixel_col / x_32648 / y_32648，交接总结时提醒 A                                                            |
| D5 | 配额            | 每类 120（train 84 / valid 36），候选按 1.3 冗余（≥156/类）                                                                           |
| D6 | 1992 期标签     | 纯 TM 影像目视判读，WorldCover 仅空间分布引导；流程尽量自动化减量                                                                      |
| D7 | WorldCover 映射 | 采用候选映射表（见 §二），GEE 核对后锁定                                                                                              |
| D8 | 可分离性        | JM 距离，只报告不设阈值                                                                                                                |
| D9 | 交接格式        | shp 主件 + 同内容 csv 副本双格式                                                                                                       |

---

## 一、步骤打勾清单（编号对应指导 §4）

| 步       | 内容                                                           | 状态          | 证据 / 备注                                                                                                                                                                                                                                                                                                                                                                                                                                                                         |
| -------- | -------------------------------------------------------------- | ------------- | ----------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------- |
| N2-S0    | 建 `data/sample/`、`docs/handoff/N2/`、本清单              | ✅            | 另建 `src/sample/` 包                                                                                                                                                                                                                                                                                                                                                                                                                                                             |
| N2-S1    | 采样模块 `src/sample/sampling.py`                            | ✅            | 有效掩膜（任一波段 -9999 排除）∩区界；随机候选点 + 最小间距过滤（numpy 实现）；7:3 分层划分（sklearn，seed=42）。**两期真实候选点已生成**：1992 期 2936 点（间距 60 m）、2021 期 2991 点（间距 30 m）；掩膜有效占比 64.79%/64.54%，与 readme_s3 口径一致。日志 `log/n2_candidates_v1_B.log`；2026-11-23 水域定向补点（MNDWI>0 掩膜，`scripts/n2_supplement_water.py`）1992 +217 / 2021 +231，候选点总数 **3153 / 3222**，日志 `log/n2_supplement_water_v1_B.log` |
| N2-S2    | WorldCover 辅助预标签                                          | ✅            | 工具：`scripts/n2_gee_prelabel.py`。实测修正：WorldCover 在 GEE 是 ImageCollection（取 `.first()`）；1992 期用本地 MNDWI>0 覆盖 273 个被错标的水域点。两期预标签：1992 urban 459 / veg 1545 / crop 862 / **water 287**；2021 urban 490 / veg 1678 / crop 872 / **water 182**，四类均 ≥156。操作指导见 §二                                                                                                                                                         |
| N2-S3    | 目视核检                                                       | ✅ | 工具：`scripts/n2_visual_check.js`（GEE Code Editor）。两期完成：1992 手工 303 点（改判 25）、2021 抽检 30%（改判 5）；辅以锚点自动补标与配平/裁剪（n2_auto_water/urban、n2_rebalance、n2_trim），四类各 160。AI 未编造改判数，全留痕                                                                                                                                                                                                                                                                                                                                                                       |
| N2-S4    | JM 可分离性检验报告                                            | ✅   | `src/sample/jm.py`（JM 核心，ridge 1e-6 防奇异）+ `scripts/n2_jm_test.py`（驱动，含 `--check`/`--out-dir`）已实现；`tests/test_jm.py` 16 项 + 冒烟通过。两期生成 `result/accuracy/jm_{pairs,matrix}_{1992,2021}_v1_B.csv`。最小类对均为植被-农田（1992 0.918 / 2021 1.409），D8 只报告不设阈值                                                                                                                                                                            |
| N2-S5    | 导出定稿样本集 shp+csv                                         | ✅   | `scripts/n2_finalize.py`（驱动，`--check` 校验每类≥120 + F-6 复核；`--out-dir` 可指定目录）已实现并测试（`tests/test_n2_finalize.py`）。调用已测试的 `stratified_quota_select`/`split_train_valid`/`finalize_sample_fields`/`export_samples`。`samples_{1992,2021}_v1_B.{shp,csv}` 各 480 点（每类 84/36），F-6 复核 0 无效像元                                                                                                                                   |
| N2-S6    | `tests/test_sampling.py` + 冒烟块                            | ✅            | 33 项用例（正常/边界/异常 + 真实堆栈实测）；`python -m src.sample.sampling` 冒烟静默退出码 0                                                                                                                                                                                                                                                                                                                                                                                      |
| N2-S7    | 采样说明 ReadMe → `docs/handoff/N2/readme_samples_v1_B.txt` | ✅ | 数值已回填（改判统计、划分透视、JM 矩阵、四类配平）                                                                                                                                                                                                                                                                                                         |
| N2-S8    | 交接：三项检查 + 电子签署回执 → A 质量把关                    | 🟡 待A签署 | `docs/handoff/N2/N2-交接回执_成员B_唐磊_2026-11-26.md` 已备（§二三项检查 + §四七项确认含波段顺序隐患 + 电子签署栏），待 A 签署                                                                                                                                                                                                                                                                                                                           |
| N2-S9    | `progress/history.md` 倒序追加                               | ✅            | 本轮记录已追加（2026-11-22）                                                                                                                                                                                                                                                                                                                                                                                                                                                        |
| 接口对齐 | `data_patch.py::load_samples` 三处口径修正                   | ✅            | ① 路径 `data/sample/samples_{period}_v1_B.csv`；② split=train/valid；③ period 整型；字段 pixel_row/pixel_col。`test_data_patch.py` 同步更新并新增非法 period 用例                                                                                                                                                                                                                                                                                                            |

---

## 二、S2 WorldCover 使用指导（零基础版）

### 2.1 它是什么、为什么用它

- **ESA WorldCover**：欧空局全球土地覆盖产品，10 m 分辨率，基于 Sentinel-1/2。
  GEE 上 `v100`=2020 年、`v200`=2021 年两版，本项目用 **v200（2021）**。
- 单波段 `Map`，像元值即类别码（10 树林 / 20 灌丛 / 30 草地 / 40 耕地 / 50 建成区 /
  60 裸地 / 70 冰雪 / 80 水体 / 90 湿地 / 95 红树林 / 100 苔藓）。
- **在项目中的角色**：给候选点一个"初始猜测"类别，把 3000 个无标签候选点分成 4 类，
  之后人工只需"核对 + 改判"，不用从零判。**1992 年没有该产品**，所以 1992 期只拿它
  引导点位分布（哪些区域可能是什么地类），标签必须看 1992 TM 影像定。

### 2.2 候选映射表（D7 已确认，GEE 核对后锁定）

| WorldCover 值 | 含义                 | → class_code | 判读提醒                                          |
| ------------- | -------------------- | ------------- | ------------------------------------------------- |
| 10 / 20 / 30  | 树林 / 灌丛 / 草地   | 2 植被        | 耕地误分为草地较常见，注意田块规则边界            |
| 40            | 耕地                 | 3 耕地        | 与草地互分是主要误差源                            |
| 50            | 建成区               | 1 城镇        | 裸土/在建地易混入，看是否有规则街区               |
| 60            | 裸地 / 稀疏植被      | 2 植被        | **重点复核**：裸土、采石场可能应改 1 或剔除 |
| 80 / 90       | 水体 / 湿地          | 4 水域        | 水库坑塘较准；湿地注意与耕地互分                  |
| 70 / 95 / 100 | 冰雪 / 红树林 / 苔藓 | 0（不出现）   | 若出现说明取值异常，人工定类                      |

### 2.3 操作步骤

```powershell
# 0. 打开 Clash Verge（代理 127.0.0.1:7897），设置进程代理
$env:HTTPS_PROXY = "http://127.0.0.1:7897"

# 1. 核对数据集（只打印，不改文件）：对照输出与 GEE 数据目录页
E:\MiniForge\envs\spatial-modeling\python.exe scripts\n2_gee_prelabel.py --inspect
#    数据目录：https://developers.google.com/earth-engine/datasets/catalog/ESA_WorldCover_v200
#    核对三项：数据集 ID 是 2021 期产品 / 波段名 Map / 类别值与 §2.2 映射一致

# 2. 两期分别打预标签（每次约 1—3 分钟，自动下载并生成判读工作表）
E:\MiniForge\envs\spatial-modeling\python.exe scripts\n2_gee_prelabel.py --period 2021
E:\MiniForge\envs\spatial-modeling\python.exe scripts\n2_gee_prelabel.py --period 1992
```

**看输出**：某类候选 <156 会打 ⚠️——先继续判读流程，判读时该类不够再告诉我定向补采样
（`generate_candidates` 支持 `existing_xy` 避让旧点，不用重跑全流程）。

**产物**：

- `data/sample/candidates_{period}_wc_v1_B.csv`：GEE 原始返回（WorldCover 值）
- `data/sample/review_{period}_v1_B.csv`：**判读工作表**（已按 prelabel 排序，方便逐类集中判）

---

## 三、S3 目视判读流程

1. **上传候选点到 GEE Assets**（一次性手工）：Code Editor → Assets → NEW → Table upload
   → Shape files，把 `data/sample/candidates_{period}_v1_B.shp` 连同同名 `.shx/.dbf/.prj`
   一起选中上传，两期各一次。
2. **打开判读底图**：把 `scripts/n2_visual_check.js` 全文粘贴到 Code Editor，
   改 `PERIOD` 和 `ASSET_CAND` 两行 → Run。
3. **逐点判读**：点击地图 → Console 展开附近候选点看 `cand_id` → 对照真彩/假彩
   （2021 期可加 WorldCover 图层对照）→ 在 review 工作表该行填/改 `final_label`。
   - 2021 期：`final_label` 已预填 prelabel，**逐点确认**，错的改数字，可附 note；
   - 1992 期：`final_label` 全空，全部人工填（wc_value/prelabel 只是分布引导）。
4. **减量原则**：工作表已按类排序，**每类判满 156 个有效候选即可停**，不必判完 3000 点；
   两期各约判 600—700 点。拿不准的点 `final_label` 留空并在 note 写"存疑"，后续集中处理。
5. **判读完成交回 AI**：依次跑 4 条命令（AI 已干跑验证可跑，见 `log/n2_demo/`）：
   ```powershell
   E:\MiniForge\envs\spatial-modeling\python.exe scripts\n2_jm_test.py --period both --check
   E:\MiniForge\envs\spatial-modeling\python.exe scripts\n2_finalize.py --period both --check
   E:\MiniForge\envs\spatial-modeling\python.exe scripts\n2_jm_test.py --period both
   E:\MiniForge\envs\spatial-modeling\python.exe scripts\n2_finalize.py --period both
   ```

   然后把生成的改判统计 / 划分透视表 / JM 矩阵抄入 `docs/handoff/N2/readme_samples_v1_B.txt` 的 `[待回填]` 处，交 A 三项检查与电子签署。

---

## 四、待 A 电子确认事项（N2-S8 交接时一并提交）

**A 验收结果（2026-11-27）**：三项硬检查全部通过，结论「有条件通过」，N3 可启动；4 项闭环已于当日完成，
第 4 次纪要经双方电子签署生效（含 `class_name` 英文裁决）。当前仅剩 `N2` tag 由 A 出具「通过」结论后打。
验收记录：`docs/handoff/N2/N2-验收_成员A_贺靖洋_2026-11-27.md`；裁决纪要：`docs/meetings/第4次小组讨论纪要_N2验收与约定修订_2026-11-27.md`。

| #  | 事项                                                                        | B 侧现状                                        | A 确认结果                                       |
| -- | --------------------------------------------------------------------------- | ----------------------------------------------- | ----------------------------------------------- |
| ① | 命名顺序：约定 §7（要素在前）vs AGENTS §二（期次在前）                    | 按约定 §7：`samples_{period}_v1_B.{shp,csv}` | ✅ 认可（建议约定 v3 修正正文矛盾）             |
| ② | class_name 用英文（指导 F-1 写"四类中文"）                                  | 英文 urban/vegetation/cropland/water            | ✅ 第 4 次纪要修订约定 §6 允许英文，不重导      |
| ③ | 附加字段 point_id / pixel_row / pixel_col / x_32648 / y_32648               | 已加入 shp+csv                                  | ✅ 认可（A 侧树模型可用 x/y 或直接 rasterio 采样） |
| ④ | csv 副本与主件同序命名（指导原文写 `{period}_samples_v1_B.csv` 期次在前） | 统一为 `samples_{period}_v1_B.csv`            | ✅ 认可统一命名                                 |
| ⑤ | 每类配额 120、候选冗余 1.3                                                  | 已按此执行                                      | ✅ 认可，不需加密                               |
| ⑥ | JM 只报告不设阈值                                                           | 按此执行                                        | ✅ 知悉；植被—农田为最弱类对，交 N3 关注        |
| ⑦ | 波段顺序 NDBI/MNDWI                                                         | B 侧代码曾与交付物相反                          | ✅ **方案一**：A 交付物正确，B 改 3 处 + 防回归用例（22 passed） |

---

## 五、验收标准对照（指导 §5，当前状态）

| #    | 标准                                                 | 状态                                                                                                                                                                                                                                                                                                                      |
| ---- | ---------------------------------------------------- | ------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------- |
| F-1  | 字段齐全、class_name/split/period 取值合法           | 🟡 代码与测试已锁定，待定稿数据复核                                                                                                                                                                                                                                                                                       |
| F-2  | 每类 ≥100、valid 每类 ≥30                          | 🟡 测试已验证 120→84/36 划分，待真实样本                                                                                                                                                                                                                                                                                 |
| F-3  | 每期独立、分层 7:3、seed=42                          | ✅ 模块与测试锁定（跨期混分会显式报错）                                                                                                                                                                                                                                                                                   |
| F-4  | 最小间距 ≥2 像元实测复核                            | ✅ 候选点生成实测（60 m / 30 m），测试含 pdist 校验                                                                                                                                                                                                                                                                       |
| F-5  | 命名 samples_{期}_v1_B、位置 data/sample/、ASCII     | ✅                                                                                                                                                                                                                                                                                                                        |
| F-6  | 点落区界内且 14 波段非 -9999                         | ✅ 候选点阶段已保证（掩膜∩区界）；定稿导出时 `n2_finalize.py` 自动复核留痕。干跑 2021 演示：480 点中 0 个含无效像元                                                                                                                                                                                                    |
| F-7  | JM 报告齐全、只报告不设线                            | 🟡 代码与测试就绪（`src/sample/jm.py` + `tests/test_jm.py` 16 项）；最终 `result/accuracy/jm_*_v1_B.csv` 待判读后生成。D8 只报告不设阈值                                                                                                                                                                            |
| F-8  | pytest 全通过 + 冒烟静默退出码 0                     | ✅ **187 passed / 4 skipped**（2026-11-27 全量，含波段防回归用例实际执行）；`python -m src.sample.sampling` 与 `python -m src.sample.jm` 双冒烟退出码 0                                                                                                                                                                                   |
| F-9  | 无 print 验证、pathlib、GEE ID 不硬编码、无凭据      | ✅（scripts 内打印属运行日志，非 src 验证）。**工程修正**：驱动 `load_labeled` 改用 `pd.to_numeric` 解析 `final_label`——避免部分空行使整列变 float（`1`→`1.0`）被 `isin({"1".."4"})` 误过滤（1992 期部分填写时的典型坑，已由 `tests/test_n2_finalize.py::test_load_labeled_filters_invalid` 覆盖） |
| F-10 | 交接 = 文件 + ReadMe + 版本号，A 三项检查 + 电子签署 | ✅ A 已验收「有条件通过」（2026-11-27）：三项硬检查通过、4 项闭环完成、双方电子签署齐备、第 4 次纪要双方签署生效；`N2` tag 待 A 出具「通过」结论后打 |
