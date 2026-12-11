"""Étape 4 : cartes de contrôle de la grille H3.

Produit une planche des 4 cartes (etape4_controle_grille.png) et chaque carte seule, avec le nom
des communes (etape4_carte1_densite.png … etape4_carte4_acces.png), pour le journal du projet.

Usage : python src/etape4_cartes.py <dossier_data_projet>
"""
import sys
from pathlib import Path

import geopandas as gpd
import matplotlib.patheffects as pe
import matplotlib.pyplot as plt
from matplotlib.colors import BoundaryNorm

data = Path(sys.argv[1])
projet = Path(__file__).resolve().parents[1]
out_dir = projet / "outputs"
hexa = gpd.read_file(data / "interim" / "grille_h3_r9.gpkg", layer="hexagones")
com = gpd.read_file(data / "interim" / "limites_dakar.gpkg", layer="communes")
dept = gpd.read_file(data / "interim" / "limites_dakar.gpkg", layer="departement")
SOURCES = ("Sources : ANSD RGPH-5 2023 (population répartie sur les bâtiments), Google Open Buildings v3, "
           "© contributeurs OpenStreetMap, Overture Maps. UTM 28N.")

# Noms courts pour l'étiquetage
NOMS = {"Gueule Tapee Fass Colobane": "Gueule Tapée\nFass Colobane", "Fann Point E Amitie": "Fann Point E\nAmitié",
        "Mermoz-Sacre Coeur": "Mermoz\nSacré-Cœur", "Parcelles Assainies": "Parcelles\nAssainies",
        "Dieuppeul Derkle": "Dieuppeul\nDerklé", "Hann Bel Air": "Hann Bel Air", "Sicap Liberte": "Sicap\nLiberté",
        "Camberene": "Cambérène", "Goree": "Gorée", "Medina": "Médina", "Hlm": "HLM", "Grand Yoff": "Grand Yoff",
        "Patte d'Oie": "Patte d'Oie", "Biscuiterie": "Biscuiterie", "Grand Dakar": "Grand Dakar"}

# Position des étiquettes (UTM 28N) là où les petites communes se chevauchent au centre
POS = {"Hann Bel Air": (238700, 1628800), "Hlm": (236850, 1628450), "Dieuppeul Derkle": (235850, 1629350),
       "Biscuiterie": (236100, 1627650), "Grand Dakar": (235600, 1626850),
       "Gueule Tapee Fass Colobane": (235900, 1625750), "Medina": (236400, 1624450),
       "Fann Point E Amitie": (234000, 1625000)}

CARTES = [
    ("etape4_carte1_densite", "densite_hab_km2", "Carte 1 : densité de population (habitants par km²)",
     [0, 2000, 10000, 20000, 35000, 50000, 90000], "YlOrRd"),
    ("etape4_carte2_bati", "emprise_bati_%", "Carte 2 : emprise bâtie (% du sol couvert de toits)",
     [0, 5, 15, 25, 35, 45, 100], "Greys"),
    ("etape4_carte3_commerces", "commerces_total", "Carte 3 : commerces connus (OSM + Overture)",
     [0, 1, 3, 6, 12, 25, 300], "PuBu"),
    ("etape4_carte4_acces", "dist_grand_axe_m", "Carte 4 : distance au grand axe le plus proche (m)",
     [0, 100, 200, 400, 800, 3000], "YlGn_r"),
]


def dessiner(ax, col, bornes, cmap, etiquettes=False):
    cm = plt.get_cmap(cmap, len(bornes) - 1)
    dept.plot(ax=ax, color="#f7f7f7", edgecolor="#1F4E79", linewidth=1.2)
    hexa.plot(ax=ax, column=col, cmap=cm, norm=BoundaryNorm(bornes, cm.N), edgecolor="white", linewidth=0.15,
              legend=True, legend_kwds={"shrink": 0.55, "spacing": "uniform"})
    com.boundary.plot(ax=ax, color="#1F4E79", linewidth=0.7)
    if etiquettes:
        for _, r in com.iterrows():
            if r["commune"] == "Goree":
                continue  # trop petite : nommée dans le texte
            p = r.geometry.representative_point()
            xy = POS.get(r["commune"], (p.x, p.y))
            ax.annotate(NOMS.get(r["commune"], r["commune"]), xy, ha="center", va="center", fontsize=7.5,
                        color="#0b2e4f", fontweight="bold",
                        path_effects=[pe.withStroke(linewidth=2.5, foreground="white")])
    ax.set_axis_off()


# Planche des 4 cartes
fig, axes = plt.subplots(2, 2, figsize=(15, 15))
for ax, (_, col, titre, bornes, cmap) in zip(axes.ravel(), CARTES):
    dessiner(ax, col, bornes, cmap)
    ax.set_title(titre.split(" : ", 1)[1].capitalize(), fontsize=12)
fig.suptitle(f"Étape 4 : grille H3 résolution 9 ({len(hexa)} hexagones, ~0,1 km²)", fontsize=15)
fig.text(0.01, 0.01, SOURCES, fontsize=8, color="#555")
fig.tight_layout()
fig.savefig(out_dir / "etape4_controle_grille.png", dpi=130, bbox_inches="tight")
plt.close(fig)

# Chaque carte seule, avec le nom des communes
for nom, col, titre, bornes, cmap in CARTES:
    fig, ax = plt.subplots(figsize=(9, 8.2))
    dessiner(ax, col, bornes, cmap, etiquettes=True)
    ax.set_title(titre, fontsize=13)
    ax.annotate(SOURCES, (0, 0), xycoords="axes fraction", fontsize=6.5, color="#555")
    fig.savefig(out_dir / f"{nom}.png", dpi=150, bbox_inches="tight")
    plt.close(fig)
    print("Carte :", out_dir / f"{nom}.png")
