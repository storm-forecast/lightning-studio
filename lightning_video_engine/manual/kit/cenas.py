"""Cenas do alerta (720x1280, 12,5 fps). A biblioteca de cima não muda; edite só as cenas de exemplo no fim e a lista SCENES (uma por trecho do roteiro).
Rode com o Python do anaconda: `cenas.py amostra` gera amostra-<i>.png para conferir; `cenas.py` (ou `cenas.py 0 2`) renderiza cena-<i>.mp4.
Os dados são opcionais: nuvens.npz (satélite), glm-agora.json (raios), radar-<nome>.npz (radar), risco.npz (previsão), dia.npz (previu × aconteceu)."""
import json
import math
import shutil
import subprocess
import sys
from datetime import datetime as _dt, timedelta as _td
from multiprocessing import Pool

import matplotlib
matplotlib.use('Agg')
import matplotlib.pyplot as plt
import numpy as np
from matplotlib.patches import Circle, FancyArrowPatch, FancyBboxPatch, Polygon, Rectangle
from PIL import Image
from scipy.ndimage import gaussian_filter, zoom as _zoom

from cfg import OUT, ROOT, CFG, REG, TX

TEMPLATES = ROOT / 'templates'
FPS = 12.5
W, H = 720, 1280
BG, TEXT, MUTED = '#0b1622', '#f4f6f8', '#9fb0c0'
ORANGE, RED, BLUE, CYAN, YEL, PINK, GREEN = '#FFB238', '#e9484a', '#3b8bff', '#7fd8ff', '#ffe14d', '#ff3fd8', '#4cc38a'
PURPLE, DARKORANGE = '#7a4bd1', '#e08a00'
plt.rcParams['font.family'] = 'DejaVu Sans'
UTC = _td(hours=REG['utc'])
HORA = REG['cidade_hora']
REGIAO = CFG.get('titulo_regiao', REG['nome']).upper()
SUBS, GOAL = CFG.get('inscritos', 422), 1000


def ease(x):
    x = min(max(x, 0), 1)
    return x * x * (3 - 2 * x)


def pop(x):
    """0 -> 1 com um pequeno exagero, para o que entra na tela."""
    x = min(max(x, 0), 1)
    return 1 + 2.2 * (x - 1) ** 3 + 1.2 * (x - 1) ** 2 if x < 1 else 1


def _interp_frames(stack, times, now):
    sec = np.array([(t - times[0]).total_seconds() for t in times])
    pos = float(np.interp((now - times[0]).total_seconds(), sec, np.arange(len(times))))
    i = int(pos); p = pos - i; j = min(i + 1, len(times) - 1)
    return stack[i] * (1 - p) + stack[j] * p


# ------------------------------------------------------------ mapa, contornos e raios
BASE = np.asarray(Image.open(OUT / 'mapa.jpg').convert('RGB'), np.float32) / 255 * 0.75
BASE_EXT = tuple(CFG.get('mapa_ext', REG['mapa_ext']))
OUTL = json.loads((TEMPLATES / 'america-do-sul' / 'contornos.json').read_text())
RINGS = [(np.array(r), 0.45) for c in OUTL['estados'] for r in c['aneis']] + [(np.array(r), 0.9) for c in OUTL['paises'] for r in c['aneis']]
HL_RINGS = [np.array(r) for c in OUTL['paises'] if c['nome'] == REG['contorno'] for r in c['aneis']]
MAPA_CENTRO = ((BASE_EXT[2] + BASE_EXT[3]) / 2, (BASE_EXT[0] + BASE_EXT[1]) / 2)
MAPA_SPAN = BASE_EXT[1] - BASE_EXT[0]

if (OUT / 'glm-agora.json').exists():
    _g = json.loads((OUT / 'glm-agora.json').read_text())
else:
    _g = []
GT = np.array([_dt.strptime(r[0], '%Y-%m-%dT%H:%M').timestamp() for r in _g])
GXY = np.array([[r[2], r[1]] for r in _g]).reshape(-1, 2)
GT = GT + np.random.default_rng(7).uniform(0, 60, len(GT))
# fim dos dados (UTC): o último minuto de raios, ou "fim_utc" no alerta.json
END = _dt.fromisoformat(CFG['fim_utc']) if CFG.get('fim_utc') else (_dt.strptime(_g[-1][0], '%Y-%m-%dT%H:%M') + _td(minutes=1) if _g else _dt.utcnow())
RESUMO = json.loads((OUT / 'resumo.json').read_text()) if (OUT / 'resumo.json').exists() else {}

# ------------------------------------------------------------ satélite infravermelho
_ST = [(-38, '#e8eef4'), (-44, '#7d5bb0'), (-52, '#a82c80'), (-62, '#ee5a3a'), (-70, '#fba43c'), (-78, '#fde68a'), (-90, '#ffffff')]
_tc = np.array([s[0] for s in _ST], float)[::-1]
_trgb = np.array([[int(s[1][i:i + 2], 16) / 255 for i in (1, 3, 5)] for s in _ST])[::-1]
_RS = [(-45, '#8fe08f'), (-52, '#2fb52f'), (-58, '#f5e335'), (-64, '#ff9a1f'), (-70, '#e8262b'), (-77, '#c51fc5')]
_rc = np.array([x[0] for x in _RS], float)[::-1]
_rrgb = np.array([[int(x[1][i:i + 2], 16) / 255 for i in (1, 3, 5)] for x in _RS])[::-1]


