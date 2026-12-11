"""Étape 2 : limites du département de Dakar et de ses 19 communes d'arrondissement.

Entrée  : couche des communes du Sénégal au format ANSD (champs REG, DEPT, CCRCA, COD_ENTITE),
          en UTM 28N (EPSG:32628).
Sortie  : <data>/interim/limites_dakar.gpkg, couches « departement » et « communes » (EPSG:32628),
          plus une carte de contrôle dans outputs/.

Usage :
    python src/etape2_limites.py <chemin_SEN_adm40.shp> <dossier_data_projet>
"""
import sys
from pathlib import Path

import geopandas as gpd
import matplotlib.pyplot as plt

CRS_METRIQUE = 32628  # UTM zone 28N
NB_COMMUNES_ATTENDU = 19

src = Path(sys.argv[1])
data = Path(sys.argv[2])
projet = Path(__file__).resolve().parents[1]
out_gpkg = data / "interim" / "limites_dakar.gpkg"
out_png = projet / "outputs" / "etape2_controle_limites.png"

# 1. Lecture et filtre sur le département
g = gpd.read_file(src)
if g.crs is None or g.crs.to_epsg() != CRS_METRIQUE:
    g = g.to_crs(CRS_METRIQUE)
communes = g[g["DEPT"].str.upper().str.strip() == "DAKAR"].copy()

# 2. Nettoyage
communes["geometry"] = communes.make_valid()
communes["commune"] = (communes["CCRCA"].str.replace(r"\s+", " ", regex=True).str.strip().str.title()
                       .str.replace("D'Oie", "d'Oie"))
communes = communes.rename(columns={"COD_ENTITE": "code_ansd"})[["code_ansd", "commune", "geometry"]]
communes["surface_km2"] = (communes.area / 1e6).round(3)
communes = communes.sort_values("code_ansd").reset_index(drop=True)

# 3. Département = fusion des communes.
# Les communes laissent entre elles des micro-vides de digitalisation (quelques m²) :
# une fermeture morphologique de 1 m (buffer +1 puis -1) les referme sans déplacer la côte.
union = communes.union_all().buffer(1, join_style="mitre").buffer(-1, join_style="mitre")
# Puis on bouche les derniers vides internes de moins de 1 000 m² (ex. 50 m² entre Hlm et Grand Yoff).
from shapely.geometry import MultiPolygon, Polygon
union = MultiPolygon([
    Polygon(p.exterior, [r for r in p.interiors if Polygon(r).area >= 1000])
    for p in getattr(union, "geoms", [union])
])
departement = gpd.GeoDataFrame(
    {"departement": ["Dakar"], "nb_communes": [len(communes)]},
    geometry=[union], crs=CRS_METRIQUE)
departement["surface_km2"] = round(departement.area.iloc[0] / 1e6, 3)

# 4. Contrôles
assert len(communes) == NB_COMMUNES_ATTENDU, f"{len(communes)} communes au lieu de {NB_COMMUNES_ATTENDU}"
assert communes["code_ansd"].is_unique, "codes ANSD en double"
assert communes.is_valid.all(), "géométries invalides"
somme = communes["surface_km2"].sum()
chevauchement = somme - departement["surface_km2"].iloc[0]
print(f"Communes : {len(communes)} | surface département : {departement['surface_km2'].iloc[0]:.2f} km²")
geom = departement.geometry.iloc[0]
parties = list(getattr(geom, "geoms", [geom]))
trous = sum(len(p.interiors) for p in parties)
print(f"Somme des communes : {somme:.2f} km² | écart avec le département : {chevauchement:.3f} km²")
print(f"Département : {len(parties)} parties (continent + îles), {trous} trou(s) interne(s)")
print(communes.drop(columns="geometry").to_string(index=False))

# 5. Écriture
out_gpkg.parent.mkdir(parents=True, exist_ok=True)
departement.to_file(out_gpkg, layer="departement", driver="GPKG")
communes.to_file(out_gpkg, layer="communes", driver="GPKG")
print("Écrit :", out_gpkg)

# 6. Carte de contrôle
fig, ax = plt.subplots(figsize=(11, 9))
communes.plot(ax=ax, column="commune", cmap="tab20", edgecolor="white", linewidth=0.8, legend=False)
departement.boundary.plot(ax=ax, color="#1F4E79", linewidth=2)
for _, r in communes.iterrows():
    p = r.geometry.representative_point()
    ax.annotate(r["commune"], (p.x, p.y), ha="center", fontsize=7.5,
                bbox=dict(boxstyle="round,pad=0.15", fc="white", ec="none", alpha=0.75))
ax.set_title(f"Département de Dakar : {len(communes)} communes d'arrondissement, "
             f"{departement['surface_km2'].iloc[0]:.1f} km²", fontsize=13)
ax.set_axis_off()
fig.text(0.01, 0.01, "Source : découpage administratif, codification ANSD. Projection UTM 28N (EPSG:32628).",
         fontsize=8, color="#555")
out_png.parent.mkdir(parents=True, exist_ok=True)
fig.savefig(out_png, dpi=150, bbox_inches="tight")
print("Carte :", out_png)
