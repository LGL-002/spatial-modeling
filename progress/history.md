# 执行历史（按时间倒序）

## 2026-12-07　N4 启动包副本与 zip

- 新建 `docs/N4启动文件/N4_start_package_v1_A/`，按 N4 交接清单复制 45 个文件，保留项目相对路径；副本合计 198,683,271 字节。
- 打包 `docs/N4启动文件/N4_start_package_v1_A.zip`：45 个文件条目，184,983,981 字节，MD5 `905d6eab39723ba80ea1611af3d4b409`；条目路径统一为 `/`，无反向斜杠。
- 包内包含：AGENTS v7、N3 签收记录、第 6 次纪要、N3 交接清单、A-S4 与 1992 复核 ReadMe、两期 14 维堆栈与 ReadMe、两期 v1 样本与 ReadMe、15 份基线精度/混淆/重要性表、4 个 joblib 模型、3 份 1992 逐点复核 CSV。
- `.gitignore` 增加 `docs/N4启动文件/`，避免 185 MB 交付包误入 git；包本身未提交。
- 数据与模型副本保持原 MD5；未改动任何原件、精度表或已签署文件。

## 2026-12-07　N3 → N4 交接归档

- 新建 `docs/handoff/N3/`：归档 `readme_s4_v1_A.txt`、`readme_review1992_v1_A.txt`、`N3-签收_成员B_唐磊_2026-12-06.md`、`第6次小组讨论纪要_N3签收与1992城镇限制_2026-12-06.md` 四份签署件副本，均设只读。
- 新建 `docs/handoff/N3/readme_handoff_n3_v1_A.txt`，列明 N4 启动包：AGENTS v7、N3 签收与第 6 次纪要、A-S4 ReadMe、两期 14 维堆栈与 ReadMe、两期 v1 样本与 ReadMe、15 份 N3 基线精度/混淆/重要性表、4 个 joblib 模型（含跨版本提醒）、1992 复核辅助包；清单 MD5 f48aed2ccba04dd60da3db5b7449469b，已只读。
- N4 启动口径写入清单：同栈同划分同种子 42；训练集调参、验证集只评一次；记录 epochs/batch/lr/seed；2021 验证满分不外推；`samples_v2_B` 纹理实验不混入 N4；1992 城镇限制与 `1992_0360` 归 A-S5。
- 数据与 `*.tif` 被 `.gitignore` 排除，N4 启动包的数据部分需共享盘/网盘/压缩包交付；当前无 remote，N3 tag 仅在本地，推送待配置。
- 本轮仅新增归档文档与 history，不改动数据、模型、精度表或已签署原件。

## 2026-12-06　N3 收尾：第 6 次纪要、AGENTS v7、提交与 tag

- 新建 `docs/meetings/第6次小组讨论纪要_N3签收与1992城镇限制_2026-12-06.md`，固化 N3 有条件签收、1992 城镇 UA=71.4% 已知限制、不补点/不发 samples v2、A-S5 独立核查与 v2 触发条件。
- `AGENTS.md` 升 v7：更新生效日期、§五 N3 状态为“有条件签收、N4 可启动”，§九变更记录补 v7。
- 创建 N3 提交 `c7d3769`：51 个文件，新增 3,448 行、删除 4 行；覆盖 A-S4 代码、测试、日志、4 个 joblib 模型、15 份精度/混淆/重要性表、1992 复核辅助包、N3 签收记录、第 6 次纪要与 AGENTS v7。
- 创建 annotated tag `N3`（对象 `765e0d6`），指向提交 `c7d3769`；N0、N1、N2 三个 tag 保持不变。
- `git push` 失败：本地无 remote，返回 `fatal: No configured push destination`；配置远端后需执行 `git push origin main --tags`。
- 工作区剩余未提交项为无关文件：`docs/答辩口稿_成员A_贺靖洋_v1_2026-11-25.docx` 删除、`docs/01工程实践3 过程检查2记录表-贺靖洋-2026-12-04.docx`、`docs/第一次过程答辩.docx`、`docs/判读文件.zip`，未纳入 N3 提交。
- N3 本地完成；N4 已具备启动条件，但推送与远端 tag 仍未完成。

## 2026-12-06　N3 签收（成员B 有条件接收）

