import ee
ee.Authenticate()   # 弹出浏览器授权（走新版路径，ee.Initialize能读到）
ee.Initialize(project="gee-rs-lqy")
print("✅ 成功，结果：", ee.Number(1).add(1).getInfo())