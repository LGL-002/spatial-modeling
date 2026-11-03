# 工程实践III 任务3 · 双成员协作 AGENT.md（综合版 v2）

> 本文件由成员B 提交的 `AGENTS.md` 与 `WORK_BUDDY.md`（合并版）、成员A 的实际环境与《数据与接口约定 v1》（r3）合成。
> 生效日期：2026-11-03。适用对象：成员A、成员B，以及双方使用的任何 AI 执行者或方向指导者。
> 上位文件：《数据与接口约定 v1》（`docs/数据与接口约定_v1.docx`，r3）。本文件与上位文件冲突时，以上位文件为准。

---

## 一、项目与角色

- 研究区：成都市龙泉驿区，行政边界 v1 已入库并锁定。
- 任务：1992 与 2021 两期遥感影像分类，分析城市建设用地扩张。
- 成员A：负责区域锁定、两期影像预处理与融合、特征堆栈、样本质量把关、随机森林基线与结果留档。
- 成员B：负责样本工程、XGBoost 与 Stacking 升级、CVA 变化检测、街道统计与扩张分析、可视化统稿。
- 技术路线：GEE 为主、本地 Python 为辅。A 不使用桌面 GIS；B 可用 geemap 或 QGIS MCP 作辅助检查，但交付物必须能由 GEE 与 Python 复现。

## 二、已锁定约定（A、B 共同遵守）

| 项目 | 约定 |
| --- | --- |
| 坐标系 | EPSG:32648（WGS 84 / UTM zone 48N） |
| 分辨率 | 1992 期 30 m；2021 期 15 m（Brovey 融合，按约定 3.5 节验收） |
| 类别编码 | 1 城镇用地，2 植被，3 耕地，4 水域，0 未分类 / NoData |
| 精度分档 | 达标线 OA > 75% 且 Kappa > 0.70；目标线 OA ≥ 80% 且 Kappa ≥ 0.75，两档并列表述 |
| 特征堆栈 | 14 维，顺序按约定 4.2 节，A、B 共用同一份 |
| 样本划分 | 每期独立、按 class_code 分层，7 : 3，random_state = 42 |
| 模型归属 | A 的随机森林为基线组；B 独立训练 Stacking（RF + XGBoost + SVM），不复用 A 的模型对象，只共享特征堆栈与样本划分 |
| 文件命名 | 期次_要素_版本_负责人.ext；要素词一律 ASCII；交接物只读，修改发新版本 |
| 边界文件 | `data/raw/longquanyi_boundary_v1.shp`，单要素面，EPSG:32648，面积 559.66 km²，MD5 `f19bf76b9fc0caee917102160cc12730`，锁定后只读 |

要素词统一表：`sr`、`pan15`、`featureStack`、`samples`、`classify`、`confusionMatrix`、`accuracyReport`、`streetStats`、`expansionIndex`、`map_` 前缀。禁止使用中文要素词。

## 三、双机环境与兼容规则

| 项目 | 成员A | 成员B | 兼容处理 |
| --- | --- | --- | --- |
| Python 发行版 | Anaconda（`lqy_rs`） | Miniforge | 各自使用，不追求同版本 |
| Python 版本 | 3.11.18 | 3.10.22 | 均不低于 3.10，可接受 |
| 包管理 | conda-forge + pip | uv + conda-forge | 见下方三条规则 |
| GEE 项目 ID | `gee-rs-lqy` | `spatial-modeling-513506` | 各自认证，不共享配额 |
| 桌面 GIS | 不使用 | QGIS、geemap 可作辅助 | 交付物仍须 GEE + Python 生成 |

环境规则：