- 成员B 出具 `docs/N3-签收_成员B_唐磊_2026-12-06.md`：6 个复核文件 MD5 与两份 ReadMe 一致；N3 按 A-S4 v1 有条件接收；双方电子签署日期 2026-12-06。
- 签收结论：1992 城镇 UA=0.714286 属 30 m Landsat 5 在村镇—农田过渡带的类间光谱重叠，非批量标签错误；不补点、不发 samples v2；该 UA 作为已知限制写入精度报告与 N5 模型对比说明。
- 12 个城镇—耕地错分点 `final_label` 与 `prelabel` 全部一致，无人工改判；4 点 `prob_margin<0.2`；`1992_0360` 为 AI 辅助标签（`AI_auto_cropland:rebalance`），列入 A-S5 优先复核清单。验证集 12 点不改标签、不针对验证集重训或调参。
- 后续：A-S5 按类分层抽 50—100 点，与 N2 480 点保持 ≥100 m 间距，不复用原 144 验证点；单独抽城镇概率 0.4—0.7 或 `prob_margin<0.2` 的过渡带像元，输出城镇 UA/PA 与 Wilson 95% 置信区间，与 71.4% 并列报告。
- N6：B 用 RF v1 分类图与“最小斑块/邻域众数滤波”后处理图分别统计 1992→2021 扩张量，报告区间与差异来源。
- samples v2 触发条件：独立核查后城镇 UA 的 95% 置信区间上限仍显著低于 75%，且误差集中于过渡带碎斑；v2 须在训练集侧补纯净点并重新独立划分验证集，由 A 重跑 S4-4 发 v2，不覆盖 v1。
- A 侧记录：`progress/task-A-S4.md` 勾选按 2026-12-06 确认结果代填；`progress/history.md` 追加本记录。
- 未执行 git commit、push 或 N3 tag；第 6 次纪要待双方确认后固化“不补点 + 限制记录”裁决。

## 2026-12-05　A-S4 执行（N3）

- 依据 `progress/guidance/A-S4-guidance.md` 完成 S4-1 至 S4-9：参数表、数据装载与校验、特征诊断、RF 两期、XGBoost 2021、Stacking 2021、测试与冒烟、ReadMe 与 MD5。
- 数据核对：两期各 480 点，train 336/valid 144，每类 84/36；抽样点 NoData=0；像元中心与 x/y 最大偏差 0.000000 m。
- 最优参数：RF 1992 为 300 树、max_depth=10、min_samples_leaf=1；RF 2021 为 300 树、max_depth=None、min_samples_leaf=1；XGBoost 2021 为 300 树、learning_rate=0.05、max_depth=3、subsample=0.8；Stacking 使用上述 RF/XGB 参数，SVM 为 RBF、C=1.0，元学习器 LogisticRegression(C=1.0)。
- 验证集结果：1992 RF OA=0.819444、Kappa=0.759259；2021 RF、XGBoost、Stacking 均为 OA=Kappa=1.000000。
- 指标口径修正：首次运行把 `precision_recall_fscore_support` 返回的 precision/recall 顺序误当作 PA/UA，已将 PA 改为 recall、UA 改为 precision 并重跑；当前精度表与混淆矩阵一致。
- 1992 城镇专项：PA=0.833333、UA=0.714286；8 个耕地验证点被判为城镇、4 个城镇点被判为耕地，城镇—耕地光谱混淆仍在；建议成员B 评估补点或发布 samples v2，未改动 N2 v1 原件。
- 2021 验证集四类完全可分，三组模型均为满分；训练集 JM 接近 √2，已在 ReadMe 中作为样本可分性与泛化限制说明，不外推为全图精度。
- 测试与复核：`pytest tests -q` 64 passed；三个模块冒烟退出码 0；`src/models/s4_verify.py` 复核通过；MD5 见 `log/A-S4_verify_v1_A.txt`。
- 交付物：4 个 joblib 模型、15 份精度/混淆/重要性表、`result/classify/readme_s4_v1_A.txt`，均已设只读；未执行 git commit 或 push。
- 待办：成员A 确认 `progress/task-A-S4.md` 勾选；成员B 决定 1992 城镇/耕地是否补点或发 samples v2，并完成 N3 电子签收。

## 2026-12-05　A-S4 指导文件代拟

- 新建 `progress/guidance/A-S4-guidance.md`，按 AGENTS v6 第六节第 5 条要求含七节：任务目标、前置依赖、资料清单、步骤拆解、验收标准、执行约束、审核记录。
- 依据约定 v3 §4.3/§6/§7/§8、总体设计方案 r3 §4.2、分工指南 v6 §6.2 代拟；模型范围暂定 RF 两期、XGBoost/Stacking 2021，调参建议训练集 5 折 CV，Stacking 重要性建议置换重要性，均标注待 S4-1 拍板。
- 模型文件格式按成员A 拍板采用 joblib：`model_rf_1992_v1_A.joblib` 一类。
- 指导文件待成员A 确认后生效；本轮未创建代码、未运行训练、未改动数据。

## 2026-11-27　N2 提交与 tag

- 创建提交 `abbc451`：41 个文件，新增 8,749 行、删除 6 行；覆盖 N2 交接包、验收记录、第 5 次纪要、约定 v2/v3、AGENTS v6、对接流程 v6、分工指南 v6、JM 结果与 progress。
- 创建 annotated tag `N2`，指向 `abbc4512b6974a975dd487fb734e349b012f6eed`；`N1` 保持 `bbd1b0e`，`N0` 未动。
- push 未执行：本地仓库未配置 remote（`git remote -v` 为空，`git push` 返回 fatal: No configured push destination）；配置远端后执行 `git push origin main --tags`。
- 数据文件与样本 MD5 未变；`data/sample/` 按 `.gitignore` 不入库，JM 四个 csv 已入库。

