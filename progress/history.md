# 执行历史 · progress/history.md

> 按时间倒序记录每轮任务的执行情况。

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
