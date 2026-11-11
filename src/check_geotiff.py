import sys
import rasterio
path = sys.argv[1] if len(sys.argv) > 1 else "log/smoke_test.tif"
with rasterio.open(path) as ds:
    print("FILE:", path)
    print("CRS:", ds.crs)
    print("SIZE:", ds.width, ds.height)
    print("BANDS:", ds.count)
    print("RES:", ds.res)
    print("BOUNDS:", ds.bounds)
    print("NODATA:", ds.nodata)
    print("DTYPES:", ds.dtypes)
    print("DESCRIPTIONS:", ds.descriptions)