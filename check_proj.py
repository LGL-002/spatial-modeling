import os
# 强制锁定到你conda环境内的proj目录
os.environ['PROJ_DATA'] = r"D:\Anaconda\envs\lqy_rs\Library\share\proj"
os.environ['PROJ_LIB'] = r"D:\Anaconda\envs\lqy_rs\Library\share\proj"

import pyproj
print('PROJ数据目录：', pyproj.datadir.get_data_dir())
crs = pyproj.CRS('EPSG:4326')
print('EPSG读取正常：', crs.name)