def ir_rgba(f):
    a = np.clip((8 - f) / 40, 0, 1) ** 0.9 * 0.88
    grey = np.clip(0.55 + (5 - f) / 90, 0.55, 0.95)[..., None] * np.ones(3)
    cold = np.stack([np.interp(np.clip(f, -90, -38), _tc, _trgb[:, c]) for c in range(3)], -1)
    w = np.clip((-36 - f) / 6, 0, 1)[..., None]
    rgb = grey * (1 - w) + cold * w
    return np.concatenate([rgb, np.maximum(a, w[..., 0] * 0.95)[..., None]], -1).astype(np.float32)


def rad_rgba(f):
    """Chuva estimada pelo topo da nuvem, com cores de radar; nuvens rasas ficam cinza-claro e transparentes."""
    f = gaussian_filter(np.nan_to_num(f, nan=20.0), 1.0)
    cloud = np.clip((0 - f) / 40, 0, 1) * 0.30
    w = np.clip((-42 - f) / 6, 0, 1)
    col = np.stack([np.interp(np.clip(f, -77, -45), _rc, _rrgb[:, c]) for c in range(3)], -1)
    rgb = np.ones(f.shape + (3,)) * 0.85 * (1 - w[..., None]) + col * w[..., None]
    return np.concatenate([rgb, np.maximum(cloud, w * 0.88)[..., None]], -1).astype(np.float32)


if (OUT / 'nuvens.npz').exists():
    with np.load(OUT / 'nuvens.npz') as z:
        IRF = z['fields']; IRT = [_dt.strptime(str(s), '%Y-%m-%dT%H:%M') for s in z['times']]; ILON = z['lons']; ILAT = z['lats']
    IR_EXT = (float(ILON[0]), float(ILON[-1]), float(ILAT[-1]), float(ILAT[0]))
    IRGBA = np.array([ir_rgba(f) for f in IRF])
    RGBA_R = np.array([rad_rgba(f) for f in IRF])
else:
    IRF = IRT = IRGBA = RGBA_R = None; IR_EXT = BASE_EXT


def ir_at(now):
    return _interp_frames(IRGBA, IRT, now)


def rad_at(now):
    return _interp_frames(RGBA_R, IRT, now)


def nuvem_min(lat0, lat1, lon0, lon1):
    """Temperatura mais fria do topo das nuvens (°C) numa caixa, no último quadro: o número do temp_box."""
    f = IRF[-1]; m = (ILAT[:, None] >= lat0) & (ILAT[:, None] <= lat1) & (ILON[None] >= lon0) & (ILON[None] <= lon1)
    return float(np.nanmin(np.where(m, f, np.nan)))


# ------------------------------------------------------------ radar real (RainViewer): RADARS['nome'] = load_radar('nome', lat0, lat1, lon0, lon1)
_COL = {0: ('#6fd6ff', 0.30), 1: ('#2f7bff', 0.55), 2: ('#ffe14d', 0.82), 3: ('#ff6a1a', 0.9), 4: (PINK, 0.97)}
LUT = np.zeros((256, 4), np.float32)
for k, (c, a_) in _COL.items():
    LUT[k] = [int(c[i:i + 2], 16) / 255 for i in (1, 3, 5)] + [a_]


def load_radar(name, lat0, lat1, lon0, lon1):
    with np.load(OUT / f'radar-{name}.npz') as z:
        cl = z['classes']; rt = [_dt.strptime(str(x), '%Y-%m-%dT%H:%M') for x in z['times']]; X0, Y0, X1, Y1, NN = z['box']
    lats = np.linspace(lat1, lat0, 800); s_ = np.sin(np.radians(lats))
    rows = np.clip(((0.5 - np.log((1 + s_) / (1 - s_)) / (4 * math.pi)) * NN - Y0).astype(int), 0, cl.shape[1] - 1)
    rg = LUT[cl[:, rows, :].astype(np.uint8)]
    A_ = rg[..., 3:4]
    pre = gaussian_filter(rg[..., :3] * A_, (0, 1.2, 1.2, 0)); A_ = gaussian_filter(A_, (0, 1.2, 1.2, 0))
    rg = np.concatenate([pre / np.maximum(A_, 1e-4), A_], -1).astype(np.float32)
    return rg, rt, (lon0, lon1, lat0, lat1)


RADARS = {}
for _nome, _caixa in CFG.get('radares', {}).items():  # no alerta.json: "radares": {"nome": [lat0, lat1, lon0, lon1]}
    if (OUT / f'radar-{_nome}.npz').exists():
        RADARS[_nome] = load_radar(_nome, *_caixa)


def realradar_at(now, name):
    rg, rt, ext = RADARS[name]
    return _interp_frames(rg, rt, now), ext


# ------------------------------------------------------------ previsão (risco.npz do risco.py ou do gfs.py)
_RCOL = np.array([[1, 0.9, 0.08], [1, 0.6, 0.12], [0.92, 0.12, 0.12]], np.float32)
if (OUT / 'risco.npz').exists():
    with np.load(OUT / 'risco.npz') as _z:
        _LV = _z['lvl'].astype(np.float32); _RLON = _z['lons']; _RLAT = _z['lats']
        MODELO = str(_z['modelo']) if 'modelo' in _z else 'trovox'
    _LVS = gaussian_filter(_zoom(_LV, 3, order=1), 1.6)
    _h = abs(float(_RLON[1] - _RLON[0])) / 2
    RISK_EXT = (float(_RLON[0]) - _h, float(_RLON[-1]) + _h, float(_RLAT[-1]) - _h, float(_RLAT[0]) + _h)
else:
    _LVS = None; MODELO = 'trovox'; RISK_EXT = BASE_EXT
NOTE_F = TX['nota_prev'][MODELO]


