"""Étape 5 : cartes des résultats (note sur 100 et 50 zones ; zones déjà saturées en commerces).

Usage : python src/etape5_cartes.py <dossier_data_projet>
"""
import sys
from pathlib import Path

import geopandas as gpd
import matplotlib.patheffects as pe
import matplotlib.pyplot as plt
from matplotlib.colors import BoundaryNorm, ListedColormap
from matplotlib.patches import Patch

data = Path(sys.argv[1])
projet = Path(__file__).resolve().parents[1]
out_dir = projet / "outputs"
g = data / "interim" / "potentiel_h3_r9.gpkg"
hexa = gpd.read_file(g, layer="hexagones")
zones = gpd.read_file(g, layer="zones_50")
com = gpd.read_file(data / "interim" / "limites_dakar.gpkg", layer="communes")
dept = gpd.read_file(data / "interim" / "limites_dakar.gpkg", layer="departement")
SOURCES = ("Sources : ANSD RGPH-5 2023, Google Open Buildings v3, © contributeurs OpenStreetMap, "
           "Overture Maps. UTM 28N.")
NOMS = {"Gueule Tapee Fass Colobane": "Gueule Tapée\nFass Colobane", "Fann Point E Amitie": "Fann Point E\nAmitié",
        "Mermoz-Sacre Coeur": "Mermoz\nSacré-Cœur", "Parcelles Assainies": "Parcelles\nAssainies",
        "Dieuppeul Derkle": "Dieuppeul\nDerklé", "Sicap Liberte": "Sicap\nLiberté", "Camberene": "Cambérène",
        "Goree": "Gorée", "Medina": "Médina", "Hlm": "HLM"}
POS = {"Hann Bel Air": (238700, 1628800), "Hlm": (236850, 1628450), "Dieuppeul Derkle": (235850, 1629350),
       "Biscuiterie": (236100, 1627650), "Grand Dakar": (235600, 1626850),
       "Gueule Tapee Fass Colobane": (235900, 1625750), "Medina": (236400, 1624450),
       "Fann Point E Amitie": (234000, 1625000)}


def fond(ax, etiquettes=True):
    dept.plot(ax=ax, color="#f7f7f7", edgecolor="#1F4E79", linewidth=1.2)


def communes(ax, couleur="#0b2e4f", taille=7):
    com.boundary.plot(ax=ax, color="#1F4E79", linewidth=0.7)
    for _, r in com.iterrows():
        if r["commune"] == "Goree":
            continue
        p = r.geometry.representative_point()
        ax.annotate(NOMS.get(r["commune"], r["commune"]), POS.get(r["commune"], (p.x, p.y)), ha="center",
                    va="center", fontsize=taille, color=couleur, alpha=0.85, fontstyle="italic",
                    path_effects=[pe.withStroke(linewidth=2.2, foreground="white")])


# --- Carte A : note sur 100 et 50 zones -------------------------------------------------------------
bornes = [0, 40, 55, 65, 75, 85, 100]
cm = plt.get_cmap("YlGnBu", len(bornes) - 1)
fig, ax = plt.subplots(figsize=(9, 8.6))
fond(ax)
hexa[hexa["note"].isna()].plot(ax=ax, color="#e0e0e0", edgecolor="white", linewidth=0.15)
hexa[hexa["note"].notna()].plot(ax=ax, column="note", cmap=cm, norm=BoundaryNorm(bornes, cm.N),
                                edgecolor="white", linewidth=0.15, legend=True,
                                legend_kwds={"shrink": 0.5, "spacing": "uniform", "label": "Note sur 100"})
communes(ax)
for _, z in zones.iterrows():
    ax.plot(z.geometry.x, z.geometry.y, "o", ms=9.5, mfc="#d7301f", mec="white", mew=0.8)
    ax.annotate(str(int(z["rang"])), (z.geometry.x, z.geometry.y), ha="center", va="center", fontsize=5.6,
                color="white", fontweight="bold")
ax.legend(handles=[Patch(fc="#d7301f", ec="white", label="Zone proposée (n° = rang)"),
                   Patch(fc="#e0e0e0", label="Case non habitée (non notée)")], loc="lower left", fontsize=7.5,
          frameon=True)
ax.set_title("Étape 5 : note de chaque case et les 50 zones proposées", fontsize=13)
ax.set_axis_off()
ax.annotate(SOURCES, (0, -0.01), xycoords="axes fraction", fontsize=6.5, color="#555")
fig.savefig(out_dir / "etape5_carte_note_50_zones.png", dpi=150, bbox_inches="tight")
plt.close(fig)

# --- Carte B : où la concurrence a retiré des points ----------------------------------------------
hab = hexa[hexa["note"].notna()].copy()
hab["classe"] = 0
hab.loc[hab["saturation"] > 1, "classe"] = 1
hab.loc[hab["saturation"] > 2, "classe"] = 2
cmap = ListedColormap(["#d9e6f2", "#fdae61", "#d7191c"])
fig, ax = plt.subplots(figsize=(9, 8.6))
fond(ax)
hab.plot(ax=ax, column="classe", cmap=cmap, vmin=0, vmax=2, edgecolor="white", linewidth=0.15)
communes(ax)
ax.legend(handles=[Patch(fc="#d9e6f2", label="Pas plus de boutiques connues que la normale : 30 points"),
                   Patch(fc="#fdae61", label="1 à 2 fois la normale : 15 à 30 points"),
                   Patch(fc="#d7191c", label="Plus de 2 fois la normale : moins de 15 points")],
          loc="lower left", fontsize=7.5, frameon=True, title="Concurrence (normale : 1 boutique pour 64 hab.)",
          title_fontsize=7.5)
ax.set_title("Étape 5 : où la concurrence a retiré des points", fontsize=13)
ax.set_axis_off()
ax.annotate(SOURCES, (0, -0.01), xycoords="axes fraction", fontsize=6.5, color="#555")
fig.savefig(out_dir / "etape5_carte_concurrence.png", dpi=150, bbox_inches="tight")
plt.close(fig)
print("Cartes écrites dans", out_dir)
