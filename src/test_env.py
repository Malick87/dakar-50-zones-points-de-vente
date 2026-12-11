"""Test rapide de l'environnement : imports, reprojection, H3, raster."""
import importlib

for m in ["geopandas", "pyogrio", "pyproj", "shapely", "rasterio", "h3", "osmnx",
          "folium", "sklearn", "matplotlib"]:
    mod = importlib.import_module(m)
    print(f"{m:12s} {getattr(mod, '__version__', 'ok')}")

import geopandas as gpd
import h3
import numpy as np
import rasterio
from rasterio.transform import from_origin
from shapely.geometry import Point
import tempfile, os

# Point de test : Place de l'Indépendance, Dakar
pt = gpd.GeoDataFrame(geometry=[Point(-17.4316, 14.6680)], crs=4326)
utm = pt.to_crs(32628)  # UTM 28N, le système métrique du Sénégal
print("UTM 28N :", round(utm.geometry.x[0]), round(utm.geometry.y[0]))

cell = h3.latlng_to_cell(14.6680, -17.4316, 8)
print("Hexagone H3 (rés. 8) :", cell, "| surface km² :", round(h3.cell_area(cell, "km^2"), 3))

path = os.path.join(tempfile.gettempdir(), "test_geoai.tif")
with rasterio.open(path, "w", driver="GTiff", height=2, width=2, count=1, dtype="float32",
                   crs="EPSG:4326", transform=from_origin(-17.5, 14.7, 0.01, 0.01)) as dst:
    dst.write(np.ones((1, 2, 2), dtype="float32"))
with rasterio.open(path) as src:
    print("Raster lu, somme :", src.read(1).sum())
os.remove(path)
print("ENVIRONNEMENT OK")
