"""Étape 3b : deuxième source de commerces (Overture Maps Places) et comparaison avec OSM.

Téléchargement (fait une fois, emprise du département) :
    overturemaps download --bbox=-17.55,14.64,-17.39,14.81 -f geoparquet --type=place \
        -o <data>/raw/overture/places_dakar_bbox.parquet

Sorties : couche « commerces_overture » dans <data>/interim/donnees_dakar.gpkg,
          outputs/etape3b_comparaison_communes.csv et outputs/etape3b_comparaison_sources.png

Usage : python src/etape3b_overture.py <dossier_data_projet>
"""
import sys
from pathlib import Path

import geopandas as gpd
import matplotlib.pyplot as plt
import pandas as pd

CRS_METRIQUE = 32628
data = Path(sys.argv[1])
projet = Path(__file__).resolve().parents[1]
gpkg = data / "interim" / "donnees_dakar.gpkg"
lim = data / "interim" / "limites_dakar.gpkg"

com = gpd.read_file(lim, layer="communes")
dept = gpd.read_file(lim, layer="departement")
osm = gpd.read_file(gpkg, layer="commerces")

g = gpd.read_parquet(data / "raw" / "overture" / "places_dakar_bbox.parquet").set_crs(4326, allow_override=True)
print("Overture, emprise rectangulaire :", len(g))


def niveau(t, i):
    try:
        return t["hierarchy"][i]
    except Exception:
        return None


g["categorie"] = g["taxonomy"].map(lambda t: niveau(t, 0))
g["type"] = g["basic_category"]
g["nom"] = g["names"].map(lambda n: n.get("primary") if isinstance(n, dict) else None)
g["source"] = g["sources"].map(lambda s: ",".join(sorted({x["dataset"] for x in s})) if s is not None else None)
print("Sources :", g["source"].value_counts().head(5).to_dict())

ov = g[g["categorie"] == "shopping"][["id", "nom", "type", "confidence", "source", "geometry"]].to_crs(CRS_METRIQUE)
ov = gpd.sjoin(ov, com[["commune", "geometry"]], predicate="within", how="inner").drop(columns="index_right")
print("Overture, commerces (catégorie shopping) dans le département :", len(ov))

# Doublons probables entre les deux sources : un commerce Overture à moins de 25 m d'un commerce OSM
proche = gpd.sjoin_nearest(ov[["id", "geometry"]], osm[["geometry"]], max_distance=25, how="left",
                           distance_col="d")
ov["proche_osm_25m"] = ov["id"].isin(proche.loc[proche["d"].notna(), "id"])
print("Overture à moins de 25 m d'un commerce OSM :", int(ov["proche_osm_25m"].sum()))

t = com[["commune"]].copy()
t["osm"] = t["commune"].map(osm.groupby("commune").size()).fillna(0).astype(int)
t["overture"] = t["commune"].map(ov.groupby("commune").size()).fillna(0).astype(int)
t["overture_hors_osm"] = t["commune"].map(ov[~ov.proche_osm_25m].groupby("commune").size()).fillna(0).astype(int)
t["total_sans_doublon"] = t["osm"] + t["overture_hors_osm"]
t["part_osm_%"] = (100 * t["osm"] / t["total_sans_doublon"]).round(0)
t = t.sort_values("part_osm_%")
print(t.to_string(index=False))
print("TOTAL", t[["osm", "overture", "overture_hors_osm", "total_sans_doublon"]].sum().to_dict())

ov.to_file(gpkg, layer="commerces_overture", driver="GPKG")
t.to_csv(projet / "outputs" / "etape3b_comparaison_communes.csv", index=False, sep=";", decimal=",",
         encoding="utf-8-sig")

fig, axes = plt.subplots(1, 2, figsize=(16, 8))
for ax, pts, titre, coul in [(axes[0], osm, f"OpenStreetMap : {len(osm)} commerces", "#d7301f"),
                             (axes[1], ov, f"Overture Maps Places : {len(ov)} commerces", "#2b8cbe")]:
    dept.plot(ax=ax, color="#f2f2f2", edgecolor="#1F4E79", linewidth=1.5)
    com.boundary.plot(ax=ax, color="#1F4E79", linewidth=0.5)
    pts.plot(ax=ax, color=coul, markersize=2.5)
    for _, r in com.iterrows():
        if r["commune"] in ("Patte d'Oie", "Camberene", "Biscuiterie", "Grand Dakar", "Hann Bel Air"):
            p = r.geometry.representative_point()
            ax.annotate(r["commune"], (p.x, p.y), ha="center", fontsize=8,
                        bbox=dict(boxstyle="round,pad=0.15", fc="white", ec="none", alpha=0.8))
    ax.set_title(titre, fontsize=12)
    ax.set_axis_off()
fig.suptitle("Commerces : deux sources ouvertes, deux couvertures différentes", fontsize=14)
fig.text(0.01, 0.01, "Sources : © contributeurs OpenStreetMap (ODbL) ; Overture Maps Foundation, thème Places "
         "(CDLA Permissive 2.0). UTM 28N.", fontsize=8, color="#555")
out = projet / "outputs" / "etape3b_comparaison_sources.png"
fig.savefig(out, dpi=150, bbox_inches="tight")
print("Carte :", out)