## 2026-11-27　约定 v3 与 AGENTS v6 固化

- 新建 `docs/数据与接口约定_v3.docx`：§6.1 补注 `class_name` 采用英文 urban/vegetation/cropland/water，中文名仅用于报告与制图显示；§7 命名顺序按示例表分两类；版本表、签署表、待办表与变更记录同步；v3 全文待 B 核对。
- `AGENTS.md` 升 v6：标题与生效日期、上位文件改指约定 v3、§二新增样本字段行、§八裁定顺序引用 v3、§五 N2 状态改为“通过验收并打 tag”、变更记录补 v6。
- 对接流程与分工指南升 v6：节点进度改为 N2 已打 tag、N3 已启动；AGENTS 与约定引用更新。
- `docs/N2-验收_成员A_贺靖洋_2026-11-27.md` 结论改为“通过”，第八节 class_name 固化项改为已解决，并同步 `docs/handoff/N2/` 归档副本。
- 下一步执行 git commit 与 `N2` tag；`N1` tag 保持 bbd1b0e 不动。

## 2026-11-27　文档遗留事项处理（第 1、2 项）

- 纪要编号：`docs/meetings/第4次小组讨论纪要_N2验收与约定修订_2026-11-27.md` 更名为 `第5次小组讨论纪要_N2验收与约定修订_2026-11-27.md`，文内标题同步改为“第 5 次”；2026-11-19 的第 4 次纪要（电子签署）保持不变。
- 引用同步：`readme_samples_v1_B.txt` §八② 的纪要路径改为第 5 次，`data/sample/` 与 `docs/handoff/N2/` 两个只读副本同步替换。
- 约定 §7：在 `docs/数据与接口约定_v2.docx` 中改写命名条款，明确按示例表分两类执行——影像与特征堆栈“期次_要素_版本_负责人”，样本、模型权重、分类结果、精度与统计表“要素_期次_版本_负责人”；文末追加“v2 补注（2026-11-27）”。
- 同步澄清：`AGENTS.md` §二文件命名行、对接流程 v5 §二命名段一并改为上述两类口径，消除与约定 §7 的冲突；分工指南无需改动。
- 验收记录：`docs/N2-验收_成员A_贺靖洋_2026-11-27.md` §四① 与第八节更新为“已解决”，并同步到 `docs/handoff/N2/` 归档副本。
- 剩余遗留：`class_name` 英文例外待约定 v3 与 AGENTS 下一版本固化；不影响 N3 启动。
- 未执行 git commit、tag 或 push；数据文件与样本 MD5 未变。

## 2026-11-27　N2 二次验收通过

- 成员B 补交签署件：回执 §五、ReadMe §十、波段说明 §五均为“唐磊（电子签署）2026-11-27”；新增 `docs/meetings/第4次小组讨论纪要_N2验收与约定修订_2026-11-27.md`（后于同日更名为第 5 次），双方电子签署。
- A 复核 4 项闭环：① B 电子签署完成；② `class_name` 由纪要 §二裁决采用英文，ReadMe §七/§八② 同步；③ ReadMe 新增“160/类有效池抽 120/类 = 480/期”与 2021 改判 5→2 的裁剪清空说明；④ ReadMe §四末如实说明 1992 期 303 人工锚点 + 337 AI 补标、2021 期 640 AI_keep，并列出每期每类 20 点抽检的非阻塞方案。
- 最终结论由“有条件通过”改为“通过”：三项硬检查全部通过，4 项闭环完成，N2 具备打 tag 条件；`N2` tag 未执行，待组长明确指令，`N1` tag 未移动。
- 归档更新：`data/sample/readme_samples_v1_B.txt` 替换为补签版（MD5 6d85d818b3a3ed5d9b84c1ccf82de8b5）并保持只读；交接包内 root 与 docs 两份波段说明同步为补签版（MD5 e2dcebb09c1c40933c2959549397fb26）；新建 `docs/handoff/N2/` 归档回执、ReadMe、波段说明与验收记录四件，均只读。
- 文档更新：`docs/N2-验收_成员A_贺靖洋_2026-11-27.md` 增第八节闭环复核并改结论“通过”；AGENTS.md 第五节 N2 状态改为“已通过验收、tag 待指令”；对接流程与分工指南升 v5。
- 遗留文档事项（不影响结论）：2026-11-27 纪要编号与 2026-11-19 第 4 次重复（建议改第 5 次）；约定 §7 正文与示例表命名顺序矛盾（建议 v3 统一）；`class_name` 英文例外待约定 v3 与 AGENTS 下一版本固化。
- 数据文件、样本 MD5 与只读状态未变；未执行 git commit、tag 或 push。

## 2026-11-27　N2 交接验收与归档

