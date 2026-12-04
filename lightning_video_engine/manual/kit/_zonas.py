"""Partes comuns de risco.py e gfs.py: máscara do país na grade e as zonas de risco moderado/alto com as cidades perto."""
import json
import numpy as np
from matplotlib.path import Path as MP
from scipy.ndimage import label as cc
from cfg import ROOT, REG
from lightning_video_engine.app import south_america_bulletin as sab


def mascara(gx, gy, raio=0.0):
    m = np.zeros(gx.size, bool)
    for c in json.loads((ROOT / 'templates/america-do-sul/contornos.json').read_text())['paises']:
        if c['nome'] == REG['contorno']:
            for r in c['aneis']: m |= MP(np.array(r)).contains_points(np.column_stack([gx.ravel(), gy.ravel()]), radius=raio)
    return m.reshape(gx.shape)


def zonas(lvl, rain, prob, gx, gy, extra=None):
    pl = [p for p in sab.load_places() if p[3] == REG['pais'] and p[5] >= REG['min_pop']]
    Lb, n = cc(lvl >= 2); out = []
    for k in range(1, n + 1):
        m = Lb == k; hi = m & (lvl == 3); w = hi if hi.any() else m
        j = np.argmax(np.where(w, rain, -1)); a, b = float(gy.ravel()[j]), float(gx.ravel()[j])
        near = sorted(pl, key=lambda q: (q[0] - a) ** 2 + (q[1] - b) ** 2)[:4]
        z = dict(n=int(m.sum()), alto=int(hi.sum()), pico=(a, b), chuva_max=round(float(rain[m].max()), 1), prob_max=round(float(np.nanmax(prob[m])), 2),
                 perto=[(q[2], q[4], round(111 * float(np.hypot(q[0] - a, q[1] - b)))) for q in near])
        if extra: z.update(extra(m, j))
        out.append(z)
    out.sort(key=lambda z: (-z['alto'], -z['n']))
    return out
