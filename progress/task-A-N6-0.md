# A-N6-0 RF 两期分类栅格（N6 前置）

- 任务编号：A-N6-0（暂用；最终编号由第 8 次纪要统一）
- 负责人：成员A 贺靖洋
- 目标：生成 1992/2021 两期 RF 分类栅格，供 N6 变化检测使用
- 上位依据：《数据与接口约定 v3》§4.3；第 7 次纪要；第 8 次纪要待确认稿 §六
- 输入：两期 14 维特征堆栈 `v1_A`、`model_rf_{period}_v1_A.joblib`、边界 `longquanyi_boundary_v1.shp`
- 输出：`result/classify/classify_1992_rf_v1_A.tif`、`classify_2021_rf_v1_A.tif`

## 步骤

- [x] N6-0-1 冻结范围与参数：只做两期 RF；14 波段；块 512；uint8/nodata=0；类别码 1—4；不重训、不重采样。
- [x] N6-0-2 编写 `src/n6/infer_rf.py` 与 `tests/test_n6_infer.py`；测试 11 项通过。
- [x] N6-0-3 生成两期栅格：1992 30 m/1005×955；2021 15 m/2010×1909；CRS EPSG:32648。
- [x] N6-0-4 验证 CRS、transform、尺寸、NoData、类别码、边界外 0 值与 144 点一致性；两期均 144/144。
- [x] N6-0-5 生成 ReadMe、验证 JSON、日志、交接说明与 MD5 清单，打包为 9 条目压缩包；9/9 MD5 一致。
- [ ] N6-0-6 成员B 三项检查（CRS、网格/NoData、类别码）与 A-N6-0 签收（待 B）。

## 证据

- `result/classify/classify_1992_rf_v1_A.tif`：117,360 字节，MD5 `971C40928046581A9A30664F71B22948`；有效像元 621,849。
- `result/classify/classify_2021_rf_v1_A.tif`：307,119 字节，MD5 `04151D397755EADB9994B485B892983D`；有效像元 2,476,591。
- `result/classify/readme_classify_rf_v1_A.txt`：5,687 字节，MD5 `20F44416E24479F695D0B30E8820C1E0`。
- `result/classify/validation_A-N6-0_v1_A.json`：1,987 字节，MD5 `38F53E6C6F3E98D05F92E993E60ACC57`。
- `log/A-N6-0_infer_v1_A.txt`：450 字节，MD5 `3EDE1E3C1CC3E55417FFAE31BE3F823D`。
- `src/n6/infer_rf.py`：11,502 字节，MD5 `E18B40FE9A8694C876C37C2B0D90CA0A`；`tests/test_n6_infer.py`：6,940 字节，MD5 `108009044CE519877E3F94F332CF8118`。
- 交接包：`docs/交接包_A-N6-0_RF栅格_2026-12-13/`；清单 8 个文件，MD5 `D5816A38D9D6F66378F721B84D37DAA7`；压缩包 `docs/交接包_A-N6-0_RF栅格_2026-12-13.zip`，436,263 字节，MD5 `E430C7F50B3691FB8614AD2900EA0933`，9 个条目，9/9 一致。
- 交接说明：`docs/交接包_A-N6-0_RF栅格_2026-12-13/00_说明/A-N6-0_RF栅格交接_成员A_贺靖洋_2026-12-13.md`，4,900 字节，MD5 `FF1EB9A33307151A4B1E7FB8A7A64A7F`。

## 备注

- 边界掩膜采用像元中心落在边界内（`all_touched=False`），有效像元数与成员B N4 v2 栅格一致：1992 621,849、2021 2,476,591。
- 2021 XGBoost/Stacking 栅格未生成；如 N7 需要另开任务。
- 第 8 次纪要待确认稿 §六 仍写“栅格未交付”；本包交付后应由双方在纪要确认时更新为“已交付，待 B 三项检查”。
- AGENTS 版本：A 侧 v8、B 侧 v6；第 8 次纪要已列版本核对待办，下一版统一。
- 原文件未移动；交付件、副本与压缩包已设只读。
