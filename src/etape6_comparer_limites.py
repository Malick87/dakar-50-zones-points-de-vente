"""Étape 6, partie 1 : comparer les limites actuelles avec les limites publiques (HDX + OSM).

Sources publiques :
- contour du département : HDX COD-AB Sénégal (sen_admin2, SEN.001.001), licence CC BY-IGO ;
- 19 communes : OpenStreetMap (boundary=administrative, admin_level=8), licence ODbL,
  découpées sur le contour HDX (les limites OSM débordent en mer).

Usage : python src/etape6_comparer_limites.py <dossier_data_projet>
"""
import re
import sys
import unicodedata
from pathlib import Path

import geopandas as gpd
import matplotlib.pyplot as plt
import pandas as pd
from matplotlib.lines import Line2D

data = Path(sys.argv[1])
projet = Path(__file__).resolve().parents[1]


def norm(s):
    s = str(s).replace("œ", "oe").replace("Œ", "OE")
    s = unicodedata.normalize("NFKD", s).encode("ascii", "ignore").decode().upper()
    s = re.sub(r"^COMMUNE (DE |DU )?", "", s)
    s = re.sub(r"[^A-Z ]", " ", s)
    return re.sub(r"\s+", " ", s).strip().replace("DAKAR PLATEAU", "PLATEAU")


actuel = gpd.read_file(data / "interim" / "limites_dakar.gpkg", layer="communes")
hdx = gpd.read_file(data / "raw" / "hdx" / "gdb" / "sen_admin_boundaries.gdb", layer="sen_admin2")
hdx = hdx[hdx["adm2_pcode"] == "SEN.001.001"].to_crs(32628)
terre = hdx.geometry.iloc[0].buffer(0)
osm = gpd.read_file(data / "raw" / "osm" / "limites_admin_osm.gpkg")
osm = osm[osm["admin_level"] == "8"].to_crs(32628)
actuel["k"], osm["k"] = actuel["commune"].map(norm), osm["name"].map(norm)
osm = osm[osm["k"].isin(actuel["k"])].copy()
osm["geometry"] = osm.intersection(terre)
assert len(osm) == 19, f"{len(osm)} communes OSM retrouvées au lieu de 19"

m = actuel.merge(osm[["k", "geometry"]].rename(columns={"geometry": "g"}), on="k")
m["surface_publique_km2"] = gpd.GeoSeries(m["g"], crs=32628).area / 1e6
m["recouvrement_%"] = [100 * a.intersection(b).area / a.union(b).area for a, b in zip(m.geometry, m["g"])]
tab = m[["commune", "surface_km2", "surface_publique_km2", "recouvrement_%"]].round(2)
tab = tab.sort_values("recouvrement_%")
print(tab.to_string(index=False))
tab.to_csv(projet / "outputs" / "etape6_comparaison_limites.csv", index=False, sep=";", decimal=",",
           encoding="utf-8-sig")

fig, ax = plt.subplots(figsize=(9, 8.6))
gpd.GeoSeries([terre], crs=32628).plot(ax=ax, color="#f2f2f2", edgecolor="none")
actuel.boundary.plot(ax=ax, color="#1F4E79", linewidth=1.6)
gpd.GeoSeries(m["g"], crs=32628).boundary.plot(ax=ax, color="#e6550d", linewidth=1.0, linestyle="--")
for _, r in m.iterrows():
    if r["recouvrement_%"] < 85:
        p = r.geometry.representative_point()
        ax.annotate(f"{r['commune']}\n{r['recouvrement_%']:.0f} %", (p.x, p.y), ha="center", fontsize=7.5,
                    fontweight="bold", color="#7f2704",
                    bbox=dict(boxstyle="round,pad=0.2", fc="white", ec="#e6550d", alpha=0.9))
ax.legend(handles=[Line2D([], [], color="#1F4E79", lw=1.6, label="Limites actuelles (fichier non publiable)"),
                   Line2D([], [], color="#e6550d", lw=1.0, ls="--", label="Limites publiques (OSM découpé par HDX)")],
          loc="lower left", fontsize=8)
ax.set_title("Étape 6 : limites actuelles et limites publiques des 19 communes", fontsize=12)
ax.set_axis_off()
ax.annotate("Sources : HDX COD-AB Sénégal (CC BY-IGO), © contributeurs OpenStreetMap (ODbL). UTM 28N.",
            (0, -0.01), xycoords="axes fraction", fontsize=6.5, color="#555")
fig.savefig(projet / "outputs" / "etape6_comparaison_limites.png", dpi=150, bbox_inches="tight")
print("Carte et tableau écrits dans outputs/")
