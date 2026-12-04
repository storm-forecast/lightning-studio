"""Radar (RainViewer) numa caixa: radar.py <nome> <zoom> lat0 lat1 lon0 lon1 (zoom 6 para uma região, 7 para uma cidade).
Salva radar-<nome>.npz (quadros e classes de intensidade, -9 = sem cobertura) e radar-<nome>-cidades.json com as cidades sob chuva forte.
Use no cenas.py com RADARS['<nome>'] = load_radar('<nome>', lat0, lat1, lon0, lon1). Onde não há radar, use a chuva pelo satélite (layer='radar')."""
import io, json, math, sys, urllib.request
from concurrent.futures import ThreadPoolExecutor
from datetime import datetime, timezone
from pathlib import Path
import numpy as np
from PIL import Image
from cfg import OUT, REG
from lightning_video_engine.app import shorts_rain as sr
from lightning_video_engine.app import south_america_bulletin as sab
NOME = sys.argv[1]; Z, TS = int(sys.argv[2]), 512
LAT0, LAT1, LON0, LON1 = map(float, sys.argv[3:7])
N = TS * 2 ** Z
def px(lat, lon):
    s = math.sin(math.radians(lat)); return (lon + 180) / 360 * N, (0.5 - math.log((1 + s) / (1 - s)) / (4 * math.pi)) * N
x0, y0 = px(LAT1, LON0); x1, y1 = px(LAT0, LON1)
tx = range(int(x0 // TS), int(x1 // TS) + 1); ty = range(int(y0 // TS), int(y1 // TS) + 1)
idx = json.load(urllib.request.urlopen(sr.INDEX_URL, timeout=20))
host, past = idx['host'], idx['radar']['past']
def tile(a):
    path, x, y = a
    try: return a, np.asarray(Image.open(io.BytesIO(urllib.request.urlopen(f"{host}{path}/{TS}/{Z}/{x}/{y}/2/1_1.png", timeout=30).read())).convert('RGBA'))
    except Exception: return a, np.zeros((TS, TS, 4), np.uint8)
jobs = [(p['path'], x, y) for p in past for x in tx for y in ty]
with ThreadPoolExecutor(16) as ex: got = dict(ex.map(tile, jobs))
X0, Y0 = tx[0] * TS, ty[0] * TS
frames, classes, times = [], [], []
for p in past:
    big = np.zeros((len(ty) * TS, len(tx) * TS, 4), np.uint8)
    for i, x in enumerate(tx):
        for j, y in enumerate(ty): big[j*TS:(j+1)*TS, i*TS:(i+1)*TS] = got[(p['path'], x, y)]
    big = big[int(y0 - Y0):int(y1 - Y0), int(x0 - X0):int(x1 - X0)]
    rgb = big[..., :3].astype(np.int16); vis = big[..., 3] > 0
    cl = np.full(big.shape[:2], -9, np.int8)
    flat = rgb[vis]; d = np.abs(flat[:, None, :] - sr._COLORS[None]).max(2)
    c = sr._CLASS_OF[d.argmin(1)]; c[d.min(1) > sr.TOL] = -9; cl[vis] = c
    frames.append(big); classes.append(cl); times.append(datetime.fromtimestamp(p['time'], timezone.utc).strftime('%Y-%m-%dT%H:%M'))
classes = np.array(classes); H_, W_ = classes.shape[1:]
def ll(xp, yp):
    lon = xp / N * 360 - 180; lat = math.degrees(math.atan(math.sinh(math.pi * (1 - 2 * yp / N)))); return lat, lon
np.savez_compressed(OUT / f'radar-{NOME}.npz', frames=np.array(frames), classes=classes, times=np.array(times), box=np.array([x0, y0, x1, y1, N]))
print('quadros', times[0], '->', times[-1], 'UTC', 'grade', classes.shape)
last = classes[-1]
for k, n in enumerate(sr.CLASSES): print(f'  {n}: {(last == k).sum()} px')
places = [p for p in sab.load_places() if p[3] == REG['pais'] and p[5] >= REG['min_pop']]
res = []
for la, lo, nome, cc, uf, pop in places:
    xp, yp = px(la, lo); i, j = int(xp - x0), int(yp - y0)
    if not (0 <= i < W_ and 0 <= j < H_): continue
    r = max(2, int(15 * 2 ** (Z - 7)))
    win = classes[:, max(j-r, 0):j+r+1, max(i-r, 0):i+r+1]
    now = int(win[-1].max()); centro = int(classes[-1, j, i])
    forte = [int((w >= 2).sum()) for w in win]  # pixels com chuva forte ou mais, por quadro
    mins = 10 * sum(1 for w in classes[-6:, j, i] if w >= 2)
    res.append(dict(nome=nome, uf=uf, pop=pop, lat=la, lon=lo, max15km=now, centro=centro, forte_px=forte, minutos_forte_centro=mins))
res.sort(key=lambda c: (-c['max15km'], -c['forte_px'][-1]))
for c in res[:25]: print(f"{c['nome']} ({c['uf']}, {c['pop']}): max15km={sr.CLASSES[c['max15km']] if c['max15km']>=0 else c['max15km']} centro={c['centro']} forte_px={c['forte_px'][-6:]} min_forte={c['minutos_forte_centro']}")
(OUT / f'radar-{NOME}-cidades.json').write_text(json.dumps(dict(times=times, cidades=res), ensure_ascii=False))
