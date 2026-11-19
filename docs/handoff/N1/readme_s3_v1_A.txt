A-S3 十四维特征堆栈说明（ReadMe）
================================================
版本：v1　　负责人：成员A 贺靖洋　　生成日期：2026-11-19
适用节点：N1　　研究区：成都市龙泉驿区（边界 v1，559.66 km²）
上位依据：《数据与接口约定 v1》r5 第 3.4、4.1、4.2 节；《工程实践3总体设计方案》4.1 节

一、文件清单
------------------------------------------------
文件名                          期次   分辨率  尺寸        字节数       MD5
1992_featureStack_v1_A.tif      1992   30 m    1005×955     38,419,520  81f86998395e647745a64e4b8f7335e3
2021_featureStack_v1_A.tif      2021   15 m    2010×1909   154,026,789  46ec56536dafca13807089829dde8fc0

二、共同参数
------------------------------------------------
坐标系        EPSG:32648（WGS 84 / UTM zone 48N）
数据类型      float32
波段数        14
无效值        -9999；GeoTIFF 已写 nodata=-9999
有效掩膜      14 个波段共用同一掩膜；边界外、云掩膜残留与 GLCM 边缘为 -9999
裁切范围      边界 v1 面
云掩膜        QA_PIXEL bit0 填充、bit1 膨胀云、bit3 云、bit4 云影、bit5 雪
有效像元占比  1992 期 65.09%、2021 期 64.69%
波段描述      GeoTIFF 内已写入 14 个波段名，与下表列序一致

三、逐列说明
------------------------------------------------
序号  名称       1992 期来源与分辨率        2021 期来源与分辨率        量化与计算参数
1     BLUE       TM B1，30 m                OLI B2 Brovey 融合，15 m   DN×2.75e-5−0.2；2021 融合值截断 [0,1]
2     GREEN      TM B2，30 m                OLI B3 Brovey 融合，15 m   同上
3     RED        TM B3，30 m                OLI B4 Brovey 融合，15 m   同上
4     NIR        TM B4，30 m                OLI B5 Brovey 融合，15 m   同上
5     SWIR1      TM B5，30 m                OLI B6 Brovey 融合，15 m   同上
6     SWIR2      TM B7，30 m                OLI B7 Brovey 融合，15 m   同上
7     NDVI       (NIR-RED)/(NIR+RED)        (NIR-RED)/(NIR+RED)        30 m / 15 m；分母小于 1e-6 记无效
8     NDWI       (GREEN-NIR)/(GREEN+NIR)    (GREEN-NIR)/(GREEN+NIR)    同上
9     NDBI       (SWIR1-NIR)/(SWIR1+NIR)    (SWIR1-NIR)/(SWIR1+NIR)    同上
10    MNDWI      (GREEN-SWIR1)/(GREEN+SWIR1) (GREEN-SWIR1)/(GREEN+SWIR1) 同上
11    GLCM_CON   NIR 拉伸 0—31，30 m 网格   30 m 网格计算后默认最近邻到 15 m  3×3 窗口，四方向平均；对应 NIR_contrast
12    GLCM_ENT   同上                      同上                        对应 NIR_ent
13    GLCM_HOM   同上                      同上                        对应 NIR_idm（逆差矩/同质性）
14    GLCM_VAR   同上                      同上                        对应 NIR_var

说明：1992 期六个光谱波段来自 `1992_L5_sr_v1_A.tif`；2021 期六个光谱波段来自
`2021_L8_pan15_v1_A.tif`。2021 期纹理不取融合影像，而取 `2021_L8_sr_v1_A.tif`
的 30 m NIR，以保证两期 GLCM 都在 30 m 网格计算。

四、GLCM 参数
------------------------------------------------
1. NIR 线性拉伸：下界 0.00、上界 0.50，两期共用。
2. 量化公式：q = clamp(round(NIR / 0.50 × 31), 0, 31)，q 为 0—31 整型。
3. GEE 调用：glcmTexture({size: 1, average: true})。
   - size=1 对应 3×3 窗口，在 30 m 网格上为 90 m 地面距离；
   - average=true 对四个方向求平均，输出 18 个纹理波段，本项目取其中 4 个。
4. 波段映射：GLCM_CON←NIR_contrast、GLCM_ENT←NIR_ent、
   GLCM_HOM←NIR_idm、GLCM_VAR←NIR_var。
5. 计算网格：用 reproject 固定 30 m。只写 setDefaultProjection 不足以锁定网格，
   90 m 统计或 15 m 导出会在更粗/更细网格重算 GLCM，使窗口偏离 90 m。
6. 2021 期重采样：GEE 默认最近邻。Image.resample() 只接受 bilinear/bicubic，
   传 nearest 会报 Invalid interpolation mode，因此不调用 resample。

