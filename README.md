# Érosion Corse

Carte interactive du recul du trait de côte en Corse, d'après l'**Indicateur national de l'érosion côtière (INEC), mise à jour 2026**, du Cerema.

Inspirée de la visualisation [England's Eroding Coast](https://visquill.com/gallery/england-coast-erosion) (NCERM 2024).

## Ce que montre la carte

- **863 km** de côte, un profil tous les 50 m (17 257 profils).
- **Barres** : chaque tronçon de côte porte une barre posée en mer.
  - « Les deux » périodes : mètres de côte perdus, empilés, de 1950 à 2000 (orange) puis de 2000 à 2020 (rouge).
  - Une seule période : taux moyen en m/an.
- **Couleurs** : la côte prend la couleur des classes officielles de l'INEC (tendance dominante du tronçon).
- **Loupe** : un cercle doré suit la souris, s'aimante sur la côte, la grossit et affiche les valeurs en étiquettes.
- **12 zones** du littoral (Plaine orientale, Cap Corse, Golfe de Porto…) avec leurs chiffres et les communes les plus touchées.

## Lancer en local

La page charge `data.json` : il faut un petit serveur web (ouvrir le fichier directement ne marche pas).

```
python -m http.server 8765
```

puis ouvrir <http://localhost:8765>.

## Refaire les données

1. Télécharger l'INEC 2026 sur [Géolittoral](https://www.geolittoral.developpement-durable.gouv.fr/telechargement-en-ligne-donnees-geolittoral-a802.html#indi_nat_erosion) (fichier `N_evol-INEC-2026_8periodes_metropole_espg2154_S.zip`), puis extraire les périodes P0 (1950–2020) et P2 (2000–2020).
2. `scripts/explore2.py` extrait la Corse de chaque période.
3. Télécharger les contours des communes de Corse (geo.api.gouv.fr, départements 2A et 2B).
4. `scripts/prep.py` produit `data.json` : contour de l'île, tronçons à plusieurs échelles, profils, zones et statistiques, en Web Mercator.
5. `py scripts/orient.py data.json` recale chaque profil sur le contour dessiné et l'oriente perpendiculairement à la côte, vers la mer (sans traverser de terre sur ses 110 premiers mètres). À relancer après chaque `prep.py`.

`scripts/tiles.py` téléchargeait des fonds Plan IGN et photos aériennes ; ils ne sont plus utilisés par la page.

## À savoir sur les données

- L'INEC décrit des **évolutions passées**, mesurées sur photographies aériennes (en Corse : 1948 ou 1951, parfois 1982, puis 2002, 2011 et 2019). Ce n'est pas une prévision.
- Le taux affiché est le taux officiel (régression linéaire pondérée, WLS). Un écart plus petit que l'incertitude est classé « non perceptible ».
- C'est un indicateur national : il ne remplace pas les études locales, comme celles du ROL Corse (BRGM).

## Sources et licences

- Données d'érosion : Cerema, [INEC 2026 sur data.gouv.fr](https://www.data.gouv.fr/datasets/6ad9eb466ec242fe5671d6fc), Licence Ouverte Etalab 2.0.
- Contours : IGN Admin Express via [geo.api.gouv.fr](https://geo.api.gouv.fr), Licence Ouverte Etalab 2.0.
