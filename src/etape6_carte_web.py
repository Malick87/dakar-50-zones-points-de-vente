"""Étape 6, partie 2 : carte web interactive des 50 zones (un seul fichier HTML, Leaflet via folium).

Couches : note sur 100 de chaque case habitée, 50 zones numérotées avec leur fiche, limites des communes.
Sortie : outputs/carte_50_zones.html

Usage : python src/etape6_carte_web.py <dossier_data_projet>
"""
import re
import sys
from pathlib import Path

import branca.colormap as bcm
import folium
import geopandas as gpd
from folium.features import DivIcon

data = Path(sys.argv[1])
projet = Path(__file__).resolve().parents[1]
g = data / "interim" / "potentiel_h3_r9.gpkg"
hexa = gpd.read_file(g, layer="hexagones").to_crs(4326)
zones = gpd.read_file(g, layer="zones_50").to_crs(4326).sort_values("rang")
com = gpd.read_file(data / "interim" / "limites_dakar.gpkg", layer="communes").to_crs(4326)

NOMS = {"Gueule Tapee Fass Colobane": "Gueule Tapée Fass Colobane", "Fann Point E Amitie": "Fann Point E Amitié",
        "Mermoz-Sacre Coeur": "Mermoz-Sacré-Cœur", "Dieuppeul Derkle": "Dieuppeul-Derklé",
        "Sicap Liberte": "Sicap Liberté", "Camberene": "Cambérène", "Goree": "Gorée", "Medina": "Médina",
        "Hlm": "HLM"}
nom = lambda c: NOMS.get(c, c)
fr = lambda x, d=0: f"{x:,.{d}f}".replace(",", " ").replace(".", ",")

# Cases habitées, géométries allégées
h = hexa[hexa["note"].notna()].copy()
h["geometry"] = h.geometry.simplify(0.00003)
h["commune_fr"] = h["commune"].map(nom)
h["note_txt"] = h["note"].map(lambda v: fr(v, 1))
h["hab_txt"] = h["pop_zone"].map(fr)
h = h[["h3", "commune_fr", "note", "note_txt", "hab_txt", "pts_demande", "pts_concurrence", "pts_acces", "geometry"]]

bornes = [0, 40, 55, 65, 75, 85, 100]
couleurs = ["#ffffcc", "#c7e9b4", "#7fcdbb", "#41b6c4", "#2c7fb8", "#253494"]
cmap = bcm.StepColormap(couleurs, index=bornes, vmin=0, vmax=100,
                        caption="Note de la case sur 100 (habitants 50 + concurrence 30 + accès 20)")

m = folium.Map(location=[14.716, -17.46], zoom_start=13, tiles=None, control_scale=True)
# (les tuiles CartoDB demandent maintenant une clé : on utilise le fond gris d'Esri et OSM)
folium.TileLayer(
    "https://server.arcgisonline.com/ArcGIS/rest/services/Canvas/World_Light_Gray_Base/MapServer/tile/{z}/{y}/{x}",
    attr="Esri, HERE, Garmin, © contributeurs OpenStreetMap", name="Fond clair", max_zoom=16).add_to(m)
folium.TileLayer("OpenStreetMap", name="Fond OpenStreetMap", show=False).add_to(m)

folium.GeoJson(
    h, name="Note de chaque case",
    style_function=lambda f: {"fillColor": cmap(f["properties"]["note"]), "color": "white", "weight": 0.3,
                              "fillOpacity": 0.65},
    highlight_function=lambda f: {"weight": 2, "color": "#d7301f"},
    tooltip=folium.GeoJsonTooltip(fields=["commune_fr", "note_txt", "hab_txt"],
                                  aliases=["Commune", "Note sur 100", "Habitants autour"], sticky=True),
).add_to(m)

folium.GeoJson(
    com.assign(nom_fr=com["commune"].map(nom))[["nom_fr", "geometry"]], name="Communes",
    style_function=lambda f: {"fill": False, "color": "#1F4E79", "weight": 1.6},
    tooltip=folium.GeoJsonTooltip(fields=["nom_fr"], aliases=["Commune"]),
).add_to(m)


def phrase_rang(part, comparatif, extreme):
    """part = points obtenus / points possibles (0 à 1) = part des cases que la zone dépasse."""
    p = round(100 * part)
    return extreme if p >= 99 else f"C'est {comparatif} que pour {p} % des cases de Dakar."


