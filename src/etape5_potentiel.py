"""Étape 5 : estimation des commerces, barème de points sur 100 et choix des 50 zones.

1. Zone de chalandise : chaque case + ses 6 voisines (anneau H3 de rang 1).
2. Commerces : le nombre « normal » de commerces est appris dans les communes cartographiées rue par
   rue dans OSM (Biscuiterie et Grand Dakar, ~99 % de la couverture vient d'OSM). Deux méthodes sont
   comparées en validation croisée (un modèle de Poisson et une règle simple « 1 commerce pour N
   habitants ») ; la règle simple, la plus juste, est retenue.
   Commerces « normaux » d'une case = habitants x taux de ces communes (1 commerce pour ~64 habitants).
3. Barème : Demande (habitants de la zone) 50 pts et Accès (proximité d'un grand axe) 20 pts, notés
   selon le rang de la case parmi les cases habitées ; Concurrence 30 pts x min(1, normaux / connus) :
   on ne retire des points que si l'on connaît plus de commerces que la normale (« saturation » > 1),
   car une carte incomplète ne permet pas de conclure qu'un quartier manque de commerces.
4. Sélection : de la meilleure note à la moins bonne, en sautant toute case à moins de 600 m d'une
   zone déjà choisie, jusqu'à 50 zones.

Usage : python src/etape5_potentiel.py <dossier_data_projet>
"""
import sys
from pathlib import Path

import geopandas as gpd
import h3
import numpy as np
import pandas as pd
from shapely.geometry import Point
from sklearn.linear_model import PoissonRegressor
from sklearn.pipeline import make_pipeline
from sklearn.preprocessing import StandardScaler

CRS = 32628
REFERENCE = ["Biscuiterie", "Grand Dakar"]
POIDS = {"demande": 50, "concurrence": 30, "acces": 20}
VARIANTES = {"40/40/20": {"demande": 40, "concurrence": 40, "acces": 20},
             "60/20/20": {"demande": 60, "concurrence": 20, "acces": 20},
             "45/30/25": {"demande": 45, "concurrence": 30, "acces": 25}}
N_ZONES, DIST_MIN = 50, 600

data = Path(sys.argv[1])
projet = Path(__file__).resolve().parents[1]
interim, out_dir = data / "interim", projet / "outputs"

hexa = gpd.read_file(interim / "grille_h3_r9.gpkg", layer="hexagones")
com = gpd.read_file(interim / "limites_dakar.gpkg", layer="communes")

# --- 1. Part de chaque case dans les communes de référence -----------------------------------------
ref = com[com["commune"].isin(REFERENCE)]
ix = gpd.overlay(hexa[["h3", "geometry"]], ref[["commune", "geometry"]], how="intersection")
hexa["part_reference"] = hexa["h3"].map(ix.assign(a=ix.area).groupby("h3")["a"].sum()).fillna(0) / hexa.area
hexa["part_reference"] = hexa["part_reference"].clip(0, 1).round(3)

# --- 2. Modèle des commerces --------------------------------------------------------------------------
X_COLS = ["log_pop", "log_bati", "log_routes", "dist_axe_km"]
hexa["log_pop"] = np.log1p(hexa["pop_estimee"])
hexa["log_bati"] = np.log1p(hexa["surf_bati_m2"])
hexa["log_routes"] = np.log1p(hexa["routes_m"])
hexa["dist_axe_km"] = hexa["dist_grand_axe_m"] / 1000

train = hexa[(hexa["part_reference"] >= 0.9) & (hexa["pop_estimee"] > 0)].copy()
y = train["commerces_total"].to_numpy()
print(f"Apprentissage : {len(train)} cases entièrement dans {', '.join(REFERENCE)}, "
      f"{int(y.sum())} commerces, {int(train.pop_estimee.sum())} habitants")


def modele():
    return make_pipeline(StandardScaler(), PoissonRegressor(alpha=1.0, max_iter=1000))


# Validation : on apprend sur une commune et on prédit l'autre (et inversement)
print("Validation (apprendre sur une commune, deviner l'autre) :")
lignes = []
for test in REFERENCE:
    a, t = train[train["commune"] != test], train[train["commune"] == test]
    m = modele().fit(a[X_COLS], a["commerces_total"])
    taux = a["commerces_total"].sum() / a["pop_estimee"].sum()
    p_mod, p_taux = m.predict(t[X_COLS]), t["pop_estimee"] * taux
    lignes.append({"commune devinée": test, "cases": len(t), "réel": int(t.commerces_total.sum()),
                   "modèle": round(p_mod.sum()), "règle simple (taux)": round(p_taux.sum()),
                   "erreur moy. par case, modèle": round(np.abs(p_mod - t.commerces_total).mean(), 1),
                   "erreur moy. par case, taux": round(np.abs(p_taux - t.commerces_total).mean(), 1)})
val = pd.DataFrame(lignes)
print(val.to_string(index=False))

# Choix retenu : la règle simple. Avec 15 cases d'apprentissage, le modèle de Poisson se trompe
# beaucoup plus (il prédit 3 843 commerces à Biscuiterie au lieu de 735) : il est gardé seulement
# comme comparaison dans la validation.
TAUX = y.sum() / train["pop_estimee"].sum()
print(f"Règle retenue : 1 commerce pour {1 / TAUX:.0f} habitants (taux des communes de référence)")
hexa["commerces_normaux"] = (hexa["pop_estimee"] * TAUX).round(1)
hexa["carte_commerces"] = np.where(hexa["part_reference"] >= 0.5, "complète", "incomplète")
print(f"Commerces connus {hexa.commerces_total.sum():.0f} ; nombre « normal » pour la population "
      f"{hexa.commerces_normaux.sum():.0f}")