def risk_rgba(t):
    v = _LVS
    k = np.clip(np.round(v), 0, 3).astype(int)
    rgb = _RCOL[np.clip(k - 1, 0, 2)]
    a = np.where(v >= 1.5, 0.45 + 0.12 * np.clip(v - 1.5, 0, 1.5), np.clip((v - 0.4) / 0.6, 0, 1) * 0.14)
    a = np.where(k == 3, a + 0.12 * (0.5 + 0.5 * math.sin(t * 5)), a)
    return np.concatenate([rgb, a[..., None]], -1).astype(np.float32)


# ------------------------------------------------------------ peças de tela
def label(ax, x, y, text, color=TEXT, size=13, alpha=1.0, **kw):
    ax.text(x, y, text, color=color, fontsize=size, weight='bold', alpha=alpha, zorder=9,
            bbox=dict(facecolor='#000000', alpha=0.55 * alpha, edgecolor='none', pad=2.5), **kw)


def frame(kicker, title, sub, facts, note, hl=0, t=0.0, kcol=RED):
    """Moldura: marca, etiqueta piscando, título, subtítulo e até 4 fatos na caixa de baixo."""
    fig = plt.figure(figsize=(W / 100, H / 100), dpi=100)
    fig.patch.set_facecolor(BG)
    top = fig.add_axes([0, 0, 1, 1]); top.set_xlim(0, W); top.set_ylim(0, H); top.axis('off')
    top.add_patch(Rectangle((0, H - 6), W, 6, color=RED))
    top.text(24, H - 42, 'TROVOX TEMPO', color=ORANGE, fontsize=15, weight='bold')
    blink = 0.75 + 0.25 * math.sin(t * 7)
    top.add_patch(FancyBboxPatch((24, H - 100), 12.6 * len(kicker) + 30, 34, boxstyle='round,pad=0,rounding_size=6', color=kcol, alpha=blink))
    top.text(36, H - 90, kicker, color='white', fontsize=13, weight='bold')
    a = ease(t / 0.35)
    top.text(24 - 30 * (1 - a), H - 160, title, color=TEXT, fontsize=29 if len(title) <= 30 else 24, weight='bold', alpha=a)
    top.text(24, H - 200, sub, color=MUTED, fontsize=16, alpha=a)
    top.add_patch(FancyBboxPatch((14, 40), W - 28, 300, boxstyle='round,pad=0,rounding_size=14', color='#132233'))
    for k, line in enumerate(facts):
        b = ease((t - 0.3 - 0.35 * k) / 0.3)
        top.text(250 + 40 * (1 - b), 300 - k * 46, line, color=ORANGE if k == hl else TEXT, fontsize=16,
                 weight='bold' if k == hl else 'normal', alpha=b)
    top.text(250, 62, note, color=MUTED, fontsize=10)
    return fig, top


def sim(t, dur, start, k=0.88):
    """Relógio da animação: vai de start até END ao longo da cena."""
    return start + (END - start) * min(1.0, t / (dur * k))


def _window(ax, centre, span, t, dur, zoom, box):
    span = span * (zoom - (zoom - 1) * ease(t / dur))
    bw, bh = box[2] * W, box[3] * H
    lat_span = span * bh / bw * math.cos(math.radians(centre[0]))
    x0, x1 = centre[1] - span / 2, centre[1] + span / 2
    y0, y1 = centre[0] - lat_span / 2, centre[0] + lat_span / 2
    ax.imshow(BASE, extent=BASE_EXT, aspect='auto', interpolation='bilinear', zorder=0)
    return x0, x1, y0, y1


def _outlines(ax, x0, x1, y0, y1):
    for r, sh in RINGS:
        if r[:, 0].max() > x0 - 1 and r[:, 0].min() < x1 + 1 and r[:, 1].max() > y0 - 1 and r[:, 1].min() < y1 + 1:
            ax.plot(r[:, 0], r[:, 1], color='white', lw=0.8 if sh < 0.6 else 1.3, alpha=sh, zorder=2)
    for r in HL_RINGS:
        ax.plot(r[:, 0], r[:, 1], color=ORANGE, lw=2.0, alpha=0.85, zorder=3)


def sat_view(fig, now, centre, span, t, dur, box=(0, 0.27, 1, 0.5), trail=480, zoom=1.22, layer='ir', bolts=True, rname=None, rboost=1.0):
    """Mapa com a camada: 'ir' (nuvens), 'radar' (chuva pelo topo das nuvens), 'real' (radar RainViewer rname) ou None; e os raios caindo."""
    ax = fig.add_axes(box); ax.axis('off'); ax.set_facecolor(BG)
    x0, x1, y0, y1 = _window(ax, centre, span, t, dur, zoom, box)
    if layer == 'ir' and IRGBA is not None:
        ax.imshow(ir_at(now), extent=IR_EXT, aspect='auto', interpolation='bilinear', zorder=1)
    elif layer == 'radar' and RGBA_R is not None:
        ax.imshow(rad_at(now), extent=IR_EXT, aspect='auto', interpolation='bilinear', zorder=1)
    elif layer == 'real':
        if IRGBA is not None:
            ax.imshow(ir_at(now) * np.array([1, 1, 1, 0.35], np.float32), extent=IR_EXT, aspect='auto', interpolation='bilinear', zorder=1)
        rg, ext = realradar_at(now, rname)
        if rboost != 1.0:
            rg = rg.copy(); rg[..., 3] = np.clip(rg[..., 3] * rboost, 0, 1)
        ax.imshow(rg, extent=ext, aspect='auto', interpolation='bilinear', zorder=1.2)
    _outlines(ax, x0, x1, y0, y1)
    ts = now.timestamp()
    sel = (GT <= ts) & (GT > ts - trail) & (GXY[:, 0] > x0) & (GXY[:, 0] < x1) & (GXY[:, 1] > y0) & (GXY[:, 1] < y1)
    if bolts and sel.any():
        age = (ts - GT[sel]) / trail
        base = 8 if span > 8 else 16 if span > 3 else 26
        ax.scatter(GXY[sel, 0], GXY[sel, 1], s=base * (1.1 - age), color='white', alpha=np.clip(0.95 - age, 0.15, 0.9), edgecolors='none', zorder=4)
        new = age < 0.07
        if new.any():
            p = GXY[sel][new]
            ax.scatter(p[:, 0], p[:, 1], s=base * 22, color=YEL, alpha=0.18, edgecolors='none', zorder=5)
            ax.scatter(p[:, 0], p[:, 1], s=base * 6, color='#fff7c2', alpha=0.85, edgecolors='none', zorder=5, marker='*')
    ax.set_xlim(x0, x1); ax.set_ylim(y0, y1)
    return ax