- 成员B 于 2026-11-26 交付 N2 样本工程交接包；成员A 完成三项接收检查与独立复算，结论“有条件通过”。
- 三项检查：两期 shp 均为 EPSG:32648 且点落区界内；字段顺序、类别编码、period/split 合法；每期 480 点、每类 120（train 84/valid 36），14 波段均非 -9999，pixel_row/col 像元中心与 x/y 误差小于 1 mm，最小间距 60.000 m/33.541 m；JM 矩阵对称、对角 0、值域 [0,√2]。
- 独立复算：480/480 样本与 review 的 final_label 一致，无重复点；1992 改判 25 处与 ReadMe 一致；按 review 中 160/类有效池复算 JM，两期 12 个类对与 B 矩阵 6 位小数完全一致。
- 归档：15 个文件复制到 `data/sample/`，4 个 JM csv 复制到 `result/accuracy/`，MD5 与交接包原件逐字节一致，19 个文件已设只读；原始交接包保留在 `docs/N2-交接_成员B_唐磊_2026-11-26/`。
- 验收记录：新建 `docs/N2-验收_成员A_贺靖洋_2026-11-27.md`，逐项记录三项检查、七项确认回复、关注项与 N3 启动意见。
- 待闭环 4 项：B 补电子签署；`class_name` 英文与约定 r5 §6 中文的裁决；ReadMe 统计口径更正（2021 改判 5 处中 3 处疑被裁剪清空、“480 点/期，四类各 160”表述）；1992 期 337/640、2021 期 640/640 带 AI 辅助备注，需 B 说明人工核检范围并修正“AI 不参与判读”表述。
- 关注项：1992 城镇类 120 点 NDVI 中位 0.508、NDBI 全为负、NDBI>0 占比 0%，与 2021 城镇光谱差异明显；A-S4 训练后重点核查 1992 城镇类 PA/UA，必要时由 B 发样本 v2。
- 结论：N3 可启动，A-S4 输入固定为 `data/sample/samples_{1992,2021}_v1_B.csv`；N2 正式签认与 tag 待 4 项闭环，不移动 N1 tag。
- 环境提示：直接调用 `D:\Anaconda\envs\lqy_rs\python.exe` 时 numpy `dot`/`linalg` 会触发 0xc06d007f，改用 `conda run -n lqy_rs` 后正常；RF、XGBoost 直接调用可用，A-S4 统一用 `conda run` 规避。

## 2026-11-19　按实际进度同步文档

- AGENTS.md 第五节：N1 状态改为已完成并打 tag，N2 进行中，N3—N7 未开始。
- 对接流程与交接节点升 v3：节点表后补节点进度；N1 进入条件全部关闭并新增 B 签收行；新增 N1 完成情况表（影像、堆栈、边界 v2、接收检查、签署、tag）；N0 表与协作规则引用 AGENTS v5；补 v2 约定注记与版本变更记录。
- 双成员分工与执行指南升 v3：补 A-S1—A-S3 已完成、B-S1/B-S2 进行中；requirements.in 顶层声明口径；AGENTS v5 引用；新增版本变更。
- 数据与接口约定 v2 补注版：3.2 补 2021 期选景例外，3.5 补 Brovey 指数口径、截断与三项工程处理；版本表、签署表、待办状态、v2 变更记录更新；B 对 v2 全文确认待补，异议发 v3。
- N1 回执附注补 N1 tag 已执行（bbd1b0e）。
- 数据文件、MD5、只读状态未变；本轮文档更新尚未提交 Git。

## 2026-11-19　N1 提交与 tag

- 创建 N1 提交 `bbd1b0e`：64 个文件，新增 27,743 行、删除 27 行；覆盖 A-S2/A-S3 脚本与日志、两份 ReadMe、14 维堆栈说明、街道边界 v2、第 2/3/4 次纪要、N1 回执、AGENTS v5、pytest 与 tests/。
- 大体积 tif 按 `.gitignore` 不入库；`readme_s2_v1_A.txt` 与 `readme_s3_v1_A.txt` 以强制添加方式入库，保证交接说明随 tag 固化。
- 创建 annotated tag `N1`，消息为“影像与特征节点，两期影像与 14 维特征堆栈交付，成员B 电子签收”；`N0`、`N1` 两个 tag 并存，工作区干净。
- 本提交只含文档、脚本与证据日志，不改变任何数据文件、MD5 或只读状态。

## 2026-11-19　签署方式改为电子签署

