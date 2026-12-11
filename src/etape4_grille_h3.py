"""Étape 4 : grille hexagonale H3 (résolution 9) et indicateurs par hexagone.

Indicateurs :
- Demande  : population estimée (répartition dasymétrique de la population ANSD de chaque commune
             sur la surface au sol de ses bâtiments), nombre et surface des bâtiments.
- Offre    : commerces OSM, commerces Overture, total sans doublon (Overture à > 25 m d'un commerce OSM).
- Accès    : longueur de routes dans l'hexagone, distance au grand axe le plus proche.
- Contexte : commune majoritaire, part d'OSM dans les commerces connus de la commune (fiabilité OSM).

Répartition de la population : poids = surface au sol des bâtiments de confiance >= 0,70, en excluant
les bâtiments situés dans les emprises non résidentielles d'OSM (industrie, port, voie ferrée, cimetière)
et les très grandes emprises (> 5 000 m² : hangars, stades, entrepôts).

Entrées : <data>/interim/limites_dakar.gpkg, donnees_dakar.gpkg, ansd_rgph5_2023_communes_dakar.csv
Sorties : <data>/interim/grille_h3_r9.gpkg (couche « hexagones »), outputs/etape4_*.csv|png

Usage : python src/etape4_grille_h3.py <dossier_data_projet>
"""
import re
import sys
import unicodedata
from pathlib import Path

import geopandas as gpd
import h3
import numpy as np
import osmnx as ox
import pandas as pd
from shapely.geometry import Polygon

RES = 9
CRS = 32628
CONF_MIN = 0.70
SURF_MAX_M2 = 5000
NON_RESIDENTIEL = {"landuse": ["industrial", "port", "railway", "cemetery"]}
GRANDS_AXES = {"trunk", "trunk_link", "primary", "primary_link", "secondary", "secondary_link",
               "tertiary", "tertiary_link"}

data = Path(sys.argv[1])
projet = Path(__file__).resolve().parents[1]
interim = data / "interim"
out_dir = projet / "outputs"


def norm(s):
    s = unicodedata.normalize("NFKD", str(s)).encode("ascii", "ignore").decode().upper()
    s = re.sub(r"[^A-Z ]", " ", s)
    return re.sub(r"\s+", " ", s).strip().replace("DAKAR PLATEAU", "PLATEAU")


# --- Données --------------------------------------------------------------------------------
dept = gpd.read_file(interim / "limites_dakar.gpkg", layer="departement")
com = gpd.read_file(interim / "limites_dakar.gpkg", layer="communes")
bat = gpd.read_file(interim / "donnees_dakar.gpkg", layer="batiments")
osm = gpd.read_file(interim / "donnees_dakar.gpkg", layer="commerces")
ovt = gpd.read_file(interim / "donnees_dakar.gpkg", layer="commerces_overture")
roads = gpd.read_file(interim / "donnees_dakar.gpkg", layer="routes")
pop = pd.read_csv(interim / "ansd_rgph5_2023_communes_dakar.csv")
fiab = pd.read_csv(out_dir / "etape3b_comparaison_communes.csv", sep=";", decimal=",", encoding="utf-8-sig")
poly = dept.geometry.iloc[0]

# --- 1. Grille H3 couvrant tout le département ---------------------------------------------------
poly_wgs = dept.to_crs(4326).geometry.iloc[0]
parts = list(getattr(poly_wgs, "geoms", [poly_wgs]))
shape = h3.LatLngMultiPoly(*[h3.LatLngPoly([(y, x) for x, y in p.exterior.coords]) for p in parts])
cells = set(h3.h3shape_to_cells_experimental(shape, RES, contain="overlap"))
hexa = gpd.GeoDataFrame(
    {"h3": sorted(cells)},
    geometry=[Polygon([(lng, lat) for lat, lng in h3.cell_to_boundary(c)]) for c in sorted(cells)],
    crs=4326).to_crs(CRS)
hexa["geometry"] = hexa.intersection(poly)          # on garde la partie terrestre
hexa = hexa[~hexa.is_empty & (hexa.area > 1)].copy()
hexa["surf_terre_km2"] = hexa.area / 1e6
print(f"Hexagones (résolution {RES}) : {len(hexa)}, surface totale {hexa.surf_terre_km2.sum():.2f} km²")

# --- 2. Population : répartition dasymétrique ----------------------------------------------------
lu = ox.features_from_polygon(poly_wgs, tags=NON_RESIDENTIEL).reset_index()
lu = lu[lu.geom_type.isin(["Polygon", "MultiPolygon"])].to_crs(CRS)
lu = lu[["landuse", "geometry"]]
print("Emprises non résidentielles OSM :", lu["landuse"].value_counts().to_dict(),
      f"({lu.union_all().area / 1e6:.2f} km²)")

b = bat[bat["confidence"] >= CONF_MIN].copy()
b["pt"] = b.geometry.representative_point()
pts = b.set_geometry("pt")
dans_lu = gpd.sjoin(pts[["pt"]], lu, predicate="within", how="inner").index.unique()
b["exclu"] = np.where(b.index.isin(dans_lu), "emprise non résidentielle",
                      np.where(b["area_in_meters"] > SURF_MAX_M2, "très grande emprise", ""))