# --- 3. Zone de chalandise (case + 6 voisines) -----------------------------------------------------
idx = hexa.set_index("h3")
cles = set(idx.index)
voisins = {h: [v for v in h3.grid_disk(h, 1) if v in cles] for h in idx.index}
for col, nom in [("pop_estimee", "pop_zone"), ("commerces_total", "commerces_connus_zone"),
                 ("commerces_normaux", "commerces_normaux_zone")]:
    serie = idx[col]
    hexa[nom] = hexa["h3"].map({h: serie.loc[v].sum() for h, v in voisins.items()}).round(1)
# Saturation : commerces connus / commerces normaux. Au-dessus de 1, on sait qu'il y en a trop.
# En dessous de 1, soit le quartier en manque, soit la carte est incomplète : on ne pénalise pas.
hexa["saturation"] = (hexa["commerces_connus_zone"] / hexa["commerces_normaux_zone"].clip(lower=0.5)).round(2)

# --- 4. Barème de points (cases habitées seulement) --------------------------------------------------
ok = hexa["habite"].astype(bool)


def rang01(s):
    r = s.rank(method="average")
    return (r - 1) / (len(s) - 1)


crit = pd.DataFrame(index=hexa.index[ok])
crit["demande"] = rang01(hexa.loc[ok, "pop_zone"])
# Concurrence : tous les points si les commerces connus ne dépassent pas la normale ;
# 2 fois la normale → moitié des points ; 3 fois → un tiers, etc.
crit["concurrence"] = (1 / hexa.loc[ok, "saturation"].clip(lower=1))
crit["acces"] = rang01(-hexa.loc[ok, "dist_grand_axe_m"])


def note(poids):
    return sum(crit[k] * v for k, v in poids.items())


for k, v in POIDS.items():
    hexa.loc[ok, f"pts_{k}"] = (crit[k] * v).round(1)
hexa.loc[ok, "note"] = note(POIDS).round(1)

# --- 5. Sélection de 50 zones espacées d'au moins 600 m ---------------------------------------------
centres = gpd.GeoSeries([Point(lng, lat) for lat, lng in (h3.cell_to_latlng(h) for h in hexa["h3"])],
                        crs=4326, index=hexa.index).to_crs(CRS)
hexa["x"], hexa["y"] = centres.x.round(0), centres.y.round(0)


def choisir(notes):
    choisis = []
    for i in notes.sort_values(ascending=False).index:
        p = np.array([hexa.at[i, "x"], hexa.at[i, "y"]])
        if all(np.hypot(*(p - np.array([hexa.at[j, "x"], hexa.at[j, "y"]]))) >= DIST_MIN for j in choisis):
            choisis.append(i)
        if len(choisis) == N_ZONES:
            break
    return choisis


top = choisir(hexa.loc[ok, "note"])
hexa["rang"] = pd.NA
hexa.loc[top, "rang"] = range(1, len(top) + 1)
print(f"Zones choisies : {len(top)} ; note de la 1re {hexa.at[top[0], 'note']}, de la 50e {hexa.at[top[-1], 'note']}")

# Solidité : les zones choisies changent-elles si on modifie les poids ?
pts_top = np.array([[hexa.at[i, "x"], hexa.at[i, "y"]] for i in top])
print("Solidité du choix (zones retrouvées à moins de 600 m avec d'autres poids) :")
for nom, poids in VARIANTES.items():
    autre = choisir(note(poids))
    pts = np.array([[hexa.at[i, "x"], hexa.at[i, "y"]] for i in autre])
    communs = sum((np.hypot(*(pts_top - p).T) < DIST_MIN).any() for p in pts)
    print(f"  poids {nom} : {communs}/50 zones communes")

# --- 6. Résultats -----------------------------------------------------------------------------------
zones = hexa.loc[top].copy().sort_values("rang")
print(zones.groupby("commune").size().sort_values(ascending=False).to_string())
print(zones["carte_commerces"].value_counts().to_string())
print("Zones avec moins de 30 points de concurrence :", int((zones["pts_concurrence"] < 30).sum()))
cols = ["rang", "note", "pts_demande", "pts_concurrence", "pts_acces", "commune", "pop_zone",
        "commerces_connus_zone", "commerces_normaux_zone", "saturation", "dist_grand_axe_m",
        "carte_commerces", "h3", "x", "y"]
zw = zones.to_crs(4326)
zones_tab = zones[cols].assign(lat=zw.geometry.representative_point().y.round(5),
                               lon=zw.geometry.representative_point().x.round(5))
zones_tab.to_csv(out_dir / "etape5_50_zones.csv", index=False, sep=";", decimal=",", encoding="utf-8-sig")
print(zones_tab.head(10).drop(columns=["h3", "x", "y"]).to_string(index=False))
val.to_csv(out_dir / "etape5_validation_modele.csv", index=False, sep=";", decimal=",", encoding="utf-8-sig")

sortie = interim / "potentiel_h3_r9.gpkg"
if sortie.exists():
    sortie.unlink()
hexa.drop(columns=X_COLS).to_file(sortie, layer="hexagones", driver="GPKG")
gpd.GeoDataFrame(zones_tab, geometry=centres.loc[top].values, crs=CRS).to_file(sortie, layer="zones_50",
                                                                                driver="GPKG")
print("Écrit :", sortie)