- 成员A 与成员B 商定：取消所有打印纸质件与手写签名步骤，交接物与纪要一律以电子签署为准。
- 新增 `docs/meetings/第4次小组讨论纪要_2026-11-19.docx`，固化四条决定：电子签署生效、适用范围、N1 tag 前置调整、不影响数据与 MD5。
- 已同步：`readme_s2_v1_A.txt`、`readme_s3_v1_A.txt` 签署栏改为“电子签署生效”并写明取消纸质与手写签名，文件保持只读；A-S3 参数表复核栏改为“电子签署”；N1 回执追加附注，废止第一节“正式生效需手写签名”与第五节“手写签名”项；AGENTS.md 升 v5，第五节新增电子签署规则。
- 影响：N1 tag 的前置条件只剩 commit 与 tag 本身；三份签署件与两份纪要的电子签署即为最终签署；数据文件、MD5 与只读状态不变，无需重新导出或重算。
- 历史记录中的“手写签名”待办为当时状态，已被本决定取代，旧记录不回改。

## 2026-11-19　N2 启动判断

- 结论：N2 可立即启动。N1 电子签收链已闭环（B 三项检查与 MD5 通过、两份 ReadMe 与参数表已签、街道边界 v2 签收），B 已持有 `data/feature/` 两期 14 维堆栈；手写签名与 N1 tag 为并行收尾项，按此前约定不阻塞 N2。
- B 侧 N2 输入与口径：以 `data/feature/` 两期堆栈为唯一输入，按约定第六节每期独立分层 7:3、random_state=42、每类不少于 100、验证集每类不少于 30、最小间距 2 像元，输出 `samples_{期次}_v1_B.shp` 与采样说明。
- A 侧并行事项：打印签署 3 份签署件与 2 份纪要；收 B 扫描件后归档；双方签齐后 commit 并打 N1 tag；准备 N2 样本质量复核清单。
- 技术澄清：B 称“PROJCS 层无 AUTHORITY[EPSG,32648]”与 A 交付原件不符——A 侧 `to_wkt()` 末尾含该 authority（WKT 长 598，32648 位于第 590 字符）；B 侧 `to_epsg()` 返回 None 更可能来自 GDAL 3.10.3 解析差异或检查了非 A 原件。结论“数据无问题、用 pyproj 兜底”仍成立，不阻塞 N2。
- 文档同步：B 聊天中的 AGENTS.md 文件卡显示“综合版 v3”，与已归档 v4 内容不一致，待 B 确认唯一版本；不影响 N2 启动。

## 2026-11-19　A-S4 前置：tests/ 与 pytest 补齐

- 该待办不依赖成员B 交付物，属 A 侧本地环境工作，现已关闭。
- 在 `lqy_rs` 安装 pytest 9.2.0，附带 iniconfig 2.3.1、pluggy 1.7.0；新建 `requirements.in` 顶层声明，`requirements.txt` 与 `docs/env_versions.txt` 同步登记三个版本。
- 新建 `tests/conftest.py` 与 `tests/test_s3_features.py`，13 项用例覆盖正常场景（14 维顺序、指数定义、拉伸参数）、边界条件（2021 缺融合影像）与异常输入（5 组未知期次），全部不依赖 GEE、网络与真实数据。
- 验证结果：`pytest tests -v` 13 passed；`python tests/test_s3_features.py` 13 passed；`python src/gee/s3_features.py` 纯断言冒烟块退出码 0。
- `src/gee/s3_features.py` 补纯断言 `__main__` 冒烟块；`.pytest_cache/` 加入 `.gitignore`。
- 适用边界：A-S2/A-S3 已完成验收的脚本不追溯重构；A-S4 起新模块按第七节随代码同步生成测试。

## 2026-11-19　AGENTS.md 升级 v4 归档

- 成员B 提交 v4（定稿 2026-11-16），新增第七节测试与质量规范（禁 print 验证改 assert 与 logging、tests/ 必备用例、三类覆盖、parametrize + 种子 42、`__main__` 冒烟块、pytest 运行方式、requirements.in 声明），目录表补 tests/，原七八节顺延；成员A 归档接收，本地 AGENTS.md 已更新。
- 归档时修正两处自洽性：标题"综合版 v3"改为 v4（与变更记录一致）、生效日期行补 v4 定稿与归档信息；实质内容与 B 原文一致，未增删条款。
- 适用口径（待双方下次纪要确认）：第七节自 A-S4 起执行，已完成验收的 A-S2/A-S3 脚本不追溯重构；requirements.in 为新增依赖的草稿源、编译后仍进 requirements.txt（唯一声明源），与环境规则第 1 条兼容。
- 待办：本地 `tests/` 目录未建、requirements.txt 未含 pytest，A-S4 开工前按第七节补齐；pytest 版本登记 docs/env_versions.txt。

## 2026-11-19　A 侧对成员B 三项确认的回复

