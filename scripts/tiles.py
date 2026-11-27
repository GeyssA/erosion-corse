"""Télécharge les tuiles IGN (Géoplateforme, Licence Ouverte) autour de la Corse et les assemble
en blocs de 4x4 tuiles (1024 px) pour la page. Usage : python tiles.py data.json tiles_dir cache_dir"""
import sys, os, json, math, io, urllib.request
from concurrent.futures import ThreadPoolExecutor
from PIL import Image

DATA, OUT, CACHE = sys.argv[1], sys.argv[2], sys.argv[3]
d = json.load(open(DATA, encoding='utf-8'))
R = 20037508.342789244
LAYERS = {
    'plan': ('GEOGRAPHICALGRIDSYSTEMS.PLANIGNV2', 'image/png', 'png'),
    'ortho': ('ORTHOIMAGERY.ORTHOPHOTOS', 'image/jpeg', 'jpg'),
}
ZMIN, ZFULL, ZMAX, B = 8, 11, 13, 4

def tile_of(X, Y, z):
    n = 2 ** z; s = 2 * R / n
    return int((X + R) // s), int((R - Y) // s)

# points du littoral (mercator)
pts = [(d['ox'] + s[0] * d['K'], d['oy'] - s[1] * d['K']) for s in d['strip']]
for ring in d['outline']:
    pts += [(d['ox'] + ring[i] * d['K'], d['oy'] - ring[i + 1] * d['K']) for i in range(0, len(ring), 2)]
X0, Y1 = d['ox'], d['oy']; X1 = X0 + d['W'] * d['K']; Y0 = Y1 - d['H'] * d['K']

want = {}
for z in range(ZMIN, ZMAX + 1):
    ts = set()
    if z <= ZFULL:
        a = tile_of(X0, Y1, z); b = tile_of(X1, Y0, z)
        ts = {(x, y) for x in range(a[0], b[0] + 1) for y in range(a[1], b[1] + 1)}
    else:
        s = 2 * R / 2 ** z; buf = 3000
        for X, Y in pts:
            for ddx in (-buf, 0, buf):
                for ddy in (-buf, 0, buf):
                    ts.add(tile_of(X + ddx, Y + ddy, z))
    want[z] = ts
    print('z', z, len(ts))

def fetch(layer, z, x, y):
    name, fmt, ext = LAYERS[layer]
    p = os.path.join(CACHE, layer, str(z), f'{x}_{y}.{ext}')
    if os.path.exists(p): return p
    os.makedirs(os.path.dirname(p), exist_ok=True)
    url = ('https://data.geopf.fr/wmts?SERVICE=WMTS&REQUEST=GetTile&VERSION=1.0.0&STYLE=normal&TILEMATRIXSET=PM'
           f'&LAYER={name}&FORMAT={fmt}&TILEMATRIX={z}&TILEROW={y}&TILECOL={x}')
    for _ in range(3):
        try:
            with urllib.request.urlopen(urllib.request.Request(url, headers={'User-Agent': 'tiles-script'}), timeout=30) as r:
                data = r.read()
            open(p, 'wb').write(data); return p
        except Exception as e:
            err = e
    print('fail', layer, z, x, y, err); return None

index = {}
for layer in LAYERS:
    jobs = [(layer, z, x, y) for z, ts in want.items() for x, y in ts]
    with ThreadPoolExecutor(6) as ex:
        paths = dict(zip(jobs, ex.map(lambda j: fetch(*j), jobs)))
    def usable(p):
        if not p: return False
        try:
            from PIL import ImageStat
            return ImageStat.Stat(Image.open(p).convert('L')).mean[0] < 240  # tuiles blanches = pas d'image
        except Exception: return False
    good = {(z, x, y): p for (l, z, x, y), p in paths.items() if usable(p)}
    def tile_img(z, x, y):
        # tuile manquante : on agrandit la tuile parente
        if (z, x, y) in good: return Image.open(good[(z, x, y)]).convert('RGB')
        if z <= ZMIN: return None
        par = tile_img(z - 1, x // 2, y // 2)
        if par is None: return None
        ox, oy = (x % 2) * 128, (y % 2) * 128
        return par.crop((ox, oy, ox + 128, oy + 128)).resize((256, 256), Image.BICUBIC)
    blocks = {}
    for (l, z, x, y), p in paths.items():
        blocks.setdefault((z, x // B, y // B), []).append((x % B, y % B, (z, x, y)))
    idx = []
    for (z, bx, by), items in blocks.items():
        img = Image.new('RGB', (256 * B, 256 * B), (170, 211, 223) if layer == 'plan' else (30, 50, 70))
        bz, bxx, byy = items[0][2][0], items[0][2][1] // B, items[0][2][2] // B
        for ix in range(B):
            for iy in range(B):
                im = tile_img(bz, bxx * B + ix, byy * B + iy)
                if im is not None: img.paste(im, (ix * 256, iy * 256))
        out = os.path.join(OUT, layer, str(z), f'{bx}_{by}.jpg')
        os.makedirs(os.path.dirname(out), exist_ok=True)
        img.save(out, 'JPEG', quality=80 if layer == 'ortho' else 84, optimize=True, progressive=True)
        idx.append([z, bx, by])
    index[layer] = sorted(idx)
    print(layer, len(idx), 'blocs')
json.dump({'B': B, 'zmin': ZMIN, 'zmax': ZMAX, 'blocks': index}, open(os.path.join(OUT, 'index.json'), 'w'))