def risk_view(fig, centre, span, t, dur, reveal=1.0, zoom=1.12, box=(0, 0.27, 1, 0.5), titulo=None):
    """Mapa da previsão (risco.npz): amarelo baixo, laranja moderado, vermelho alto (pulsando)."""
    ax = fig.add_axes(box); ax.axis('off'); ax.set_facecolor(BG)
    x0, x1, y0, y1 = _window(ax, centre, span, t, dur, zoom, box)
    rg = risk_rgba(t); rg[..., 3] *= reveal
    ax.imshow(rg, extent=RISK_EXT, aspect='auto', interpolation='bilinear', zorder=1)
    _outlines(ax, x0, x1, y0, y1)
    ax.set_xlim(x0, x1); ax.set_ylim(y0, y1)
    label(ax, 0.03, 0.96, titulo or CFG.get('titulo_previsao', TX['prev_titulo']), 'white', 12, transform=ax.transAxes, va='top')
    _legend(fig, TX['leg_risco'], ('#ffe615', '#ff9a1f', '#eb1e1e'), (0, 1), box, 0.56)
    return ax


def hit_view(fig, centre, span, t, dur, box=(0, 0.27, 1, 0.5), titulo=None):
    """Previu × aconteceu: a previsão (risco.npz) por baixo e os raios reais do dia.npz caindo por cima."""
    ax = risk_view(fig, centre, span, t, dur, zoom=1.0, box=box, titulo=titulo)
    d = np.load(OUT / 'dia.npz')
    n = int(len(d['lat']) * ease(t / (dur * 0.8)))
    ax.scatter(d['lon'][:n], d['lat'][:n], s=3, color='white', alpha=0.55, edgecolors='none', zorder=4)
    return ax


def _legend(fig, names, cols, dark, box, width):
    lg = fig.add_axes([0.03, box[1] + 0.012, width, 0.028]); lg.axis('off'); lg.set_xlim(0, len(names)); lg.set_ylim(0, 1)
    for k, (n, c) in enumerate(zip(names, cols)):
        lg.add_patch(Rectangle((k, 0), 0.97, 1, color=c))
        lg.text(k + 0.485, 0.45, n, ha='center', va='center', fontsize=9, weight='bold', color='#0b1622' if k in dark else 'white')


def legend(fig, box=(0, 0.27, 1, 0.5)):
    _legend(fig, TX['leg_nuvens'], ('#cfd8e0', '#7d5bb0', '#c0306a', '#ee5a3a', '#fde68a'), (0, 4), box, 0.62)


def legend_rad(fig, box=(0, 0.27, 1, 0.5)):
    _legend(fig, TX['leg_chuva'], ('#8fe08f', '#2fb52f', '#f5e335', '#ff9a1f', '#e8262b'), (0, 2, 3), box, 0.70)


def legend_real(fig, box=(0, 0.27, 1, 0.5)):
    _legend(fig, TX['leg_radar'], [c for c, _ in _COL.values()], (0, 2), box, 0.60)


def stamp(ax, now, txt=None):
    label(ax, 0.03, 0.96, f"{txt or TX['sat']} · {now + UTC:%Hh%M} ({HORA})", 'white', 12, transform=ax.transAxes, va='top')


def pin(ax, n, la, lo, a, txt=None, dx=0.15, dy=0.15, ha='left', col=RED, ring=False, t=0.0, size=12):
    if a <= 0:
        return
    s = pop(a)
    if ring:
        for k in range(2):
            ph = ((t * 0.9 + k * 0.5) % 1.0)
            ax.scatter([lo], [la], s=200 + 2600 * ph, facecolors='none', edgecolors=col, linewidths=2.4, alpha=(1 - ph) * a, zorder=6)
    ax.plot(lo, la, 'o', color=col, ms=11 * s, mec='white', mew=1.8, alpha=min(a, 1), zorder=7)
    label(ax, lo + dx, la + dy, n if txt is None else f'{n}\n{txt}', 'white', size, min(a, 1), ha=ha)


def pins(ax, t, items, step=0.55, t0=0.6):
    """items: (nome, lat, lon, texto ou None, dx, dy, 'left'/'right', {'ring': True, 'col': RED, 'size': 11})."""
    for k, it in enumerate(items):
        n, la, lo, txt, dx, dy, ha = it[:7]
        opts = it[7] if len(it) > 7 else {}
        pin(ax, n, la, lo, ease((t - t0 - k * step) / 0.35), txt, dx, dy, ha, t=t, **opts)


