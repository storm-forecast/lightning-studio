"""Previsão com o modelo da Trovox (release storm-forecast/lightning-data-prediction, baixada se faltar).
Uso: risco.py AAAA-MM-DD [--prob 12 18] [--chuva 18 24]  (horas UTC do dia; 24 = 00 UTC do dia seguinte)
- a probabilidade de raios de cada passo vale da hora marcada às 6 h seguintes (padrão 12 e 18 UTC = 09h-21h de Brasília);
- a chuva precip_6h termina na hora marcada (padrão 18 e 24 UTC).
Níveis: 3 alto (prob >= 0,6 e chuva >= 25 mm); 2 moderado (prob >= 0,45 e chuva >= 5); 1 baixo (prob >= 0,25 e chuva >= 1). Grade 0,25°.
Se a release não cobrir o dia, use gfs.py e diga "modelo GFS (NOAA)" no vídeo. Salva risco.npz e risco.json."""
import argparse, json
from datetime import datetime, timedelta
import h5py, numpy as np
from cfg import OUT, REG
from lightning_video_engine.app import south_america_bulletin as sab
from _zonas import mascara, zonas
ap = argparse.ArgumentParser(); ap.add_argument('dia'); ap.add_argument('--prob', type=int, nargs='+', default=[12, 18]); ap.add_argument('--chuva', type=int, nargs='+', default=[18, 24])
a = ap.parse_args(); d = datetime.fromisoformat(a.dia)
WP = [d + timedelta(hours=h) for h in a.prob]; W = [d + timedelta(hours=h) for h in a.chuva]
lon0, lon1, lat0, lat1 = REG['grade']
lons = np.arange(lon0, lon1 + 0.1, 0.25); lats = np.arange(lat1, lat0 - 0.1, -0.25)
gx, gy = np.meshgrid(lons, lats); dentro = mascara(gx, gy)
pf, rf = sab.fetch_release(OUT)
with h5py.File(pf) as p, h5py.File(rf) as r:
    pt, rt = sab.nc_times(p), sab.nc_times(r)
    print('release: raios', pt[0], '->', pt[-1], '| chuva', rt[0], '->', rt[-1], 'UTC')
    falta = [w for w in WP if w not in pt] + [w for w in W if w not in rt]
    assert not falta, f'a release não cobre {falta}: use gfs.py'
    la, lo = p['lat'][()], p['lon'][()]
    pj = np.abs(la[None] - lats[:, None]).argmin(1); pi = np.abs(lo[None] - lons[:, None]).argmin(1)
    per = np.array([p['prob-flash-ifs'][pt.index(w)] for w in WP])[:, pj[:, None], pi[None]]
    rla, rlo = r['lat'][()], ((r['lon'][()] + 180) % 360) - 180
    rj = np.abs(rla[None] - lats[:, None]).argmin(1); ri = np.abs(rlo[None] - lons[:, None]).argmin(1)
    parts = np.array([r['precip_6h'][rt.index(w)] for w in W])[:, rj[:, None], ri[None]]
prob = np.nanmax(per, 0); rain = parts.sum(0)
lvl = np.select([(prob >= 0.6) & (rain >= 25), (prob >= 0.45) & (rain >= 5), (prob >= 0.25) & (rain >= 1)], [3, 2, 1], 0)
lvl[~dentro] = 0
print('pontos por nível', [int((lvl == k).sum()) for k in range(4)], 'chuva max', round(float(rain[dentro].max()), 1), 'prob max', round(float(np.nanmax(prob[dentro])), 2))
zs = zonas(lvl, rain, prob, gx, gy, lambda m, j: dict(janelas_prob=[round(float(x), 2) for x in per.reshape(len(WP), -1)[:, j]],
                                                       janelas_chuva=[round(float(x), 1) for x in parts.reshape(len(W), -1)[:, j]]))
for z in zs[:14]: print(z)
np.savez_compressed(OUT / 'risco.npz', lvl=lvl.astype(np.int8), rain=rain.astype(np.float32), prob=prob.astype(np.float32), lons=lons, lats=lats, br=dentro, modelo='trovox')
(OUT / 'risco.json').write_text(json.dumps(zs, ensure_ascii=False))
