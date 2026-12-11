"""Étape 3 : contrôles des données et carte de contrôle.

Usage : python src/etape3_controle.py <dossier_data_projet>
"""
import sys
from pathlib import Path

import geopandas as gpd
import matplotlib.pyplot as plt
import pandas as pd

data = Path(sys.argv[1])
projet = Path(__file__).resolve().parents[1]
g = data / "interim" / "donnees_dakar.gpkg"
lim = data / "interim" / "limites_dakar.gpkg"

com = gpd.read_file(lim, layer="communes")
dept = gpd.read_file(lim, layer="departement")
shops = gpd.read_file(g, layer="commerces")
roads = gpd.read_file(g, layer="routes")
bat = gpd.read_file(g, layer="batiments")
pop = pd.read_csv(data / "interim" / "ansd_rgph5_2023_communes_dakar.csv")

print("== Commerces OSM")
print("sans commune :", int(shops["commune"].isna().sum()))
print(shops["shop"].value_counts().head(12).to_string())

print("\n== Routes OSM")
print(roads.groupby("highway")["longueur_m"].sum().div(1000).round(0).sort_values(ascending=False).head(10).to_string())

print("\n== Bâtiments Open Buildings")
print("confiance :", bat["confidence"].describe()[["min", "25%", "50%", "75%"]].round(3).to_dict())
for s in (0.65, 0.70, 0.75):
    print(f"  confiance >= {s} : {(bat.confidence >= s).sum()} bâtiments")
print("surface (m²) :", bat["area_in_meters"].describe()[["min", "50%", "max"]].round(0).to_dict())
print("sans commune :", int(bat["commune"].isna().sum()))

# Synthèse par commune
t = com[["commune", "surface_km2"]].copy()
t["batiments"] = t["commune"].map(bat.groupby("commune").size())
t["surf_bati_ha"] = t["commune"].map(bat.groupby("commune")["area_in_meters"].sum() / 1e4).round(1)
t["commerces_osm"] = t["commune"].map(shops.groupby("commune").size()).fillna(0).astype(int)
norm = lambda s: s.upper().replace("-", " ").replace("'", "'").replace("DAKAR PLATEAU", "PLATEAU")
p = pop.assign(k=pop["commune_ansd"].map(norm)).set_index("k")["population"]
t["population"] = t["commune"].map(lambda c: p.get(norm(c)))
t["hab_par_commerce"] = (t["population"] / t["commerces_osm"].where(t["commerces_osm"] > 0)).round(0)
t["emprise_bati_%"] = (t["surf_bati_ha"] / (t["surface_km2"] * 100) * 100).round(1)
print("\n== Par commune")
print(t.sort_values("hab_par_commerce", ascending=False).to_string(index=False))
print("\nTOTAL : population", int(t.population.sum()), "| commerces", int(t.commerces_osm.sum()),
      "| hab/commerce", round(t.population.sum() / t.commerces_osm.sum()))
t.to_csv(projet / "outputs" / "etape3_synthese_communes.csv", index=False, sep=";", decimal=",", encoding="utf-8-sig")

# Carte de contrôle
fig, axes = plt.subplots(1, 2, figsize=(16, 8))
ax = axes[0]
dept.plot(ax=ax, color="#f2f2f2", edgecolor="#1F4E79", linewidth=1.5)
bat.plot(ax=ax, color="#7a7a7a", linewidth=0)
com.boundary.plot(ax=ax, color="white", linewidth=0.6)
ax.set_title(f"Bâtiments Google Open Buildings : {len(bat):,}".replace(",", " "), fontsize=12)
ax.set_axis_off()
ax = axes[1]
dept.plot(ax=ax, color="#f2f2f2", edgecolor="#1F4E79", linewidth=1.5)
roads.plot(ax=ax, color="#bdbdbd", linewidth=0.3)
shops.plot(ax=ax, color="#d7301f", markersize=2.5)
com.boundary.plot(ax=ax, color="#1F4E79", linewidth=0.5)
ax.set_title(f"Routes ({roads.longueur_m.sum() / 1000:.0f} km) et commerces OSM ({len(shops)})", fontsize=12)
ax.set_axis_off()
fig.suptitle("Étape 3 : données ouvertes, département de Dakar", fontsize=14)
fig.text(0.01, 0.01, "Sources : Google Open Buildings v3 (CC BY 4.0), © contributeurs OpenStreetMap (ODbL), "
         "ANSD RGPH-5 2023. UTM 28N.", fontsize=8, color="#555")
out = projet / "outputs" / "etape3_controle_donnees.png"
fig.savefig(out, dpi=150, bbox_inches="tight")
print("Carte :", out)
