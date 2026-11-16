# 工程实践III 任务3 · 双成员协作 AGENTS.md（综合版 v3）

> 生效日期：2026-11-05。适用对象：成员A、成员B，以及双方使用的任何 AI 执行者或方向指导者。
> 上位文件：《数据与接口约定 v1》（`docs/数据与接口约定_v1.docx`，r5）。本文件与上位文件冲突时，以上位文件为准。

---

## 一、项目与角色

- 研究区：成都市龙泉驿区，行政边界 v1 已入库、只读锁定（559.66 km²，MD5 `f19bf76b9fc0caee917102160cc12730`）。
- 任务：1992 与 2021 两期遥感影像分类，分析城市建设用地扩张。
- 成员A（贺靖洋，组长）：区域与影像锁定、GEE 预处理与 Brovey 融合、14 维特征堆栈、样本质量把关、随机森林基线与 XGBoost、Stacking 训练、精度评价与报告统稿。
- 成员B（唐磊）：样本工程、CNN 与 Transformer 深度学习进阶模型的训练推理与对比、CVA 变化检测、街道统计与扩张指数、专题图与报告章节。
- 技术路线：GEE 为主、本地 Python 为辅。A 全程不使用桌面 GIS；B 可用 geemap 或 QGIS 作辅助检查，但交付物必须能由 GEE 与 Python 复现。

## 二、已锁定约定（A、B 共同遵守）

| 项目 | 约定 |
| --- | --- |
| 坐标系 | EPSG:32648（WGS 84 / UTM zone 48N） |
| 分辨率 | 1992 期 30 m；2021 期 15 m（Brovey 融合，按约定 3.5 节验收） |
| 类别编码 | 1 城镇用地，2 植被，3 耕地，4 水域，0 未分类 / NoData |
| 精度分档 | 达标线 OA > 75% 且 Kappa > 0.70；目标线 OA ≥ 80% 且 Kappa ≥ 0.75 |
| 特征堆栈 | 14 维，顺序按约定 4.2 节，A、B 共用同一份 |
| 样本划分 | 每期独立、按 class_code 分层，7 : 3，random_state = 42 |
| 模型分工 | A：RF、XGBoost、Stacking；B：CNN、Transformer；五组模型同栈、同划分、同种子、同精度脚本 |
| 文件命名 | 期次_要素_版本_负责人.ext；要素词一律 ASCII；交接物只读，修改发新版本 |

要素词统一表：`sr`、`pan15`、`featureStack`、`samples`、`model_{模型}`、`classify`、`confusionMatrix`、`modelCompare`、`streetStats`、`expansionIndex`、`map_`。禁止中文要素词。

## 三、双机环境与兼容规则

| 项目 | 成员A | 成员B |
| --- | --- | --- |
| 发行版与环境 | Anaconda，`lqy_rs` | Miniforge，`spatial-modeling`（`E:\MiniForge\envs\spatial-modeling`） |
| Python | 3.11.18 | 3.10.22 |
| 地理栈 | GDAL 3.12.3、rasterio 1.4.4、GeoPandas 1.2.0、pyproj 3.7.2 | GDAL 3.10.3、rasterio 1.4.4、GeoPandas 1.1.4 |
| 机器学习 | scikit-learn 1.9.1、XGBoost 3.2.0 | scikit-learn 1.7.2、XGBoost 3.2.0 |
| 深度学习 | 无 GPU，仅读取结果 | PyTorch 2.13.0+cu126、torchvision 0.28.0+cu126 |
| GEE 项目 | `gee-rs-lqy` | `spatial-modeling-513506` |
| 依赖清单 | `docs/env_versions.txt` | `docs/env_versions_B.txt` |

环境规则：

