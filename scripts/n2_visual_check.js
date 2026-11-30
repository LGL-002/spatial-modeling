// ============================================================
// N2-S3 · 目视判读底图（GEE Code Editor 粘贴运行）
// https://code.earthengine.google.com/
//
// 【准备（一次性手工步骤）】
//   1. 开 VPN（127.0.0.1:7897），登录 GEE Code Editor
//   2. Assets → NEW → Table upload → SHP，上传 data/sample/candidates/{period}/candidates_{period}_v1_B.zip
//      （zip 内只含 shp/shx/dbf/prj/cpg，**不要把 csv 打进 zip**，
//       否则报 "Multiple primary files found"）
//   3. 改下方 PERIOD 与 ASSET_CAND 两行 → Run
//
// 【2026-11-25 改版说明】
//   旧版用单景影像 + 固定拉伸 max=0.3，1992 年近红外普遍超 0.3，
//   整幅削顶成一片饱和红，无法判读。现改为：
//   ① 年度中值合成（去薄云、去单景异常）
//   ② 云/云影/卷云 QA 掩膜
//   ③ 三套合成：真彩、假彩（植被红）、短波红外（城镇青）
//   ④ 按区界裁剪，去掉整景 185 km 的红色外框
//   ⑤ 拉伸上限放宽到 0.35 / 0.45，保留纹理
//
// 【判读三步法】
//   1. Layers 面板只勾「真彩」：看城镇（灰白）、水体（深蓝黑）、植被（深绿）
//   2. 判植被 vs 耕地时切「假彩」：林地鲜红成片，耕地淡红/粉红且有整齐田块边界
//   3. 城镇 vs 裸土拿不准时切「短波红外」：建成区青白、裸土黄褐、植被绿
//
// 【操作】
//   - 滚轮放大到 16—18 级再判，30 m 像元此时约 1—3 屏幕像素
//   - 点击地图 → Console 打印 150 m 内候选点 → 展开 features → properties 读 cand_id
//   - 在 data/sample/review_{period}_v1_B.csv 对应行填 final_label
//   - 每类判满 156 个有效候选即可停（120 配额 + 30% 冗余）
//   - 1992 期：WorldCover 是 2021 产品，只作引导；标签一律以 1992 影像为准
//   - 拿不准的留空 + note 写「存疑」，不要猜
// ============================================================

// ---------- 需人工修改的两行 ----------
var PERIOD = "1992";  // "1992" 或 "2021"
var ASSET_CAND = "projects/spatial-modeling-513506/assets/candidates_1992_v1_B";
// ------------------------------------

// 需人工核对（AGENTS §六.6）：与 n2_gee_prelabel.py 的 WC_DATASET 一致
var WC_ID = "ESA/WorldCover/v200";

var cand = ee.FeatureCollection(ASSET_CAND);
// 自检：Asset 是否为补点后版本（1992→3153，2021→3222）；数字不符说明上传的是旧文件
print(PERIOD + " 候选点数量（应为 1992→3153 / 2021→3222）：", cand.size());
var region = cand.geometry().bounds();

// Landsat C02 L2 的 QA_PIXEL 位：1 膨胀云 / 2 卷云 / 3 云 / 4 云影
function maskL2Clouds(img) {
  var qa = img.select("QA_PIXEL");
  var bad = qa.bitwiseAnd(1 << 1).neq(0)
    .or(qa.bitwiseAnd(1 << 2).neq(0))
    .or(qa.bitwiseAnd(1 << 3).neq(0))
    .or(qa.bitwiseAnd(1 << 4).neq(0));
  return img.updateMask(bad.not());
}

var CFG = (PERIOD === "1992") ? {
  coll: "LANDSAT/LT05/C02/T1_L2",
  start: "1992-01-01", end: "1993-01-01",
  bands: ["SR_B1", "SR_B2", "SR_B3", "SR_B4", "SR_B5"],
  names: ["blue", "green", "red", "nir", "swir1"]
} : {
  coll: "LANDSAT/LC08/C02/T1_L2",
  start: "2021-01-01", end: "2022-01-01",
  bands: ["SR_B2", "SR_B3", "SR_B4", "SR_B5", "SR_B6"],
  names: ["blue", "green", "red", "nir", "swir1"]
};

var coll = ee.ImageCollection(CFG.coll)
  .filterBounds(region)
  .filterDate(CFG.start, CFG.end);

print(PERIOD + " 影像集合景数（去云前，0 景则需换时间窗）：", coll.size());

var comp = coll.map(maskL2Clouds).median()
  .select(CFG.bands, CFG.names)
  .multiply(0.0000275).add(-0.2)   // C02 L2 表面反射率定标
  .clip(region);

Map.addLayer(comp, {bands: ["red", "green", "blue"], min: 0, max: 0.28, gamma: 1.3},
  PERIOD + " 真彩", true);
Map.addLayer(comp, {bands: ["nir", "red", "green"], min: 0, max: 0.35, gamma: 1.5},
  PERIOD + " 假彩(植被红)", false);
Map.addLayer(comp, {bands: ["swir1", "nir", "red"], min: 0, max: 0.45, gamma: 1.4},
  PERIOD + " 短波红外(城镇青/植被绿)", false);

if (PERIOD === "2021") {
  // 注意：WorldCover 在 GEE 中是 ImageCollection，必须 .first()
  Map.addLayer(ee.ImageCollection(WC_ID).first(), {bands: ["Map"]},
    "WorldCover 2021（仅对照）", false);
}

Map.addLayer(cand, {color: "FFFF00"}, "候选点(黄)", true);
Map.centerObject(region, 13);

// 点击查询附近候选点：Console 展开 features → properties 看 cand_id
Map.onClick(function(coords) {
  var p = ee.Geometry.Point([coords.lon, coords.lat]);
  print("附近候选点（展开 features → properties 看 cand_id）：",
        cand.filterBounds(p.buffer(150)).limit(3));
});
