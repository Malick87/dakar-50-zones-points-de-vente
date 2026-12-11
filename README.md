# Où ouvrir 50 nouveaux points de vente à Dakar ?

Projet GeoAI construit uniquement sur des **données ouvertes**. Il découpe le département de Dakar
(19 communes, 1,28 million d'habitants) en petites cases hexagonales d'environ 0,1 km², donne à
chaque case une note sur 100, puis propose **50 zones** où ouvrir un point de vente.

**Résultat :** 👉 **[voir la carte interactive en ligne](https://malick87.github.io/dakar-50-zones-points-de-vente/outputs/carte_50_zones.html)**
(cliquez sur un rond rouge pour lire la fiche d'une zone) et [tableau des 50 zones](outputs/etape5_50_zones.csv).

![Note de chaque case et les 50 zones proposées](outputs/etape5_carte_note_50_zones.png)

## La méthode en une minute

Chaque case habitée reçoit des points, comme dans un barème d'examen :

| Critère | Points | Question posée | Comment on le mesure |
|---|---|---|---|
| Habitants | 50 | Y a-t-il du monde autour ? | Habitants de la case et de ses 6 voisines (environ 5 minutes à pied), classés parmi toutes les cases |
| Concurrence | 30 | Y a-t-il déjà trop de boutiques ? | Boutiques connues comparées au nombre « normal » pour ce nombre d'habitants |
| Accès | 20 | Est-ce facile d'accès ? | Distance à la grande route la plus proche, classée parmi toutes les cases |

On prend ensuite les cases de la meilleure note à la moins bonne, en sautant toute case à moins
de 600 m d'une zone déjà choisie, jusqu'à 50 zones.

## Étape par étape

1. **Environnement** : Python 3.13, geopandas, h3, osmnx, scikit-learn, folium.
2. **Zone d'étude** : département de Dakar et ses 19 communes d'arrondissement (limites de l'ANSD),
   en UTM 28N (EPSG:32628).
3. **Données ouvertes** : commerces et routes d'OpenStreetMap, commerces d'Overture Maps,
   bâtiments de Google Open Buildings, population du recensement 2023 de l'ANSD par commune.
4. **Grille H3** (résolution 9, 893 cases dont 751 habitées). La population de chaque commune est
   répartie sur ses bâtiments au prorata de leur surface au sol (bâtiments de confiance ≥ 0,70, hors
   zones industrielles, cimetières, voies ferrées et emprises de plus de 5 000 m²). Total contrôlé :
   1 278 470 habitants pour 1 278 469 au recensement.
5. **Note sur 100 et choix des 50 zones** (voir ci-dessous le traitement de la concurrence).
6. **Publication** : carte web, ce README, dépôt, article.

### Le problème des boutiques manquantes

Les cartes ouvertes ne recensent pas les boutiques de la même façon partout. Biscuiterie et
Grand Dakar ont été cartographiées rue par rue dans OpenStreetMap (environ 1 000 commerces chacune),
alors que Patte d'Oie n'en compte que 9. Lire ces chiffres tels quels ferait croire que les
quartiers peu cartographiés manquent de boutiques.

- Le **nombre « normal »** de boutiques est appris dans les deux communes bien cartographiées :
  **1 boutique pour 64 habitants**. Un modèle de Poisson (scikit-learn) a aussi été testé en
  validation croisée ; il se trompait beaucoup plus que cette règle simple, qui a donc été retenue
  ([détail](outputs/etape5_validation_modele.csv)).
- **Concurrence = 30 × min(1, normal / connu).** On ne retire des points que si l'on connaît *plus*
  de boutiques que la normale (centre du Plateau, une partie de Biscuiterie et de Grand Dakar). Une
  carte incomplète ne permet pas de dire qu'un quartier manque de boutiques : dans le doute, on ne
  pénalise pas.

## Résultats

- Notes des 50 zones : de **98,6** (n° 1, Parcelles Assainies : 36 511 habitants autour, grande
  route à 6 m) à **78,5**.
- Répartition : Grand Yoff 10, Parcelles Assainies 9, Cambérène, Médina et Ouakam 4 chacune,
  HLM, Sicap Liberté, Gueule Tapée-Fass-Colobane et Yoff 3, Biscuiterie et Fann-Point E-Amitié 2,
  Dieuppeul-Derklé, Patte d'Oie et Plateau 1.
- **Stabilité** : avec d'autres poids (40/40/20, 60/20/20, 45/30/25), on retrouve 49, 49 et 50 des
  50 zones.

| Rang | Commune | Note | Habitants autour | Grande route |
|---|---|---|---|---|
| 1 | Parcelles Assainies | 98,6 | 36 511 | 6 m |
| 2 | Biscuiterie | 96,8 | 28 709 | 2 m |
| 3 | HLM | 96,4 | 34 117 | 18 m |
| 4 | Grand Yoff | 96,1 | 28 192 | 3 m |
| 5 | Parcelles Assainies | 95,8 | 35 507 | 28 m |

## Limites

- **La concurrence est mal connue.** 48 des 50 zones sont dans des quartiers où la carte des
  boutiques est incomplète : la note y repose surtout sur les habitants et l'accès. Un relevé de
  terrain, ou la liste des points de vente d'un distributeur, rendrait ce critère mesurable.
- **La population est une estimation.** Elle suppose la même densité d'habitants par m² de bâti
  dans toute une commune, sans tenir compte de la hauteur des immeubles.
- **Pas de pouvoir d'achat ni de flux de passants** : aucune donnée ouverte fiable à cette échelle.
- **Les zones sont des pistes, pas des adresses** : chaque zone est à vérifier sur le terrain.

## Sources et licences

| Donnée | Source | Licence |
|---|---|---|
| Limites des communes | ANSD (Agence nationale de la statistique et de la démographie) | Fichier non redistribué ici |
| Population 2023 | ANSD, RGPH-5 2023, population par quartier, agrégée par commune ([ansd.sn](https://www.ansd.sn/donnees-recensements)) | Citer l'ANSD |
| Bâtiments | Google Open Buildings v3, tuile S2 « 0ec1 » | CC BY 4.0 et ODbL |
| Commerces et routes | © contributeurs OpenStreetMap (API Overpass, via osmnx), décembre 2026 | ODbL 1.0 |
| Commerces (2e source) | Overture Maps Foundation, thème Places, décembre 2026 | CDLA Permissive 2.0 |
| Fond de la carte web | Esri World Light Gray Canvas, OpenStreetMap | Attributions affichées sur la carte |
| Comparaison des limites (étape 6) | HDX, COD-AB Sénégal ; OpenStreetMap admin_level 8 | CC BY-IGO ; ODbL |

## Relancer le projet

Les données brutes et intermédiaires (plusieurs centaines de Mo) ne sont pas dans le dépôt. Elles
sont rangées dans un dossier à part, noté `<data>` ci-dessous, avec deux sous-dossiers `raw` et
`interim`.

```powershell
python -m venv venv-geoai
venv-geoai\Scripts\python.exe -m pip install -r requirements.txt
venv-geoai\Scripts\python.exe src\test_env.py
```

Puis, dans l'ordre :

| Script | Ce qu'il fait |
|---|---|
| `src/etape2_limites.py <limites_ANSD.shp> <data>` | Extrait les 19 communes du département de Dakar |
| `src/etape3_donnees.py <data>` | Télécharge commerces et routes OSM et les bâtiments Open Buildings (~165 Mo) |
| `src/etape3_controle.py <data>` | Contrôles et carte des données |
| `src/etape3b_overture.py <data>` | Commerces Overture (télécharger d'abord avec `overturemaps download`, commande en tête du script) |
| `src/etape4_grille_h3.py <data>` | Grille H3 et indicateurs par case |
| `src/etape4_cartes.py <data>` | Les 4 cartes de l'étape 4 |
| `src/etape5_potentiel.py <data>` | Note sur 100 et choix des 50 zones |
| `src/etape5_cartes.py <data>` | Cartes des notes et de la concurrence |
| `src/etape6_carte_web.py <data>` | Carte web `outputs/carte_50_zones.html` |

**Deux fichiers à préparer à la main :**

- **Limites des communes** : le fichier de l'ANSD n'est pas redistribué. Sans lui, on peut
  utiliser les communes d'OpenStreetMap (admin_level 8) découpées par le contour du département
  de HDX ; `src/etape6_comparer_limites.py` montre l'écart entre les deux (68 à 99 % de
  recouvrement selon la commune).
- **Population** : `<data>/interim/ansd_rgph5_2023_communes_dakar.csv`, population 2023 des
  19 communes, obtenue en additionnant les 422 quartiers du tableau de l'ANSD (région et département
  de Dakar).

**Sous Windows avec PostgreSQL/PostGIS installé**, ses variables `PROJ_LIB` et `GDAL_DATA` peuvent
casser rasterio (« proj.db contains DATABASE.LAYOUT.VERSION.MINOR… »). Faire alors pointer
`PROJ_DATA` et `GDAL_DATA` vers les dossiers `proj_data` et `gdal_data` fournis avec rasterio.

## Organisation

```
projet1-zones-dakar/
├── src/          scripts Python, un par étape
└── outputs/      cartes, tableaux et carte web (légers)
```

## Licence

Le code est sous licence MIT (voir [LICENSE](LICENSE)). Les données gardent leur propre licence
(voir « Sources et licences ») : citer leurs auteurs en cas de réutilisation des cartes et tableaux.
