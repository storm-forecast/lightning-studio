"""Plano B quando a release da Trovox não cobre o dia: GFS (NOAA) via Open-Meteo. Uso: gfs.py AAAA-MM-DD (dia local).
Chuva das 6h às 24h, CAPE máximo das 12h às 22h (hora local). No vídeo: "modelo GFS (NOAA) · análise Trovox".
Níveis: 3 alto (CAPE >= 2000 e chuva >= 15 mm, ou chuva >= 40 com CAPE >= 1000); 2 moderado (CAPE >= 1000 e chuva >= 5); 1 baixo (CAPE >= 500 e chuva >= 2).
Salva gfs.npz, risco.npz e risco.json (o mesmo formato do risco.py)."""
import json, sys, time, urllib.request
from urllib.parse import quote
import numpy as np
from cfg import OUT, REG
from _zonas import mascara, zonas
dia = sys.argv[1]
lon0, lon1, lat0, lat1 = REG['grade']; s = REG['gfs_passo']
lons = np.arange(lon0, lon1 + 0.01, s); lats = np.arange(lat1, lat0 - 0.01, -s)
gx, gy = np.meshgrid(lons, lats); dentro = mascara(gx, gy, raio=s / 2)
idx = np.where(dentro.ravel())[0]; print('pontos', len(idx))
P = np.full((gx.size, 24), np.nan, np.float32); C = P.copy()
for k0 in range(0, len(idx), 150):
    b = idx[k0:k0 + 150]
    url = ('https://api.open-meteo.com/v1/forecast?latitude=' + ','.join(f'{gy.ravel()[i]:.2f}' for i in b) + '&longitude=' + ','.join(f'{gx.ravel()[i]:.2f}' for i in b)
           + f"&hourly=precipitation,cape&models=gfs_seamless&timezone={quote(REG['tz'], safe='')}&start_date={dia}&end_date={dia}")
    d = None
    for _ in range(8):
        try: d = json.load(urllib.request.urlopen(url, timeout=60)); break
        except Exception as e: print('de novo', e); time.sleep(65)
    assert d is not None, k0
    time.sleep(16)
    for i, r in zip(b, d if isinstance(d, list) else [d]):
        h = r['hourly']
        P[i] = np.array([x if x is not None else np.nan for x in h['precipitation']], float); C[i] = np.array([x if x is not None else np.nan for x in h['cape']], float)
P = P.reshape(*gx.shape, 24); C = C.reshape(*gx.shape, 24)
np.savez_compressed(OUT / 'gfs.npz', P=P, C=C, lons=lons, lats=lats, br=dentro)
rain = np.nansum(P[..., 6:24], -1); cape = np.nanmax(C[..., 12:22], -1)
lvl = np.select([((cape >= 2000) & (rain >= 15)) | ((rain >= 40) & (cape >= 1000)), (cape >= 1000) & (rain >= 5), (cape >= 500) & (rain >= 2)], [3, 2, 1], 0)
lvl[~dentro] = 0
print('pontos por nível', [int((lvl == k).sum()) for k in range(4)], 'chuva max', round(float(np.nanmax(rain[dentro])), 1))
zs = zonas(lvl, rain, np.clip(cape / 3000, 0, 1), gx, gy, lambda m, j: dict(cape_max=int(np.nanmax(cape[m]))))
for z in zs[:12]: print(z)
np.savez_compressed(OUT / 'risco.npz', lvl=lvl.astype(np.int8), rain=rain.astype(np.float32), cape=cape.astype(np.float32), lons=lons, lats=lats, br=dentro, modelo='gfs')
(OUT / 'risco.json').write_text(json.dumps(zs, ensure_ascii=False))