- ① 三份签署件与两份纪要无异议：此前逐份 diff 显示技术正文零改动、仅追加签署与接收检查记录，电子确认链闭环，A 侧确认生效。
- ② 街道边界 v2 三项检查结论认可：A 侧复算 shp MD5 `036daceb89cb3480f9426f892998198e`，与 B 回执登记逐字节一致。
- ③ 签名安排：成员A 尽快打印签署 3 份签署件与 2 份纪要；双方手写签名归档后执行 `git tag N1`；N2 样本工程不等 tag，B 即可以 `data/feature/` 两期堆栈为输入启动。
- 技术澄清：B 报告的 `to_epsg()` 返回 None 在 A 侧原件上不成立——四份文件（两期堆栈 + 两期影像）实测 `to_epsg()=32648`、WKT 含 AUTHORITY 节点（GDAL 3.12.3 + rasterio 1.4.4）；差异待 B 用 A 交付原件复核，若复现属 GDAL 3.10.3 解析差异，B 侧判 CRS 用 pyproj 兜底即可，A 侧脚本不改。
- Drive 文件夹统一为 `GEE_LQY`（成员B 建议、成员A 确认）：`src/gee/s2_export.py` 与 `src/gee/s3_export.py` 的 DRIVE_FOLDER 常量已改，自下一次导出（A-S5）生效；历史文件仍在 Drive/lqy_task3，下载脚本按文件名搜索不受影响。
- 代理端口提醒收到：A 侧运行前确认当前端口（config_local.json 机制）。

## 2026-11-19　N1 成员B 签收与归档

- 成员B 返回 6 份文件，逐份 diff 核对：三份文本（readme_s2、readme_s3、A-S3 参数表）仅追加签署结论与接收检查记录，技术正文零改动；两份纪要电子补签"同意"；回执为新增交接记录。
- 归档完成：readme_s2_v1_A.txt（data/processed/）、readme_s3_v1_A.txt（data/feature/）覆盖后重新锁定只读；第 2、3 次纪要覆盖 docs/meetings/；参数表覆盖 progress/；回执存 docs/N1-回执_成员B_唐磊_2026-11-19.md。
- B 三项检查全通过（坐标系、波段顺序、值域/NoData），云残留目视复核通过，MD5 与登记逐字节一致；街道边界 v2 签收通过（shp MD5 036daceb89cb3480f9426f892998198e）。
- B 侧知悉事项：GEE 导出 GeoTIFF 的 WKT 缺 EPSG authority 码，rasterio 的 to_epsg() 返回空，下游判 CRS 须用 pyproj 兜底；B 侧导出闭环已在 spatial-modeling-513506 端到端验证通过；建议统一 Drive 文件夹名 GEE_LQY。
- 未闭环项：手写签名（成员B 线下补签 3 份签署件与 2 份纪要）、git tag N1（待手写签名归档后执行）、A 侧代理端口运行前确认（AGENTS 三.4 遗留提醒）。
- 注意：回执引用 AGENTS.md v4 与 progress/guidance/N1-signoff-guidance.md，本地仓库为 v3 且无该 guidance 文件，B 侧流程文件版本待双方同步。

## 2026-11-19　A-S3-10 交接收尾

- 登记 MD5：1992 `81f86998395e647745a64e4b8f7335e3`、2021 `46ec56536dafca13807089829dde8fc0`，写入 ReadMe 第一节；下载时已按字节数与 Drive 副本校验一致。
- 两份 tif 与 `readme_s3_v1_A.txt` 三份文件设只读；ReadMe 交接状态更新为已锁定，成员A 签署 2026-11-19，成员B 待签。
- 建立 `progress/task-A-S3.md`，S3-1 至 S3-10 十步全部完成并逐项标注依据日志。
- A-S3 全部完成，N1 交付物（两期影像、14 维堆栈、ReadMe）齐备；接收方三项检查（坐标系、波段、值域/NoData）由成员B 签字时执行。

## 2026-11-19　A-S3-2 至 S3-9 十四维特征堆栈

- S3-2：四个指数按约定 4.1 计算，90 m 抽样自检全部落在 [-1,1]；1992 期指数有效 100.00%，2021 期 99.72%。日志 `log/A-S3_indices_v1_A.txt`。
- S3-3：NIR 按 0—0.5 量化到 0—31；`glcmTexture({size: 1, average: true})` 取 `NIR_contrast`、`NIR_ent`、`NIR_idm`、`NIR_var`。首次自检发现 `setDefaultProjection` 不锁定计算网格：90 m 统计会把 GLCM 重算为 90 m 窗口，对比度均值 5.4647，而 30 m 网格为 3.4832；改用 `reproject` 固定 30 m 后，自检 1992 对比度均值 3.3077、2021 3.8957。
- S3-4：2021 期纹理在 30 m 计算后按 GEE 默认最近邻输出到 15 m；实测 `resample('nearest')` 报 `Invalid interpolation mode`，最近邻不能显式传参。
- S3-5：两期 14 波段按 1—14 顺序组装，波段名与约定 4.2 一致；日志 `log/A-S3_stack_v1_A.txt`。
- S3-6：两轮提交后导出完成，Drive 文件 1992 期 38.4 MB、2021 期 154.0 MB。
- S3-7：下载到 `data/feature/`，两份 tif 合计 192.4 MB。
- S3-8：本地校验 2/2 通过；CRS 均为 EPSG:32648、14 波段、float32、30/15 m、NoData -9999，14 波段掩膜一致；有效像元 1992 期 65.09%、2021 期 64.69%。日志 `log/A-S3_verify_v1_A.txt`。
- S3-9：`data/feature/readme_s3_v1_A.txt` 完成，逐列写明来源、窗口与量化参数；MD5、只读与签字留待 S3-10。
- 参数表 `progress/A-S3_params_v1_A.md` 已同步 `reproject` 与默认最近邻两条实现修正。