def arrow(ax, t, t0, p0, p1, col=ORANGE, lw=7):
    """Seta de deslocamento da tempestade, de p0 a p1 = (lat, lon)."""
    g = ease((t - t0) / 1.2)
    if g <= 0:
        return
    x = p0[1] + (p1[1] - p0[1]) * g; y = p0[0] + (p1[0] - p0[0]) * g
    ax.add_patch(FancyArrowPatch((p0[1], p0[0]), (x, y), arrowstyle='-|>', mutation_scale=38, lw=lw, color=col, alpha=0.75 + 0.25 * math.sin(t * 6), zorder=8))


def overlay(fig):
    ov = fig.add_axes([0, 0, 1, 1]); ov.set_xlim(0, W); ov.set_ylim(0, H); ov.axis('off'); ov.patch.set_alpha(0)
    return ov


def level(ov, t, txt=None, col='#e9484a'):
    """Selo piscando no canto de cima."""
    txt = txt or TX['alerta'].format(regiao=REGIAO)
    blink = 0.8 + 0.2 * math.sin(t * 8)
    fs = 16 if len(txt) <= 24 else 13
    bw = max(266, len(txt) * fs * 0.86 + 40)
    ov.add_patch(FancyBboxPatch((W - 24 - bw, H - 104), bw, 40, boxstyle='round,pad=0,rounding_size=8', color=col, alpha=blink, zorder=12))
    ov.text(W - 24 - bw / 2, H - 84, txt, color='white', fontsize=fs, weight='bold', ha='center', va='center', zorder=13)


def badge(ov, text, y, col, t, t0=0.0, size=24, sub=None):
    a = ease((t - t0) / 0.3); s = pop((t - t0) / 0.35) if t > t0 else 0
    if a <= 0:
        return
    pulse = 1 + 0.03 * math.sin(6 * t)
    w = (len(text) * size * 0.86 + 70) * pulse
    ov.add_patch(FancyBboxPatch((W / 2 - w / 2, y - 34), w, 68 if not sub else 92, boxstyle='round,pad=0,rounding_size=14', color=col, alpha=0.94 * a, zorder=10))
    ov.text(W / 2, y + (0 if not sub else 12), text, color='white', fontsize=size * s * pulse, weight='bold', ha='center', va='center', alpha=a, zorder=11)
    if sub:
        ov.text(W / 2, y - 22, sub, color='white', fontsize=14, ha='center', va='center', alpha=a, zorder=11)


def words(ov, t, items, until=3.0):
    """Palavras grandes de abertura: items = [(texto, fundo, cor do texto, início)]; somem em until."""
    for k, (w, bg, fg, t0) in enumerate(items):
        a = ease((t - t0) / 0.25) * (1 if t < until else max(0, 1 - (t - until) / 0.3)); sc = pop((t - t0) / 0.3) if t > t0 else 0
        if a <= 0:
            continue
        y = 860 - k * 96; bw = min(len(w) * 30 + 80, W - 40)
        ov.add_patch(FancyBboxPatch((W / 2 - bw / 2 * sc, y - 40 * sc), bw * sc, 80 * sc, boxstyle='round,pad=0,rounding_size=14', color=bg, alpha=0.95 * a, zorder=10))
        ov.text(W / 2, y, w, color=fg, fontsize=(40 if len(w) < 15 else 31) * sc, weight='bold', ha='center', va='center', alpha=a, zorder=11)


def counter(ov, t, n, t0=3.2, t1=5.3, sub=None):
    """Contador de raios subindo até n."""
    if not t0 < t < t1:
        return
    v = int(n * ease((t - t0) / 1.4)); a = ease((t - t0) / 0.3) * min(1, (t1 - t) / 0.3)
    ov.add_patch(FancyBboxPatch((W / 2 - 250, 820), 500, 92, boxstyle='round,pad=0,rounding_size=16', color=RED, alpha=0.95 * a, zorder=10))
    ov.text(W / 2, 878, f'⚡ {v:,}'.replace(',', '.') + ' ' + TX['raios'], color='white', fontsize=34, weight='bold', ha='center', va='center', alpha=a, zorder=11)
    ov.text(W / 2, 838, sub or TX['ultima_hora'], color='white', fontsize=15, ha='center', va='center', alpha=a, zorder=11)


MAP_Y0, MAP_Y1 = 0.27 * H, 0.77 * H
_rng = np.random.default_rng(3)
HAIL = _rng.uniform(0, 1, (34, 4))
RAIN = _rng.uniform(0, 1, (90, 3))


def hail(ov, t, a):
    if a <= 0:
        return
    for x, y, v, r in HAIL:
        yy = MAP_Y1 - ((y + t * (0.35 + 0.35 * v)) % 1.0) * (MAP_Y1 - MAP_Y0)
        rad = 5 + 8 * r
        ov.add_patch(Circle((40 + x * (W - 80), yy), rad, facecolor='#eef8ff', edgecolor='#9cc9ff', lw=1.6, alpha=0.85 * a, zorder=8))
        ov.add_patch(Circle((40 + x * (W - 80) - rad * 0.3, yy + rad * 0.3), rad * 0.3, color='white', alpha=0.9 * a, zorder=8))


def rain(ov, t, a):
    for x, y, v in RAIN:
        yy = MAP_Y1 - ((y + t * (1.2 + v)) % 1.0) * (MAP_Y1 - MAP_Y0)
        xx = x * W
        ov.plot([xx, xx - 10], [yy, yy - 34], color='#9fd4ff', lw=1.6, alpha=0.55 * a, zorder=8)


