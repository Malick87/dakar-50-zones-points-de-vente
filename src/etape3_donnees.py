"""Étape 3 : données ouvertes découpées sur le département de Dakar.

- Commerces et routes : OpenStreetMap (API Overpass, via osmnx). Licence ODbL.
- Bâtiments : Google Open Buildings v3, tuile S2 niveau 6 « 0ec1 ». Licence CC BY 4.0 / ODbL.
- Population : ANSD RGPH-5 2023 (déjà préparée, voir README) ; rien à télécharger ici.

Entrée  : <data>/interim/limites_dakar.gpkg (étape 2)
Sorties : <data>/raw/... (fichiers bruts) et <data>/interim/donnees_dakar.gpkg
          couches « commerces », « routes », « batiments » (EPSG:32628).

Usage :
    python src/etape3_donnees.py <dossier_data_projet>
"""
import gzip
import sys
import time
from datetime import date
from pathlib import Path

import geopandas as gpd
import osmnx as ox
import pandas as pd
import requests
from shapely import wkt

CRS_METRIQUE = 32628
OB_TUILE = "0ec1"
OB_URL = ("https://storage.googleapis.com/open-buildings-data/v3/"
          f"polygons_s2_level_6_gzip_no_header/{OB_TUILE}_buildings.csv.gz")
OB_COLONNES = ["latitude", "longitude", "area_in_meters", "confidence", "geometry", "full_plus_code"]

data = Path(sys.argv[1])
raw, interim = data / "raw", data / "interim"
(raw / "osm").mkdir(parents=True, exist_ok=True)
(raw / "open_buildings").mkdir(parents=True, exist_ok=True)
sortie = interim / "donnees_dakar.gpkg"


def log(msg):
    print(time.strftime("%H:%M:%S"), msg, flush=True)


dept = gpd.read_file(interim / "limites_dakar.gpkg", layer="departement")
communes = gpd.read_file(interim / "limites_dakar.gpkg", layer="communes")
poly_wgs = dept.to_crs(4326).geometry.iloc[0]
minx, miny, maxx, maxy = poly_wgs.bounds

# --- 1. OpenStreetMap -------------------------------------------------------
ox.settings.cache_folder = str(raw / "osm" / "cache")
ox.settings.use_cache = True
ox.settings.requests_timeout = 300

log("OSM : commerces (shop=*)")
shops = ox.features_from_polygon(poly_wgs, tags={"shop": True})
shops = shops.reset_index()
shops["geometry"] = shops.to_crs(CRS_METRIQUE).geometry.representative_point().to_crs(4326)
garder = [c for c in ["element", "id", "shop", "name", "amenity", "brand", "opening_hours"] if c in shops.columns]
shops = gpd.GeoDataFrame(shops[garder + ["geometry"]], crs=4326).to_crs(CRS_METRIQUE)
shops = gpd.sjoin(shops, communes[["commune", "geometry"]], predicate="within", how="left").drop(columns="index_right")
log(f"OSM : {len(shops)} commerces")

log("OSM : routes (highway=*)")
roads = ox.features_from_polygon(poly_wgs, tags={"highway": True}).reset_index()
roads = roads[roads.geom_type.isin(["LineString", "MultiLineString"])]
roads = gpd.GeoDataFrame(roads[["id", "highway", "name", "geometry"]], crs=4326).to_crs(CRS_METRIQUE)
roads["highway"] = roads["highway"].astype(str)
roads["longueur_m"] = roads.length.round(1)
log(f"OSM : {len(roads)} tronçons, {roads['longueur_m'].sum() / 1000:.0f} km")

# --- 2. Google Open Buildings ------------------------------------------------
fichier_ob = raw / "open_buildings" / f"{OB_TUILE}_buildings.csv.gz"
if not fichier_ob.exists():
    log(f"Open Buildings : téléchargement {OB_URL}")
    with requests.get(OB_URL, stream=True, timeout=120) as r:
        r.raise_for_status()
        tmp = fichier_ob.with_suffix(".part")
        with open(tmp, "wb") as f:
            for bloc in r.iter_content(chunk_size=1 << 20):
                f.write(bloc)
        tmp.rename(fichier_ob)
log(f"Open Buildings : lecture de {fichier_ob.name} ({fichier_ob.stat().st_size / 1e6:.1f} Mo), filtre sur Dakar")
morceaux = []
with gzip.open(fichier_ob, "rt") as f:
    for bloc in pd.read_csv(f, header=None, names=OB_COLONNES, chunksize=500_000):
        sel = bloc[bloc.latitude.between(miny, maxy) & bloc.longitude.between(minx, maxx)]
        if len(sel):
            morceaux.append(sel)
b = pd.concat(morceaux, ignore_index=True)
pts = gpd.GeoDataFrame(b, geometry=gpd.points_from_xy(b.longitude, b.latitude), crs=4326)
dans = pts.within(poly_wgs)
b = b[dans.values].copy()
bat = gpd.GeoDataFrame(b.drop(columns="geometry"), geometry=b["geometry"].map(wkt.loads), crs=4326).to_crs(CRS_METRIQUE)
bat = gpd.sjoin(bat, communes[["commune", "geometry"]], predicate="intersects", how="left")
bat = bat[~bat.index.duplicated(keep="first")].drop(columns="index_right")
log(f"Open Buildings : {len(bat)} bâtiments dans le département")

# --- 3. Écriture --------------------------------------------------------------
if sortie.exists():
    sortie.unlink()
shops.to_file(sortie, layer="commerces", driver="GPKG")
roads.to_file(sortie, layer="routes", driver="GPKG")
bat.to_file(sortie, layer="batiments", driver="GPKG")
(raw / "osm" / "date_extraction.txt").write_text(date.today().isoformat(), encoding="utf-8")
log(f"Écrit : {sortie}")
