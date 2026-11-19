# A-S3 步骤清单与打勾记录

> 依据：第10组 A-S3 步骤表（截图）与《数据与接口约定 v1》r5 4.1、4.2 节　｜　节点：N1　｜　负责人：成员A 贺靖洋
> 规则：每项完成后由本人确认再打勾，AI 不代勾。

- [x] S3-1 确定四项参数（NIR 拉伸上下界、GLCM 波段映射、NoData、2021 重采样）　（2026-11-19 成员A 拍板，见 progress/A-S3_params_v1_A.md 与 log/A-S3_params_v1_A.txt）
- [x] S3-2 计算四个指数（NDVI、NDWI、NDBI、MNDWI），逐指数量级自检　（2026-11-19 完成，全部落在 [-1,1]，见 log/A-S3_indices_v1_A.txt）
- [x] S3-3 NIR 拉伸到 0—31，glcmTexture 在 30 m 网格计算四项纹理　（2026-11-19 完成；截图 `glcmTexture(3)` 按约定 4.2 的 3×3 窗口解释，GEE 实参 size=1；reproject 固定 30 m 网格，见 log/A-S3_glcm_v1_A.txt）
- [x] S3-4 2021 期 GLCM 从 30 m 重采样到 15 m，两期窗口同为 90 m　（2026-11-19 完成，GEE 默认最近邻；resample() 不接受 nearest，实测确认）
- [x] S3-5 按 1—14 顺序组装两期堆栈，逐列校验名称与顺序　（2026-11-19 完成，两期 14 波段与约定 4.2 一致，见 log/A-S3_stack_v1_A.txt）
- [x] S3-6 提交两个导出任务（1992 30 m、2021 15 m，各 14 波段）　（2026-11-19 完成，Drive 就绪 38.4 MB 与 154.0 MB，见 log/A-S3_export_v1_A.txt）
- [x] S3-7 下载到 data/feature/　（2026-11-19 完成，两份 tif 合计 192.4 MB，字节数与 Drive 一致，见 log/A-S3_download_v1_A.txt）
- [x] S3-8 本地校验：14 波段顺序、CRS、分辨率、值域、NoData　（2026-11-19 通过 2/2，有效像元 65.09% 与 64.69%，见 log/A-S3_verify_v1_A.txt）
- [x] S3-9 编写 ReadMe，逐列写明序号、名称、来源、窗口与量化参数　（2026-11-19 完成，readme_s3_v1_A.txt，成员A 签署；同日成员B 电子签收，三项检查+MD5 均通过）
- [x] S3-10 登记 MD5、设只读、签字　（2026-11-19 完成，MD5 81f86998… 与 46ec5653…，三个文件已只读，成员A 代签；同日成员B 电子签收，回执见 docs/N1-回执_成员B_唐磊_2026-11-19.md）