def flash(ov, t, moments):
    for m in moments:
        d = t - m
        if 0 <= d < 0.24:
            ov.add_patch(Rectangle((0, 0), W, H, color='white', alpha=0.38 * (1 - d / 0.24), zorder=20))


def bars(ov, t, serie, title, peak_lbl, y0=820):
    """Barras de raios a cada 10 min (a série do perto.py)."""
    b = ease((t - 0.8) / 0.4)
    if b <= 0:
        return
    mx = max(max(serie), 1); n = len(serie); wd = 280 / n
    ov.add_patch(FancyBboxPatch((W - 330, y0), 310, 150, boxstyle='round,pad=0,rounding_size=12', color='#000000', alpha=0.6 * b, zorder=10))
    ov.text(W - 175, y0 + 130, title, color='white', fontsize=11, ha='center', alpha=b, zorder=11)
    grow = ease((t - 0.8) / 3.0)
    for k, v in enumerate(serie):
        ov.add_patch(Rectangle((W - 315 + k * wd, y0 + 15), wd * 0.72, max(95 * v / mx * grow, 1), color=ORANGE if v == mx else YEL, alpha=b, zorder=11))
    if grow > 0.95:
        k = serie.index(max(serie))
        ov.text(W - 315 + k * wd + wd * 0.36, y0 + 114, peak_lbl, color='white', fontsize=11, weight='bold', ha='center', zorder=12)


def temp_box(ov, t, t0, val):
    a = ease((t - t0) / 0.3)
    if a <= 0:
        return
    tc = val * ease((t - t0) / 1.2)
    ov.add_patch(FancyBboxPatch((30, 840), 250, 100, boxstyle='round,pad=0,rounding_size=14', color='#000000', alpha=0.65 * a, zorder=10))
    ov.text(155, 905, f'{int(tc)} °C'.replace('-', '−'), color=YEL, fontsize=34, weight='bold', ha='center', va='center', alpha=a, zorder=11)
    ov.text(155, 860, TX['topo'], color='white', fontsize=13, ha='center', va='center', alpha=a, zorder=11)


LVL = {'ALTO': RED, 'MODERADO': DARKORANGE, 'BAIXO': GREEN, 'BAJO': GREEN}


def risks(ov, t, t0, cards):
    """Cartões de risco: (nome, nível, cor do título[, cor do nível]). Nomes como ALAGAMENTO/GRANIZO/RAIOS/VENTO ganham "RISCO DE"."""
    for k, card in enumerate(cards):
        nome, lv, ic = card[:3]; vc = card[3] if len(card) > 3 else LVL.get(lv, GREEN)
        a = ease((t - t0 - k * 0.5) / 0.35); s_ = pop((t - t0 - k * 0.5) / 0.4)
        if a <= 0:
            continue
        x = 30 + k * 335; y = 400
        ov.add_patch(FancyBboxPatch((x, y), 325 * s_, 96, boxstyle='round,pad=0,rounding_size=14', color='#0b1622', alpha=0.88 * a, zorder=10))
        ov.add_patch(FancyBboxPatch((x, y + 58), 325 * s_, 38, boxstyle='round,pad=0,rounding_size=12', color=ic, alpha=0.95 * a, zorder=11))
        ov.text(x + 162, y + 77, f"{TX['risco_de']} {nome}" if nome in TX['riscos'] else nome, color='white', fontsize=14, weight='bold', ha='center', va='center', alpha=a, zorder=12)
        pulse = 1 + (0.06 * math.sin(7 * t) if lv == 'ALTO' else 0)
        ov.text(x + 162, y + 28, lv, color=vc, fontsize=(27 if len(lv) <= 9 else 23) * pulse * s_, weight='bold', ha='center', va='center', alpha=a, zorder=12)


def radar_scene(t, dur, kicker, title, sub, facts, kcol, centre, span, items, cards=(), layer='radar', rname=None, serie=None, peak=None, btitle=None,
                temp=None, hail_on=False, arr=None, lvl=None, lcol='#e9484a', note=None):
    """Cena de tempestade agora: layer 'real' (radar RainViewer rname), 'radar' (chuva pelo satélite) ou 'ir' (nuvens)."""
    fig, top = frame(kicker, title, sub, facts, note or {'real': TX['nota_radar'], 'radar': TX['nota_chuva'], 'ir': TX['nota_ir']}[layer],
                     hl=min(3, int(t / (dur * 0.25))), t=t, kcol=kcol)
    now = sim(t, dur, END - _td(minutes=60))
    ax = sat_view(fig, now, centre, span, t, dur, trail=420, layer=layer, rname=rname)
    pins(ax, t, items, step=dur * 0.14, t0=0.4)
    if arr:
        arrow(ax, t, dur * 0.35, *arr)
    if layer == 'real':
        stamp(ax, now, TX['radar']); legend_real(fig)
    elif layer == 'ir':
        stamp(ax, now); legend(fig)
    else:
        stamp(ax, now, TX['chuva_sat']); legend_rad(fig)
    ov = overlay(fig); level(ov, t, lvl, lcol)
    if serie and t > dur * 0.3:
        bars(ov, t - dur * 0.3, serie, btitle, peak, y0=820)
    if temp is not None:
        temp_box(ov, t, dur * 0.2, temp)
    if cards:
        risks(ov, t, dur * 0.5, cards)
    if hail_on and t > dur * 0.6:
        hail(ov, t, ease((t - dur * 0.6) / 0.4) * 0.45)
    rain(ov, t, 0.5)
    flash(ov, t, (0.5, 2.8, 5.2, 7.6))
    return fig