## 2026-11-19　A-S3-1 四项参数拍板

- 成员A 拍板四项参数：NIR 拉伸 0—0.5；GLCM 调用 `glcmTexture({size: 1, average: true})`，四项映射为 `NIR_contrast`、`NIR_ent`、`NIR_idm`、`NIR_var`；特征栈 NoData 取 -9999；2021 期纹理最近邻重采样到 15 m。
- 证据脚本 `src/gee/s3_params_probe.py` 实测：`average: true` 输出 18 个纹理波段，`average: false` 输出 72 个方向波段；浮点输入报错，要求 32 位及以下整型；两期 30 m NIR 在 0.5 上界下仅 2021 期 19 个像元饱和（0.0030%），1992 期无饱和。
- 参数表 `progress/A-S3_params_v1_A.md` 落盘，含四项决定、执行口径、后续步骤约束与 MLA 依据；证据日志 `log/A-S3_params_v1_A.txt`。
- 口径冲突处理：截图 S3-3 的 `glcmTexture(3)` 按约定 4.2 的 3×3 窗口解释，GEE 实参取 `size=1`；若按字面 `size=3` 则为 7×7（210 m），不采用。
- S3-1 完成，成员B 待复核。

## 2026-11-19　A-S2-9 与 S2-10 收尾

- 成员A 确认保真达标，不启用回退方案。
- 编写 `data/processed/readme_s2_v1_A.txt`，含文件清单、波段来源与量化、共同参数、各文件溯源、Brovey 三项工程处理、验收实测值、已知限制、交接签署。
- 登记 MD5：1992 `431de0b3…`、2021 30 m `54ee2c8d…`、2021 15 m `d9bbd93d…`。
- 三份 tif 与 ReadMe 已设只读；ReadMe 中成员A 签署 2026-11-19，成员B 待签。
- guidance 交付物表中的 ReadMe 名称同步为 `readme_s2_v1_A.txt`。
- A-S2 十一步全部完成。

## 2026-11-19　A-S2-8 保真验收

- `src/s2_fidelity.py` 把 15 m 融合影像双线性重采样到 30 m 网格，在 618,413 个共同有效像元中筛出 600,424 个稳定像元，按 seed=42 抽 500 个。
- NDVI：r=0.9850，均值偏差 −0.75%；NDBI：r=0.9708，均值偏差 +2.50%，均过 r≥0.95 与 |偏差|≤5% 门槛。
- 验收结论通过，无需回退 Gram-Schmidt。
- 实现注意：本机 BLAS 多线程在 `np.corrcoef` 处崩溃，改为手算 Pearson 并限制单线程。
- 日志 `log/A-S2_fidelity_v1_A.txt`。

## 2026-11-19　A-S2-5 至 S2-7 导出、下载与校验

- 首轮导出后发现两处缺陷：`clip` 使用外接框而非区界面，边界外仍有数据；无效值实际为 NaN 而非 −9999。
- 修正 `load_region()` 为区界面几何，`prepare()` 统一为 float32；删除 Drive 旧文件后重新导出三份。
- 第二轮导出体积 15.5 MB、16.5 MB、69.0 MB；下载后覆盖本地旧文件，合计 101 MB。
- 本地校验 3/3 通过：CRS 均为 EPSG:32648、波段 6、分辨率 30/30/15 m、float32、范围偏差 29.8 m 与 14.8 m 均在 1 像元容差内。
- 有效像元 65.0%，与区界 559.66 km² 占外接框 863 km² 的比例 64.8% 吻合，证明边界裁切生效。
- 数值与 GEE 自检一致：1992 BLUE 0.0559、2021 BLUE 0.0516、融合 BLUE 0.0561。
- 日志：`log/A-S2_export_v1_A.txt`、`log/A-S2_download_v1_A.txt`、`log/A-S2_verify_v1_A.txt`。

## 2026-11-18　A-S2-4 Brovey 融合

- `src/gee/s2_brovey.py` 完成 2021 期融合：PAN 取 `LC08/C02/T1` 两景 B8 中值合成，增益 2.771，分母下限 0.02，PAN 与融合值均截断到 [0, 1]。
- 修正两处实现缺陷：`median()` 无默认投影导致 1 度网格退化；`where` 条件取反导致分母被整体替换。
- 融合结果 15 m、六波段、区内有效 99.89%；波段均值偏差 +7.81% 至 −7.36%。
- 保真预检：NDVI r=0.9856、偏差 −0.33%；NDBI r=0.9907、偏差 +0.58%，均过 0.95 与 5% 门槛。
- 裁决纪要：`docs/meetings/第3次小组讨论纪要_2026-11-18.docx`（指数口径与截断），成员A 已签、成员B 待签。
- `task-A-S2.md` 中 S2-4 已勾选。