1. `requirements.txt` 为依赖唯一声明源；GDAL、rasterio、GeoPandas 等二进制栈走 conda-forge，纯 Python 包按清单安装，不得绕过清单新增依赖。
2. GEE 项目 ID 不得硬编码，`src/gee/gee_init.py` 从环境变量 `GEE_PROJECT` 读取，本机缺省值写入 `config_local.json` 并加入 `.gitignore`。
3. 脚本路径一律用 `pathlib` 相对项目根，禁止出现 `D:\` 或 `E:\` 绝对路径。
4. 凭据、token、代理配置与缓存不入库；A 的 SOCKS5 端口会漂移，运行前确认当前端口。
5. 深度学习权重（`.pt`）不进 Git 历史，按命名交付到 `result/classify/`，必要时以网盘链接随 ReadMe 提供。
6. 环境变更后更新对应版本清单，并在 `progress/env.md` 追加记录。

## 四、目录与进度机制

```
docs/                 课程文件、约定、对接流程、分工与执行指南、总体设计方案、纪要（docs/meetings/）
data/raw/             边界与下载影像，锁定后只读
data/processed/       预处理与融合影像
data/feature/         14 维特征堆栈及 ReadMe
data/sample/          样本集与采样说明
result/classify/      模型权重、两期分类栅格
result/accuracy/      混淆矩阵、精度报告、五模型对比表
result/analysis/      转移矩阵、街道统计、扩张指数
result/map/           专题图
src/                  GEE 与本地脚本；GEE 初始化集中在 src/gee/gee_init.py
tests/                pytest 用例，test_{模块名}.py 与 src/ 核心模块一一对应
log/                  运行日志与冒烟测试
progress/guidance/    指导文件 {任务编号}-guidance.md
progress/task-*.md    步骤清单与打勾记录
progress/history.md   按时间倒序的执行历史
```

每轮只处理一个任务；先读指导文件第 3 节资料清单；缺失且标注“暂停等待”时停止并输出缺少资料清单；步骤清单不得擅自增删；打勾需本人确认；`history.md` 每轮追加。

## 五、交接与协作规则

- 节点：N0 约定与边界 → N1 影像与特征 → N2 样本 → N3 树模型 → N4 深度学习模型 → N5 精度与对比 → N6 统计与专题图 → N7 报告。
- 交接物必须同时给出文件本体、ReadMe 与版本号；缺少 ReadMe 视为未交付。
- 接收方三项检查：坐标系 EPSG:32648、波段或字段与约定一致、数值范围与 NoData 合理；三项通过才签字。
- 交接后原件只读；修改由原负责人发布新版本，并在纪要中记录原因与影响范围。
- N0 已于 2026-11-05 完成。N1 前须完成：街道级边界补充件、Git 初始化并打 N0 tag、代理端口固定、GEE 导出闭环验证。

## 六、AI 角色规则

1. 执行者按任务编号工作，每轮一项，不自行拆解或跳步。
2. 先核对资料清单；缺失且要求暂停时输出“缺少资料，暂停执行”，不得猜测。
3. 生成步骤清单后先请求确认，确认后才创建文件或执行命令。
4. 方向指导者只写指导文件与验收标准，不替代执行者操作文件系统。
5. 指导文件含七节：任务目标、前置依赖、资料清单、步骤拆解、验收标准、执行约束、审核记录。
6. 涉及 GEE 数据集标识、波段名、投影参数时标注“需人工核对”。
7. 深度学习相关：不得用验证集调参后重复报告同一验证集；训练轮次、批量大小、学习率与随机种子必须落盘；不得编造精度或对比结论。
8. 未经明确要求，不执行 `git commit` 或 `git push`；不创建凭据文件，不改动锁定数据。

## 七、测试与质量规范

1. `src/` 内不得用 `print` 打印中间结果做验证；模块内验证一律用 `assert`，训练/推理的进度与指标走 `logging`。
2. 每个核心模块（数据处理、特征提取、模型输入输出、空间坐标转换等）必须在 `tests/` 下有对应 `test_{模块名}.py`，缺用例视为该模块未完成。本条规定优先于第六节第 3 条的确认流程：测试文件随代码同步生成，不单独等待确认。
3. 用例必须覆盖三类：正常场景（shape、dtype、核心取值）、边界条件（越界、空输入、奇数/偶数冲突、最小尺寸）、异常输入（应抛出的异常类型与消息）。
4. 尽量用 `@pytest.mark.parametrize` 覆盖多组输入；用例固定 `random_state=42`，不得依赖网络、本机绝对路径与真实数据（真实数据未交付时用 `skip`，并断言未交付接口会显式报错）。
5. `src/` 各模块保留纯断言的 `__main__` 冒烟块（可 `python -m` 直接运行，无输出、退出码 0 即通过），与 pytest 用例并存：冒烟块证明"能跑"，用例证明"结果对"；交接前两条都要跑。
6. 运行方式：`pytest tests -v`（全部）/ `pytest tests/test_{模块名}.py -v`（单模块）；也支持 `python tests/test_{模块名}.py` 直接运行（文件内自行补齐 `sys.path` 并转调 pytest）。
7. 新增依赖（含 `pytest`）先在 `requirements.in` 声明，再编译锁文件，不得绕过清单。

## 八、冲突裁定顺序

课程任务说明 > 《数据与接口约定 v1》（r5）> 本文件 > 双方 AI 工具默认习惯 > 个人判断。

出现冲突先报告冲突点与依据，由两人裁决；裁决写入 `docs/meetings/` 纪要，并在本文件下一版本固化。

## 九、变更记录

| 版本 | 日期 | 变更内容 | 变更人 |
| --- | --- | --- | --- |
| v1 | 2026-11-02 | 成员B 自用合并版 | 成员B |
| v2 | 2026-11-03 | 合并 A 的环境与约定，统一命名与进度机制 | 成员A、成员B |
| v3 | 2026-11-05 | 调整模型分工（A 承担 XGBoost 与 Stacking，B 承担 CNN 与 Transformer），纳入 B 侧环境与深度学习规则，更新文档结构与 N1 前置条件 | 成员A、成员B |
| v4 | 2026-11-16 | 新增第七节测试与质量规范（禁 print 验证、tests/ 必备用例、pytest 运行方式），目录表补 tests/，依赖清单补 pytest | 成员B |
