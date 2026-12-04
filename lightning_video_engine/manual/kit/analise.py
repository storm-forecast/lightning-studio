"""Raios da última hora: total na região, por estado (Brasil) e os núcleos de 0,5° com as cidades mais próximas. Salva resumo.json.
Use os números daqui no roteiro: nada de alerta vermelho sem raios ou radar que sustentem."""
import json
from datetime import datetime, timedelta
import numpy as np
from matplotlib.path import Path as MP
from cfg import OUT, ROOT, REG
from lightning_video_engine.app import south_america_bulletin as sab
rows = json.loads((OUT / 'glm-agora.json').read_text())
assert rows, 'sem raios: rode agora.py'
T = np.array([r[0] for r in rows]); A = np.array([r[1] for r in rows]); O = np.array([r[2] for r in rows])
end = datetime.strptime(T[-1], '%Y-%m-%dT%H:%M'); cut = lambda m: (end - timedelta(minutes=m)).strftime('%Y-%m-%dT%H:%M')
last, l20 = T > cut(60), T > cut(20)
C = json.loads((ROOT / 'templates/america-do-sul/contornos.json').read_text())
pts = np.column_stack([O, A])
dentro = np.zeros(len(A), bool)
for c in C['paises']:
    if c['nome'] == REG['contorno']:
        for r in c['aneis']: dentro |= MP(np.array(r)).contains_points(pts)
local = end + timedelta(hours=REG['utc'])
print('fim', T[-1], 'UTC =', f"{local:%Hh%M}", REG['cidade_hora'], '|', REG['nome'], 'última hora', int((last & dentro).sum()), '| 20 min', int((l20 & dentro).sum()))
if REG['estados']:
    uf = np.array([''] * len(A), object)
    for e in C['estados']:
        m = np.zeros(len(A), bool)
        for r in e['aneis']: m |= MP(np.array(r)).contains_points(pts)
        uf[m] = e['nome']
    for n in sorted(set(uf[dentro & last]) - {''}, key=lambda n: -(last & (uf == n)).sum()):
        print(f'  {n}: {(last & (uf == n)).sum()} (20 min {(l20 & (uf == n)).sum()})')
s = last & dentro
lat0, lat1, lon0, lon1 = REG['glm']
H, xe, ye = np.histogram2d(O[s], A[s], bins=[np.arange(np.floor(lon0), lon1, 0.5), np.arange(np.floor(lat0), lat1, 0.5)])
pl = [p for p in sab.load_places() if p[3] == REG['pais']]
res = {'fim_utc': T[-1], 'hora': int(s.sum()), 'ultimos_20': int((l20 & dentro).sum()), 'nucleos': []}
for k in np.argsort(-H.ravel())[:16]:
    if H.ravel()[k] == 0: break
    i, j = np.unravel_index(k, H.shape); lo, la = xe[i] + .25, ye[j] + .25
    near = sorted(pl, key=lambda p: (p[0] - la) ** 2 + (p[1] - lo) ** 2)[:3]
    m20 = int((l20 & dentro & (np.abs(O - lo) < .25) & (np.abs(A - la) < .25)).sum())
    res['nucleos'].append([int(H[i, j]), m20, la, lo, [(p[2], p[4], p[5]) for p in near]])
    print(int(H[i, j]), '(20 min', m20, ')', la, lo, [(p[2], p[4], p[5]) for p in near])
(OUT / 'resumo.json').write_text(json.dumps(res, ensure_ascii=False))
