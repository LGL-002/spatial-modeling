# ReadMe：两期分类栅格矢量（classify_1992_rf_v1_A / classify_2021_rf_v1_A）

| 项目 | 内容 |
| --- | --- |
| 版本 | `v1_A` |
| 生成日期 | 2026-12-15 |
| 负责人 | 成员A 贺靖洋 |
| 坐标系 | EPSG:32648（WGS 84 / UTM zone 48N） |
| 用途 | 课程硬性要求的两期分类矢量交付；供制图、叠置分析与答辩展示，不替代栅格成果 |

## 一、生成方式

- 脚本：`src/n7/classify_to_shp.py`（`python src/n7/classify_to_shp.py --period all`）
- 用例：`tests/test_classify_to_shp.py`，9 例全过；模块冒烟块 `python -m src.n7.classify_to_shp` 退出码 0
- 处理链：读栅格 → 1—4 类掩膜 → `rasterio.features.shapes` 矢量化 → 按类 `unary_union` 合并（dissolve）→ 写出 ESRI Shapefile（UTF-8 编码）

## 二、源数据

| 源栅格 | 分辨率 | 像元数（1—4 类） | MD5 |
| --- | --- | ---: | --- |
| `result/classify/classify_1992_rf_v1_A.tif` | 30 m | 621,849 | `971C40928046581A9A30664F71B22948` |
| `result/classify/classify_2021_rf_v1_A.tif` | 15 m | 2,476,591 | `04151D397755EADB9994B485B892983D` |

## 三、输出文件与 MD5

| 文件 | 字节 | MD5 |
| --- | ---: | --- |
| `classify_1992_rf_v1_A.shp` | 9,745,376 | `EFBAE892B0E77D9ED70464EB8BECD985` |
| `classify_1992_rf_v1_A.shx` | 132 | `E27AE8C8EDAFC1598FC14ADF7C8025D0` |
| `classify_1992_rf_v1_A.dbf` | 726 | `9763B95C3589066FB54A8396879455AB` |
| `classify_1992_rf_v1_A.prj` | 402 | `49086D1C795E99FA66862C7236D3CADE` |
| `classify_1992_rf_v1_A.cpg` | 5 | `AE3B3DF9970B49B6523E608759BC957D` |
| `classify_2021_rf_v1_A.shp` | 18,063,584 | `0DAFA91A0AB4CFABDA6756D95675ABA2` |
| `classify_2021_rf_v1_A.shx` | 132 | `2A97A1163AA13CFD5E494A9B708DFC73` |
| `classify_2021_rf_v1_A.dbf` | 726 | `576E32E494ABF990196AB446E0E4AFF4` |
| `classify_2021_rf_v1_A.prj` | 402 | `49086D1C795E99FA66862C7236D3CADE` |
| `classify_2021_rf_v1_A.cpg` | 5 | `AE3B3DF9970B49B6523E608759BC957D` |

## 四、字段说明

| 字段 | 类型 | 含义 |
| --- | --- | --- |
| `class_code` | 整型 | 类别编码：1 城镇、2 植被、3 耕地、4 水域 |
| `class_name` | 字符 | 对应英文类名 urban / vegetation / cropland / water（与 N2 样本 `class_name` 一致） |
| `area_km2` | 浮点 | 该类合并后的面积（km²，EPSG:32648 平面面积） |
| `n_patch` | 整型 | 合并前的图斑个数，仅作参考 |

## 五、口径与核对

1. **非分类区不进入矢量**：源栅格的 0（研究区外/未分类）与 255（CVA 图斑口径的 NoData）一律掩膜排除，因此每期只有 4 个要素，没有“未分类”要素。
2. **逐类 dissolve**：同类相邻图斑合并为一个多部件要素（`MultiPolygon`），几何有效性检查全部通过。
3. **面积闭合**：像元数 × 像元面积 = 矢量面积，1992 期 621,849 × 900 m² = 559.6641 km²（与行政边界 559.66 km² 一致）；2021 期 2,476,591 × 225 m² = 557.2330 km²，比边界少 2.4311 km²，差值来自 2021 期特征 NoData 掩膜（N4 v2 已登记的掩膜口径），属已知情形。

| 期次 | 城镇 | 植被 | 耕地 | 水域 | 合计 |
| --- | ---: | ---: | ---: | ---: | ---: |
| 1992 | 141.6006 | 211.1391 | 191.9907 | 14.9337 | 559.6641 |
| 2021 | 187.4534 | 229.1938 | 126.4939 | 14.0920 | 557.2330 |

4. **与 N6 统计的关系**：N6 的 141.49 → 187.30 km² 是“两期分类交集 618,662 px”内的统计口径；本矢量按各自全图有效像元统计，故城镇面积为 141.60 / 187.45 km²，两者差异即交集外边缘像元，不构成矛盾，引用时须注明口径。

## 六、使用限制

1. 1992 期 30 m 存在已知的城镇—耕地混淆（城镇 UA=0.714，见 N3 签收与 D-03 处置），矢量的边界精度受此限制。
2. 矢量为栅格直接矢量化结果，未做平滑、简化或拓扑清理；用于制图缩编时应按出图比例尺另行简化，不得覆盖本版文件。
3. 需要修改类别时回到栅格层面修改并发布新版本，不在矢量上就地改属性。
4. 本版为只读交接物，修改须发新版本并在纪要中记录原因与影响范围。

## 七、复现命令

```
python src/n7/classify_to_shp.py --period all
pytest tests/test_classify_to_shp.py -v
python -m src.n7.classify_to_shp          # 冒烟断言，无输出、退出码 0 即通过
```