def f_scene(t, dur, kicker, title, sub, facts, kcol, centre, span, items, cards=()):
    """Cena de previsão sobre o risco.npz."""
    fig, top = frame(kicker, title, sub, facts, NOTE_F, hl=min(3, int(t / (dur * 0.25))), t=t, kcol=kcol)
    ax = risk_view(fig, centre, span, t, dur)
    pins(ax, t, items, step=dur * 0.12, t0=0.4)
    ov = overlay(fig); level(ov, t, TX['prev_nivel'], DARKORANGE)
    if cards:
        risks(ov, t, dur * 0.5, cards)
    rain(ov, t, 0.35)
    return fig


def h_scene(t, dur, kicker, title, sub, facts, centre, span, items, cards=()):
    """Previu × aconteceu (precisa de risco.npz e dia.npz). Só diga "previu" se os raios caíram mesmo na área prevista."""
    fig, top = frame(kicker, title, sub, facts, NOTE_F + ' · raios GLM', hl=min(3, int(t / (dur * 0.25))), t=t, kcol=GREEN)
    ax = hit_view(fig, centre, span, t, dur)
    pins(ax, t, items, step=dur * 0.12, t0=0.4)
    ov = overlay(fig); level(ov, t)
    if cards:
        risks(ov, t, dur * 0.5, cards)
    return fig


def _bell(top, x, y, s, a, swing):
    ang = math.radians(18 * math.sin(swing))
    pts = [(-0.55, -0.45), (-0.45, 0.25), (-0.25, 0.55), (0, 0.62), (0.25, 0.55), (0.45, 0.25), (0.55, -0.45), (0.7, -0.6), (-0.7, -0.6)]
    rot = [(x + s * (px * math.cos(ang) - py * math.sin(ang)), y + s * (px * math.sin(ang) + py * math.cos(ang))) for px, py in pts]
    top.add_patch(Polygon(rot, closed=True, color=ORANGE, alpha=a, zorder=12))
    top.add_patch(Circle((x + s * 0.12 * math.sin(ang), y - s * 0.78), s * 0.16, color=ORANGE, alpha=a, zorder=12))


def _gift(ov, x, y, s, a):
    ov.add_patch(Rectangle((x - s, y - s), 2 * s, 1.6 * s, color='#ff4f8b', alpha=a, zorder=12))
    ov.add_patch(Rectangle((x - 1.15 * s, y + 0.6 * s), 2.3 * s, 0.5 * s, color='#ff7aa8', alpha=a, zorder=12))
    ov.add_patch(Rectangle((x - 0.18 * s, y - s), 0.36 * s, 2.1 * s, color='#ffe14d', alpha=a, zorder=13))
    ov.add_patch(Circle((x - 0.35 * s, y + 1.3 * s), 0.32 * s, color='#ffe14d', alpha=a, zorder=13))
    ov.add_patch(Circle((x + 0.35 * s, y + 1.3 * s), 0.32 * s, color='#ffe14d', alpha=a, zorder=13))


def cta_scene(t, dur, fundo='risco'):
    """Fim padrão: barra de inscritos, INSCREVA-SE, sininho e MANDE UM PRESENTE. fundo: 'risco' (previsão) ou 'sat' (satélite)."""
    k, title, sub = TX['cta_titulo']
    fig, top = frame(k, title, sub, TX['cta_itens'], f"{TX['ia']} · {NOTE_F.split(': ', 1)[-1]}", hl=min(3, int(t / (dur * 0.25))), t=t, kcol='#25a244')
    if fundo == 'risco' and _LVS is not None:
        risk_view(fig, MAPA_CENTRO, MAPA_SPAN, dur, dur, zoom=1.0)
    else:
        sat_view(fig, END, MAPA_CENTRO, MAPA_SPAN, dur, dur, zoom=1.0)
    ov = overlay(fig)
    ov.add_patch(Rectangle((0, 0.27 * H), W, 0.5 * H, color=BG, alpha=0.55, zorder=7))
    g = ease((t - 0.2) / 0.4)
    if g > 0:
        fill = ease((t - 0.4) / 2.0) * SUBS / GOAL
        ov.add_patch(FancyBboxPatch((90, 920), W - 180, 34, boxstyle='round,pad=0,rounding_size=17', color='#22364a', alpha=g, zorder=10))
        ov.add_patch(FancyBboxPatch((90, 920), max(34, (W - 180) * fill), 34, boxstyle='round,pad=0,rounding_size=17', color=ORANGE, alpha=g, zorder=11))
        ov.text(W / 2, 937, TX['inscritos'].format(n=int(SUBS * ease((t - 0.4) / 2.0))), color='white', fontsize=15, weight='bold', ha='center', va='center', alpha=g, zorder=12)
    pulse = 1 + 0.05 * math.sin(6 * t); cx = W / 2
    c = ease((t - 0.4) / 0.4)
    if c > 0:
        bw, bh = 500 * pulse * pop((t - 0.4) / 0.4), 105 * pulse
        ov.add_patch(FancyBboxPatch((cx - bw / 2, 820 - bh / 2), bw, bh, boxstyle='round,pad=0,rounding_size=22', color='#cc0000', alpha=c, zorder=10))
        ov.add_patch(Polygon([(cx - 228, 800), (cx - 228, 840), (cx - 194, 820)], closed=True, color='white', alpha=c, zorder=11))
        ov.text(cx + 22, 820, TX['inscreva'], color='white', fontsize=36 * pulse, weight='bold', ha='center', va='center', alpha=c, zorder=11)
    d = ease((t - 1.3) / 0.4)
    _bell(ov, cx - 150, 700, 30, d, t * 5 if t > 1.6 else 0)
    ov.text(cx + 20, 692, TX['sininho'], color=ORANGE, fontsize=19, weight='bold', ha='center', alpha=d, zorder=12)
    e = ease((t - dur * 0.4) / 0.4); s_ = pop((t - dur * 0.4) / 0.4)
    if e > 0:
        bw = (W - 100) * s_
        ov.add_patch(FancyBboxPatch((cx - bw / 2, 520), bw, 130, boxstyle='round,pad=0,rounding_size=24', color='#b0247a', alpha=0.96 * e, zorder=10))
        _gift(ov, 120, 575, 30 * (1 + 0.08 * math.sin(7 * t)), e)
        ov.text(cx + 50, 605, TX['presente'], color='white', fontsize=(28 if len(TX['presente']) <= 18 else 24) * pulse, weight='bold', ha='center', va='center', alpha=e, zorder=11)
        ov.text(cx + 50, 558, TX['presente_sub'], color='#ffd6ea', fontsize=18, weight='bold', ha='center', va='center', alpha=e, zorder=11)
    g2 = ease((t - dur * 0.65) / 0.4)
    if g2 > 0:
        ov.text(cx, 450, TX['gratis'], color=ORANGE, fontsize=22, weight='bold', ha='center', va='center', alpha=g2, zorder=11)
    return fig