def fiche(z):
    """Fiche en phrases simples : le pourquoi de chaque groupe de points."""
    gmaps = f"https://www.google.com/maps/search/?api=1&query={z['lat']},{z['lon']}"
    connus, normal, sat = z["commerces_connus_zone"], z["commerces_normaux_zone"], z["saturation"]
    if sat > 1:
        txt_conc = (f"On connaît {fr(connus)} boutiques autour, soit {fr(sat, 1)} fois plus que les {fr(normal)} "
                    f"qu'on attendrait pour ce nombre d'habitants. On retire donc des points.")
    elif z["carte_commerces"] == "complète":
        txt_conc = (f"On connaît {fr(connus)} boutiques autour, pas plus que les {fr(normal)} qu'on attendrait "
                    f"pour ce nombre d'habitants. Aucun point retiré.")
    else:
        txt_conc = (f"Les cartes ne montrent que {fr(connus)} boutiques autour, mais elles sont incomplètes "
                    f"dans ce quartier : il y en a sûrement plus. Dans le doute, aucun point retiré.")
    txt_hab = (f"{fr(z['pop_zone'])} personnes vivent à moins de 5 minutes à pied. "
               + phrase_rang(z["pts_demande"] / 50, "plus", "C'est l'un des coins les plus peuplés de Dakar."))
    txt_acc = (f"La grande route la plus proche est à {fr(z['dist_grand_axe_m'])} m. "
               + phrase_rang(z["pts_acces"] / 20, "plus près", "C'est au bord d'une grande route."))

    def bloc(titre, pts, sur, texte):
        return (f'<div style="margin-top:7px"><div style="display:flex;justify-content:space-between">'
                f'<b>{titre}</b><span><b>{fr(pts, 1)}</b> / {sur}</span></div>'
                f'<div style="color:#333;line-height:1.35">{texte}</div></div>')

    return f"""
    <div style="font-family:Arial;font-size:12.5px;width:270px">
      <div style="font-size:15px;font-weight:bold;color:#d7301f">Zone n° {int(z['rang'])} sur 50</div>
      <div><b>{nom(z['commune'])}</b></div>
      <div style="font-size:22px;font-weight:bold;color:#253494;margin-top:4px">{fr(z['note'], 1)}
        <span style="font-size:13px">/ 100</span></div>
      <div style="color:#555">La note additionne les 3 groupes de points ci-dessous.</div>
      {bloc("Habitants", z["pts_demande"], 50, txt_hab)}
      {bloc("Concurrence", z["pts_concurrence"], 30, txt_conc)}
      {bloc("Accès", z["pts_acces"], 20, txt_acc)}
      <div style="margin-top:8px"><a href="{gmaps}" target="_blank">Voir l'endroit dans Google Maps</a></div>
    </div>"""


couche_zones = folium.FeatureGroup(name="Les 50 zones proposées")
for _, z in zones.iterrows():
    folium.Marker(
        [z.geometry.y, z.geometry.x],
        icon=DivIcon(icon_size=(26, 26), icon_anchor=(13, 13),
                     html=f'<div style="width:24px;height:24px;border-radius:12px;background:#d7301f;'
                          f'border:2px solid white;color:white;font:bold 11px Arial;text-align:center;'
                          f'line-height:24px;box-shadow:0 0 3px #555">{int(z["rang"])}</div>'),
        # la carte se décale pour que la fiche ne passe pas sous le titre (en haut à gauche)
        popup=folium.Popup(fiche(z), max_width=320, auto_pan_padding_top_left=[30, 190],
                           auto_pan_padding_bottom_right=[230, 30]),
        tooltip=f"Zone n° {int(z['rang'])} : {nom(z['commune'])}, {fr(z['note'], 1)} / 100",
    ).add_to(couche_zones)
couche_zones.add_to(m)

# Légende maison (en bas à gauche), plus lisible que la barre de couleurs par défaut
cases = "".join(
    f'<div style="display:flex;align-items:center;margin:2px 0"><span style="display:inline-block;width:18px;'
    f'height:12px;background:{c};border:1px solid #999;margin-right:6px"></span>{a} à {b}</div>'
    for c, a, b in zip(couleurs[::-1], bornes[-2::-1], bornes[:0:-1]))
# Titre et légende repliables (<details>) : ouverts sur ordinateur, repliés sur téléphone.
TELEPHONE = "(max-width: 640px)"
style = f"""
<style>
  .panneau {{position:fixed;z-index:650;background:white;border-radius:6px;
             box-shadow:0 1px 5px rgba(0,0,0,.35);font-family:Arial}}
  .panneau summary {{cursor:pointer;list-style:none}}
  .panneau summary::-webkit-details-marker {{display:none}}
  .panneau summary::after {{content:" ▾";color:#888;font-size:12px}}
  .panneau[open] summary::after {{content:" ▴"}}
  #titre {{top:12px;left:55px;padding:10px 14px;max-width:380px}}
  #legende {{bottom:45px;left:12px;padding:8px 10px;font-size:12px}}
  @media {TELEPHONE} {{
    #titre {{left:50px;right:58px;max-width:none;padding:7px 10px}}
    #titre summary {{font-size:13.5px !important}}
    #legende {{bottom:38px;left:8px}}
  }}
</style>
<script>
  document.addEventListener("DOMContentLoaded", function () {{
    if (window.matchMedia("{TELEPHONE}").matches) {{
      document.querySelectorAll("details.panneau").forEach(function (d) {{ d.removeAttribute("open"); }});
    }}
  }});
</script>"""
m.get_root().header.add_child(folium.Element(style))