b["h3"] = [h3.latlng_to_cell(la, lo, RES) for la, lo in zip(b["latitude"], b["longitude"])]
print("Bâtiments confiance >= 0,70 :", len(b), "| exclus du calcul de population :",
      b["exclu"].value_counts().drop("", errors="ignore").to_dict())

pop["k"] = pop["commune_ansd"].map(norm)
pop_com = pop.set_index("k")["population"]
b["k"] = b["commune"].map(norm)
b["poids"] = np.where(b["exclu"] == "", b["area_in_meters"], 0.0)
somme_poids = b.groupby("k")["poids"].transform("sum")
b["pop_estimee"] = b["k"].map(pop_com) * b["poids"] / somme_poids
assert b.groupby("k")["poids"].sum().gt(0).all(), "une commune n'a aucun bâtiment résidentiel"
print(f"Population répartie : {b['pop_estimee'].sum():,.0f} (ANSD : {pop_com.sum():,})".replace(",", " "))

agg_b = b.groupby("h3").agg(batiments=("area_in_meters", "size"),
                            surf_bati_m2=("area_in_meters", "sum"),
                            pop_estimee=("pop_estimee", "sum"))
hexa = hexa.merge(agg_b, left_on="h3", right_index=True, how="left")
# des bâtiments peuvent tomber dans un hexagone absent de la grille (centroïde hors du polygone découpé)
manquants = set(agg_b.index) - set(hexa["h3"])
if manquants:
    print("Attention : population dans des hexagones hors grille :", round(agg_b.loc[list(manquants), "pop_estimee"].sum()))
hexa[["batiments", "surf_bati_m2", "pop_estimee"]] = hexa[["batiments", "surf_bati_m2", "pop_estimee"]].fillna(0)

# --- 3. Offre : commerces ------------------------------------------------------------------------
def compte(gdf, nom):
    j = gpd.sjoin(gdf[["geometry"]], hexa[["h3", "geometry"]], predicate="within", how="inner")
    return hexa["h3"].map(j.groupby("h3").size()).fillna(0).astype(int).rename(nom)


hexa["commerces_osm"] = compte(osm, "commerces_osm")
hexa["commerces_overture"] = compte(ovt, "commerces_overture")
hexa["overture_hors_osm"] = compte(ovt[~ovt["proche_osm_25m"].astype(bool)], "overture_hors_osm")
hexa["commerces_total"] = hexa["commerces_osm"] + hexa["overture_hors_osm"]

# --- 4. Accès : routes ---------------------------------------------------------------------------
inter = gpd.overlay(roads[["highway", "geometry"]], hexa[["h3", "geometry"]], how="intersection",
                    keep_geom_type=True)
inter["l"] = inter.length
hexa["routes_m"] = hexa["h3"].map(inter.groupby("h3")["l"].sum()).fillna(0).round(0)
axes = roads[roads["highway"].isin(GRANDS_AXES)]
centres = hexa.set_geometry(hexa.geometry.representative_point())[["h3", "geometry"]]
d = gpd.sjoin_nearest(centres, axes[["geometry"]], how="left", distance_col="dist")
hexa["dist_grand_axe_m"] = hexa["h3"].map(d.groupby("h3")["dist"].min()).round(0)

# --- 5. Contexte ---------------------------------------------------------------------------------
ix = gpd.overlay(hexa[["h3", "geometry"]], com[["commune", "geometry"]], how="intersection")
ix["a"] = ix.area
maj = ix.sort_values("a", ascending=False).drop_duplicates("h3").set_index("h3")["commune"]
hexa["commune"] = hexa["h3"].map(maj)
hexa["part_osm_commune_%"] = hexa["commune"].map(fiab.set_index("commune")["part_osm_%"])

# Densités et zones habitées
hexa["densite_hab_km2"] = (hexa["pop_estimee"] / hexa["surf_terre_km2"]).round(0)
hexa["emprise_bati_%"] = (100 * hexa["surf_bati_m2"] / (hexa["surf_terre_km2"] * 1e6)).round(1)
hexa["habite"] = hexa["pop_estimee"] >= 50
hexa["pop_estimee"] = hexa["pop_estimee"].round(1)

# --- 6. Contrôles et écriture ----------------------------------------------------------------------
print(f"Population totale de la grille : {hexa['pop_estimee'].sum():,.0f}".replace(",", " "))
print(f"Hexagones habités (>= 50 hab.) : {int(hexa['habite'].sum())} / {len(hexa)}")
print(f"Commerces : OSM {hexa.commerces_osm.sum()} | Overture {hexa.commerces_overture.sum()} "
      f"| total sans doublon {hexa.commerces_total.sum()}")
print(f"Routes : {hexa.routes_m.sum() / 1000:.0f} km")
print(hexa[["pop_estimee", "densite_hab_km2", "batiments", "commerces_total", "routes_m", "dist_grand_axe_m"]]
      .describe(percentiles=[.5, .9]).round(0).to_string())

sortie = interim / "grille_h3_r9.gpkg"
if sortie.exists():
    sortie.unlink()
hexa.to_file(sortie, layer="hexagones", driver="GPKG")
b.drop(columns=["pt"]).to_file(interim / "batiments_population.gpkg", layer="batiments", driver="GPKG")
hexa.drop(columns="geometry").to_csv(out_dir / "etape4_hexagones.csv", index=False, sep=";", decimal=",",
                                     encoding="utf-8-sig")
print("Écrit :", sortie)
