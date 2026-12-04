"""Raios a menos de 30 km de cada cidade, em blocos de 10 minutos (mais antigo -> mais novo). Uso: perto.py cid.json, com {"Cidade": [lat, lon], ...}.
A série serve para as barras do radar_scene."""
import json, math, sys
from datetime import datetime, timedelta
import numpy as np
from cfg import OUT
rows = json.loads((OUT / 'glm-agora.json').read_text())
T = np.array([r[0] for r in rows]); A = np.array([r[1] for r in rows]); O = np.array([r[2] for r in rows])
end = datetime.strptime(T[-1], '%Y-%m-%dT%H:%M')
b = [(end - timedelta(minutes=10 * k)).strftime('%Y-%m-%dT%H:%M') for k in range(9, -1, -1)]
for n, (la, lo) in json.loads((OUT / sys.argv[1]).read_text()).items():
    d = np.hypot((A - la) * 111, (O - lo) * 111 * math.cos(math.radians(la)))
    m = d < 30
    print(f'{n:18s} 30km/h={int((m & (T > b[3])).sum()):5d}', [int((m & (T > b[k]) & (T <= b[k + 1])).sum()) for k in range(9)], f'mais perto {d.min():.0f} km')