# ================================================================ CENAS DESTE ALERTA (edite daqui para baixo)
# Troque os textos, as coordenadas e os números pelos do analise.py / radar.py / perto.py / risco.py.

def s_hook(t, dur):
    total = RESUMO.get('hora', 0)
    fig, top = frame(TX['agora'], TX['hook_titulo'].format(regiao=REG['nome']), f'{END + UTC:%d/%m · %Hh%M}',
                     [TX['hook_fatos'][0].format(n=f'{total:,}'.replace(',', '.'))] + TX['hook_fatos'][1:], TX['nota_chuva'], hl=0, t=t)
    now = sim(t, dur, END - _td(minutes=60))
    ax = sat_view(fig, now, MAPA_CENTRO, MAPA_SPAN * 0.8, t, dur, trail=900, zoom=1.0, layer='radar')
    stamp(ax, now, TX['chuva_sat']); legend_rad(fig)
    ov = overlay(fig); level(ov, t)
    words(ov, t, [(TX['alerta'].format(regiao=REGIAO).lstrip('⚠ '), RED, 'white', 0.1), (TX['agora'], ORANGE, '#0b1622', 0.6)])
    if total:
        counter(ov, t, total)
    flash(ov, t, (0.05, 0.6, 3.2, 7.0))
    return fig


def s_zona(t, dur):
    la, lo = (RESUMO['nucleos'][0][2], RESUMO['nucleos'][0][3]) if RESUMO.get('nucleos') else MAPA_CENTRO
    return radar_scene(t, dur, 'REGIÃO', 'Tempestade forte agora', 'CIDADE e CIDADE',
                       ['+N raios a cada 10 min', 'Nuvens a −70 °C', 'Avança para CIDADE', 'Raios: risco ALTO'], RED,
                       (la, lo), 2.6,
                       [('CIDADE', la, lo, 'tempestade forte', 0.05, 0.05, 'left', {'ring': True, 'col': RED, 'size': 11})],
                       cards=(('RAIOS', 'ALTO', RED), ('CHUVA FORTE', 'MODERADO', BLUE)), layer='radar')


def s_prev(t, dur):
    return f_scene(t, dur, TX['prev_titulo'], 'Fim da tarde', 'REGIÃO',
                   ['CIDADE: risco ALTO', 'Muitos raios', '+25 mm de chuva', 'CIDADE: moderado'], RED,
                   MAPA_CENTRO, MAPA_SPAN * 0.5, [], (('TEMPESTADE', 'ALTO', RED), ('CHUVA FORTE', 'MODERADO', BLUE)))


def s_cta(t, dur):
    return cta_scene(t, dur)


SCENES = [s_hook, s_zona, s_prev, s_cta]


def render(job):
    i, n, dur, path = job
    fig = SCENES[i](n / FPS, dur)
    fig.savefig(path, dpi=100, facecolor=BG)
    plt.close(fig)


if __name__ == '__main__':
    durs = [float(x) for x in (OUT / 'duracoes.txt').read_text().split()]
    assert len(durs) == len(SCENES), f'{len(durs)} trechos no roteiro e {len(SCENES)} cenas'
    if sys.argv[1:2] == ['amostra']:
        for i, d in enumerate(durs):
            render((i, int(d * 0.7 * FPS), d, OUT / f'amostra-{i}.png'))
        print('amostras', [f'amostra-{i}.png' for i in range(len(durs))])
        sys.exit()
    only = [int(x) for x in sys.argv[1:]] or range(len(durs))
    jobs = []
    for i in only:
        folder = OUT / f'quadros-{i}'
        shutil.rmtree(folder, ignore_errors=True); folder.mkdir()
        jobs += [(i, n, durs[i], folder / f'{n:04d}.png') for n in range(int(math.ceil(durs[i] * FPS)) + 1)]
    with Pool(4) as pool:
        pool.map(render, jobs, chunksize=8)
    for i in only:
        subprocess.run(['ffmpeg', '-nostdin', '-y', '-v', 'error', '-framerate', str(FPS), '-i', str(OUT / f'quadros-{i}' / '%04d.png'),
                        '-vf', 'fps=25,format=yuv420p', '-c:v', 'libx264', '-preset', 'veryfast', '-crf', '20',
                        str(OUT / f'cena-{i}.mp4')], check=True)
    print('cenas prontas', list(only))