1. `requirements.txt` 是依赖声明的唯一来源，由成员A 依据 `docs/env_versions.txt` 维护并锁定版本；B 不得另建一份平行清单。
2. GDAL、rasterio、GeoPandas、pyproj、Fiona 属于二进制地理栈，统一用 conda-forge 或 mamba 安装；纯 Python 包（scikit-learn、XGBoost、geemap 等）由 uv 或 pip 按 `requirements.txt` 安装。任何一方都不得绕过清单直接 `pip install` 新增依赖。
3. GEE 项目 ID 不得硬编码。`src/gee/gee_init.py` 从环境变量 `GEE_PROJECT` 读取，未设置时读取本机 `config_local.json`；该文件加入 `.gitignore`，只在各自机器存在。
4. 脚本内路径一律使用 `pathlib` 并以项目根为基准，禁止出现 `D:\` 或 `E:\` 绝对路径；脚本应能由项目根目录直接运行。
5. 凭据、token、代理配置、本地缓存一律不入库。成员A 的 SOCKS5 代理端口会漂移，运行 GEE 脚本前先确认当前端口，端口号只写在本机环境变量中。
6. 环境变更后运行 `scripts/verify_env.py`，输出追加到 `progress/env.md`；该脚本由成员B 提供骨架，成员A 回填实测值。

## 四、目录与进度机制

```
docs/                 课程文件、约定文档、纪要（docs/meetings/）
data/raw/             原始边界与下载影像，锁定后只读
data/processed/       预处理与融合影像
data/feature/         14 维特征堆栈及 ReadMe
data/sample/          样本集与采样说明
result/classify|accuracy|analysis|map/
src/                  可复现脚本；GEE 初始化集中在 src/gee/gee_init.py
log/                  运行日志、冒烟测试输出
progress/guidance/    指导文件 {任务编号}-guidance.md
progress/task-*.md    步骤清单与打勾记录
progress/history.md   按时间倒序的执行历史
```

进度机制沿用成员B 的流程，A、B 一致执行：每轮只处理一个任务；先读指导文件第 3 节资料清单；资料缺失且标注“暂停等待”时停止并输出缺少资料清单；步骤清单不得擅自增删；打勾需本人确认；`history.md` 每轮追加。

## 五、交接与协作规则

- 交接节点：N0 约定与边界 → N1 影像与特征 → N2 样本 → N3 基线与 RF → N4 两期分类 → N5 精度 → N6 统计与专题图 → N7 报告。
- 每个交接物必须同时给出：文件本体、ReadMe（字段、波段、参数）、版本号。缺少 ReadMe 视为未交付。
- 接收方先做三项检查：坐标系是否为 EPSG:32648、波段或字段是否与约定一致、数值范围与 NoData 是否合理。三项通过才签字接收。
- 交接后原文件只读；需修改时由原负责人发布新版本号，并在 `progress/history.md` 记录原因与影响范围。
- 代码仓库尚未初始化，属 N1 前待办；初始化后交接节点打 tag，tag 名为 `N0`、`N1`……，不打 `final` 类标签。

## 六、AI 角色规则（执行者与方向指导者）

1. 执行者只按指定任务编号工作，每轮一项；不得自行拆解或跳步。
2. 执行者先核对资料清单，全部齐全才生成步骤清单；有缺失且要求暂停时，输出“缺少资料，暂停执行”，不得猜测。
3. 生成步骤清单后先请求确认，确认后才创建文件或执行命令。
4. 方向指导者只写指导文件与验收标准，不替代执行者操作文件系统，不直接对执行者下指令。
5. 指导文件必须含七节：任务目标、前置依赖、资料清单、步骤拆解、验收标准、执行约束、审核记录。
6. 涉及 GEE 数据集标识、波段名、投影参数时，先标注“需人工核对”，不得作为确定事实输出。
7. 未经明确要求，不执行 `git commit` 或 `git push`；不创建凭据文件，不改动锁定数据。
8. 审查结论统一用“通过 / 未通过 + 原因 + 下一步”。

## 七、冲突裁定顺序

课程任务说明 > 《数据与接口约定 v1》（r3）> 本文件 > 双方 AI 工具的默认习惯 > 个人判断。

出现冲突时先报告冲突点与依据，再由两人裁决；裁决结果写入 `docs/meetings/` 对应纪要，并在本文件下一版本中固化。

## 八、变更记录

| 版本 | 日期 | 变更内容 | 变更人 |
| --- | --- | --- | --- |
| v1 | 2026-11-02 | 成员B 自用，合并 AGENTS.md 与 WORK_BUDDY.md | 成员B |
| v2 | 2026-11-03 | 合并成员A 的环境与约定，统一命名、依赖、GEE 项目读取与进度机制 | 成员A、成员B |