# Titre de l'onglet et aperçu du lien quand on le partage (LinkedIn, WhatsApp, Facebook…)
SITE = "https://malick87.github.io/dakar-50-zones-points-de-vente"
TITRE_PAGE = "Où ouvrir 50 points de vente à Dakar ? Carte interactive"
DESCRIPTION = ("50 zones proposées pour ouvrir un point de vente à Dakar, notées sur 100 selon les habitants "
               "autour, la concurrence et l'accès aux grandes routes. Analyse GeoAI sur données ouvertes.")
meta = f"""
<title>{TITRE_PAGE}</title>
<meta name="description" content="{DESCRIPTION}">
<meta property="og:type" content="website">
<meta property="og:title" content="{TITRE_PAGE}">
<meta property="og:description" content="{DESCRIPTION}">
<meta property="og:url" content="{SITE}/outputs/carte_50_zones.html">
<meta property="og:image" content="{SITE}/outputs/etape5_carte_note_50_zones.png">
<meta property="og:locale" content="fr_FR">
<meta name="twitter:card" content="summary_large_image">"""
m.get_root().header.add_child(folium.Element(meta))

legende = f"""
<details id="legende" class="panneau" open>
  <summary style="font-weight:bold">Légende</summary>
  <div style="font-weight:bold;margin:4px 0">Note de la case sur 100</div>
  {cases}
  <div style="display:flex;align-items:center;margin-top:6px"><span style="display:inline-block;width:16px;
       height:16px;border-radius:8px;background:#d7301f;border:2px solid white;box-shadow:0 0 2px #555;
       margin-right:6px"></span>Zone proposée (n° = rang)</div>
</details>"""
m.get_root().html.add_child(folium.Element(legende))

titre = """
<details id="titre" class="panneau" open>
  <summary style="font-size:16px;font-weight:bold;color:#1F4E79">Où ouvrir 50 nouveaux points de vente à Dakar ?</summary>
  <div style="font-size:12px;margin-top:4px">Chaque case (~0,1 km²) reçoit une note sur 100 : habitants autour (50 pts),
  concurrence connue (30 pts), accès à un grand axe (20 pts). <b>Touchez ou cliquez sur un rond rouge</b> pour lire la
  fiche d'une zone.</div>
  <div style="font-size:10.5px;color:#555;margin-top:6px">Sources : ANSD (RGPH-5 2023, limites administratives),
  Google Open Buildings v3 (CC BY 4.0), © contributeurs OpenStreetMap (ODbL), Overture Maps (CDLA 2.0).
  Données ouvertes uniquement.</div>
</details>"""
m.get_root().html.add_child(folium.Element(titre))
folium.LayerControl(collapsed=False).add_to(m)
m.fit_bounds([[14.66, -17.54], [14.79, -17.40]])

out = projet / "outputs" / "carte_50_zones.html"
m.save(out)

# Sur téléphone : choix des couches replié en icône, marges des fiches adaptées au petit écran.
# (folium écrit ces options en JSON fixe ; on les remplace par une expression évaluée dans le navigateur)
html = out.read_text(encoding="utf-8")
tel = f'window.matchMedia("{TELEPHONE}").matches'
remplacements = {
    r'"collapsed":\s*false': f'"collapsed": {tel}',
    r'"autoPanPaddingTopLeft":\s*\[\s*30,\s*190,?\s*\]': f'"autoPanPaddingTopLeft": ({tel} ? [10, 80] : [30, 190])',
    r'"autoPanPaddingBottomRight":\s*\[\s*230,\s*30,?\s*\]':
        f'"autoPanPaddingBottomRight": ({tel} ? [10, 20] : [230, 30])',
}
for motif, apres in remplacements.items():
    html, n = re.subn(motif, apres, html)
    if n == 0:
        raise SystemExit(f"Option introuvable dans le HTML : {motif}")
out.write_text(html, encoding="utf-8")
print("Écrit :", out, f"({out.stat().st_size / 1e6:.1f} Mo)")
