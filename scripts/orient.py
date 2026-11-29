"""Recale chaque profil sur le trait de côte dessiné et l'oriente vers la mer.

Usage : py scripts/orient.py data.json
Réécrit data.json en place (à lancer après prep.py ; on peut le relancer sans risque).

Pour chaque profil de `strip` :
- x, y   : point le plus proche sur le contour de l'île (celui que la page dessine) ;
- dx, dy : direction vers la mer, perpendiculaire à la côte.

La direction est la normale sortante du contour, déduite du sens de parcours de l'anneau
(elle est donc toujours du côté de la mer). On la lisse sur la plus grande fenêtre possible
(±150 m, puis ±75, ±37, ±18 m) tant que la barre ne traverse pas de terre sur ses premiers
110 m. Sur les côtes très découpées (Scandola, Piana, Bonifacio), si aucune fenêtre ne
convient, on tourne la direction du plus petit angle qui la fait sortir librement en mer.
"""
import sys, json, math
import numpy as np
import shapely.geometry as sg
from shapely.strtree import STRtree
from shapely import prepared

HS = (2.0, 1.0, 0.5, 0.25)                 # demi-fenêtres de lissage (1 unité carte ≈ 74 m au sol)
PROBE = (0.15, 0.3, 0.5, 0.8, 1.2, 1.5)    # points testés le long de la barre, jusqu'à ~110 m
path = sys.argv[1]
D = json.load(open(path, encoding='utf-8'))
S = D['strip']

lines, sign, polys = [], [], []
for r in D['outline']:
    a = np.array(r).reshape(-1, 2)
    if not np.allclose(a[0], a[-1]): a = np.vstack([a, a[:1]])
    lines.append(sg.LineString(a)); polys.append(sg.Polygon(a))
    # aire signée, repère écran (y vers le bas) : dit de quel côté de l'anneau est l'extérieur
    x, y = a[:, 0], a[:, 1]
    sign.append(1 if np.sum(x[:-1] * y[1:] - x[1:] * y[:-1]) > 0 else -1)
tree = STRtree(lines)
land = prepared.prep(sg.MultiPolygon(polys).buffer(0))

def normal(i, s, h):
    ln, L = lines[i], lines[i].length
    h = min(h, L / 4)
    a = ln.interpolate((s - h) % L); b = ln.interpolate((s + h) % L)
    tx, ty = b.x - a.x, b.y - a.y; n = math.hypot(tx, ty)
    if n < 1e-9: return None
    return sign[i] * ty / n, sign[i] * -tx / n   # côté extérieur = la mer

def score(x, y, nx, ny):
    """nombre de points de la barre qui tombent dans les terres"""
    return sum(land.contains(sg.Point(x + nx * d, y + ny * d)) for d in PROBE)

stats = {'lisse': 0, 'fenetre_reduite': 0, 'tournee': 0, 'bloquee': 0}
moved = []
for p in S:
    pt = sg.Point(p[0], p[1]); i = int(tree.nearest(pt)); ln = lines[i]
    s = ln.project(pt); q = ln.interpolate(s)
    moved.append(math.hypot(q.x - p[0], q.y - p[1]) * 74)
    best = None
    for k, h in enumerate(HS):
        nrm = normal(i, s, h)
        if nrm is None: continue
        sc = score(q.x, q.y, *nrm)
        if best is None or sc < best[0]: best = (sc, nrm, k)
        if sc == 0: break
    sc, (nx, ny), k = best
    if sc == 0:
        stats['lisse' if k == 0 else 'fenetre_reduite'] += 1
    else:
        # plus petite rotation qui libère la barre (5° par pas, jusqu'à ±120°)
        base = math.atan2(ny, nx); found = None
        for step in range(1, 25):
            for sgn_ in (1, -1):
                t = base + sgn_ * math.radians(5 * step); c = (math.cos(t), math.sin(t))
                if score(q.x, q.y, *c) == 0: found = c; break
            if found: break
        if found: nx, ny = found; stats['tournee'] += 1
        else: stats['bloquee'] += 1
    p[0], p[1] = round(q.x, 2), round(q.y, 2)
    p[5], p[6] = round(nx, 3), round(ny, 3)

with open(path, 'w', encoding='utf-8') as f:
    json.dump(D, f, ensure_ascii=False, separators=(',', ':'))
m = np.array(moved)
print(f'{len(S)} profils recalés sur la côte (déplacement médian {np.median(m):.0f} m, max {m.max():.0f} m)')
print('orientation :', stats)