五、自检与验收结果
------------------------------------------------
S3-2 指数自检（90 m 抽样）：四个指数均落在 [-1,1]；在各自有效像元内，
1992 期指数有效比例 100.00%，2021 期 99.72%。均值如下：
  期次   NDVI     NDWI     NDBI     MNDWI
  1992   0.5776  -0.5420  -0.2212  -0.3659
  2021   0.4747  -0.4635  -0.1028  -0.3858

S3-3/S3-4 GLCM 自检（90 m 抽样，30 m 网格计算）：
  期次  GLCM_CON 均值  GLCM_ENT 均值  GLCM_HOM 均值  GLCM_VAR 均值
  1992  3.3077         1.7354         0.5352         1.7800
  2021  3.8957         1.7841         0.5104         2.0733

S3-8 本地校验：2/2 份通过。
  - CRS 均为 EPSG:32648，14 波段，float32，NoData=-9999；
  - 分辨率 1992 期 30 m、2021 期 15 m；尺寸与范围偏差在 1 像元容差内；
  - 14 波段名称与顺序符合约定 4.2，波段描述已写入 GeoTIFF；
  - 14 波段有效掩膜完全一致；无 NaN/Inf；
  - 光谱值域 0—1、指数 -1—1、GLCM_HOM 0—1、GLCM_CON/ENT/VAR 非负。

各波段实测均值、最小值、最大值见 `log/A-S3_verify_v1_A.txt`。

六、已知限制
------------------------------------------------
1. 2021 期 GLCM 由 30 m 基准 NIR 计算，再最近邻复制到 15 m；纹理的有效分辨率
   仍为 30 m，15 m 纹理呈 2×2 块状，不应按 15 m 独立纹理解释。
2. 2021 期融合值已截断到 [0,1]，部分像元的 NDVI、NDWI、MNDWI 达到 ±1，
   属截断后的边界值，不是计算错误。
3. NIR 拉伸上界 0.5 使 2021 期约 19 个像元饱和到 31，占有效像元 0.0030%，
   均位于 NIR 分布最右尾；1992 期无饱和。
4. GLCM 在云掩膜边缘与区界边缘存在窗口不完整效应；已用 14 波段共同掩膜
   将边缘像元置为 -9999，下游不得用 -9999 参与训练。
5. 2021 期有效像元 64.69%，低于 A-S2 的 64.96%，差额来自指数分母下限与
   GLCM 边缘掩膜。

七、交接状态
------------------------------------------------
文件状态：两份 tif 与本 ReadMe 均已设只读，修改须发布新版本并记录原因
MD5 登记：见第一节文件清单；与 Drive 下载副本经字节数校验一致
接收检查：坐标系 EPSG:32648、14 波段顺序、值域与 -9999 掩膜
签署：
  成员A  贺靖洋  2026-11-19  交付
  成员B  唐磊    2026-11-19  接收（电子确认；三项检查+MD5 均通过，手写签名后补）

接收检查结论（成员B，2026-11-19）：
  - EPSG:32648：通过（WKT=WGS84/UTM48N，pyproj 解析=32648；注：WKT 未带 EPSG authority 码，rasterio.to_epsg() 返回空，下游请用 pyproj 或 WKT 比对，勿单用 to_epsg）
  - 14 波段顺序：通过（BLUE,GREEN,RED,NIR,SWIR1,SWIR2,NDVI,NDWI,NDBI,MNDWI,GLCM_CON,GLCM_ENT,GLCM_HOM,GLCM_VAR，与约定 4.2 一致）
  - 值域与 -9999：通过（nodata=-9999，14 波段共掩膜，无 NaN/Inf；光谱 0—1、指数 [-1,1]、GLCM_HOM [0,1]、CON/ENT/VAR ≥0）
  - 分辨率 1992=30m / 2021=15m：通过；MD5 2 份逐字节一致

八、依据
------------------------------------------------
第10组. 《数据与接口约定 v1》. 2026. DOCX.

第10组. 《工程实践3总体设计方案》. 2026. DOCX.

第10组. 《第3次小组讨论纪要》. 2026. DOCX.

Google. "ee.Image.glcmTexture." *Google Earth Engine API Documentation*, Google,
13 Oct. 2026, https://developers.google.com/earth-engine/apidocs/ee-image-glcmtexture.
Accessed 19 Nov. 2026.

Google. "Export.image.toDrive." *Google Earth Engine API Documentation*, Google,
10 June 2026, https://developers.google.com/earth-engine/apidocs/export-image-todrive.
Accessed 19 Nov. 2026.

变更记录
v1  2026-11-19  首次交付，含 GLCM 30 m 计算网格修正与 S3-8 实测值

[补记 2026-11-19] 按 AGENTS.md v5 第五节签署条款，签署统一为电子签署即时生效；本页成员B 签署行中『手写签名后补』的表述据此作废。