## 2026-11-18　A-S2-3 掩膜与合成

- 建立 `src/gee/s2_compose.py`，提供 `mask_clouds()`、`build_composite()`、`load_region()`，供后续融合与导出复用。
- 掩膜位统一为 bit0 填充、bit1 膨胀云、bit3 云、bit4 云影、bit5 雪；反射率按 DN×2.75e-5−0.2 定标。
- 1992 合成：BLUE 均值 0.056、NIR 0.284，区内有效 99.81%。
- 2021 合成：BLUE 均值 0.052、NIR 0.218，区内有效 99.76%；BLUE 最小值 −0.117 属定标负值，未做截断。
- 日志 `log/A-S2_composite_v1_A.txt`；`task-A-S2.md` 中 S2-3 已勾选。

## 2026-11-18　2021 期选景裁决

- 议题：是否纳入 LC08_129039_20210426（整景云量 25.88%，区内有效 96.16%）。
- 裁决：纳入，2021 期按 20210205 与 20210426 两景中值合成。
- 纪要：`docs/meetings/第2次小组讨论纪要_2026-11-18.docx`，成员A 已签、成员B 待签。
- guidance 第七节已同步；约定 v1 保持只读，待 v2 固化该例外。
- `progress/task-A-S2.md` 中 S2-1 已勾选。

## 2026-11-18　A-S2-1 候选影像清单

- 运行 `src/gee/list_candidates.py`，产出 `log/A-S2_candidates_v1_A.txt`。
- 1992 期：时窗内 6 景，全部为 129/039，成像多边形覆盖率 100%，无缺幅；云量<8% 的 2 景为 1992-08-16（区内有效 98.44%）与 1992-09-01（区内有效 100.00%）。
- 2021 期：时窗内 4 景，全部为 129/039，覆盖率 100%；云量<8% 的仅 2021-02-05（区内有效 99.66%）。2021-04-26 整景云量 25.88%，但区内有效比例 96.16%，是否纳入待裁决。
- 覆盖率与有效比例在 90 m 网格估算，仅用于筛选判断。

## 2026-11-11　A-S2 开工前缺口补齐

- 建立 `requirements.txt`，版本取自 lqy_rs 实测：numpy 2.4.6、pandas 3.1.0、scipy 1.17.1、scikit-learn 1.9.1、xgboost 3.2.0、matplotlib 3.11.2、earthengine-api 1.7.50、geemap 0.37.2、google-api-python-client 2.201.0；GDAL 系仍由 conda-forge 安装。
- 建立 `progress/` 目录结构与 `progress/guidance/A-S2-guidance.md`。
- GEE 连通性验证通过：代理端口 7897，项目 gee-rs-lqy，`ee.Number(1).add(1)` 返回 2。
- 导出闭环验证通过：`src/gee/export_check.py` 完成 GEE 任务提交 → Drive 落盘 → 本地下载 → rasterio 校验四段，导出文件 `exportCheck_v1_A.tif` 为 EPSG:32648、31×31、3 波段、30 m、int16；同时验证 LT05 与 LC08 目录可达（不限时窗、云量<8%，分别 27 景与 17 景）。日志见 `log/A-S2_exportCheck_v1_A.txt`。
- 待办关闭情况：约定待办第 2 项（导出闭环）已有实测证据，可关闭；第 4、5 项随 A-S2 执行完成。
- 数据集核对完成（成员A 授权代签 guidance 第七节、代勾 S2-0）：
  - L5 L2 实测波段 SR_B1—B5、B7，无 SR_B6，语义映射与约定 4.2 一致。
  - L8 L2 实测无全色波段，Brovey 的 PAN 须取 `LANDSAT/LC08/C02/T1` 的 B8（15 m），跨产品来源写入 ReadMe。
  - QA_PIXEL 两期均存在，L8-9 位定义经 USGS 官方页面核实；1992 期只用 bit3/4/5 与 bit0。
  - 时窗景数：1992 共 6 景（云量<8% 仅 2 景）、2021 共 4 景（云量<8% 仅 1 景，2021-02-05），2021 单景问题待裁决。

## 2026-11-11　街道边界补充件（N1 前置）

- 以 OSM 获取 10 个乡级单元，接边缝隙按最近邻归并，总面积与区界 v1 一致（559.66 km²），`data/raw/longquanyi_town_v2.shp` 已设只读。
- 代理端口固定与街道补充件两项前置条件关闭。

## 2026-11-05　N0 节点

- 约定 r5 签署并只读锁定；边界 v1 登记 MD5 `f19bf76b9fc0caee917102160cc12730`；双方分工与执行步骤确认。
