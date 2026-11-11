import numpy as np
import rasterio
from rasterio.transform import from_origin
out = "log/smoke_test.tif"
with rasterio.open(
    out,
    "w",
    driver="GTiff",
    height=20,
    width=20,
    count=1,
    dtype="uint8",
    crs="EPSG:32648",
    nodata=0,
    transform=from_origin(300000, 3400000, 30, 30),
) as dst:
    dst.write(np.ones((1, 20, 20), dtype="uint8"))
print("written:", out)