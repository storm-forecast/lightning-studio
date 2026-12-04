"""Raios GLM (GOES-19) do bucket público do Google: lista os arquivos de cada hora e lê os flashes de boa qualidade dentro de uma caixa."""
import io
import json
from concurrent.futures import ThreadPoolExecutor
from datetime import datetime, timedelta
from urllib.parse import quote
from urllib.request import urlopen

import numpy as np

BUCKET = 'gcp-public-data-goes-19'


def names(hour):
    prefix = f'GLM-L2-LCFA/{hour:%Y/%j/%H}/'
    url = f"https://storage.googleapis.com/storage/v1/b/{BUCKET}/o?prefix={quote(prefix, safe='')}&fields=items(name)&maxResults=1000"
    with urlopen(url, timeout=30) as r:
        return [i['name'] for i in json.load(r).get('items', [])]


def start_of(name):
    return datetime.strptime(name.split('_s')[1][:11], '%Y%j%H%M')


def read(name, box, tries=4):
    """Flashes de um arquivo como linhas ('AAAA-MM-DDTHH:MM' UTC, lat, lon), só os de qualidade 0 dentro de box=(lat0, lat1, lon0, lon1)."""
    import h5py
    for k in range(tries):
        try:
            with urlopen(f'https://storage.googleapis.com/{BUCKET}/{quote(name)}', timeout=60) as r:
                raw = r.read()
            break
        except Exception:
            if k == tries - 1:
                return []
    with h5py.File(io.BytesIO(raw), 'r') as f:
        def val(key):
            v = f[key]; d = v[:].astype(float); s = v.attrs.get('scale_factor'); o = v.attrs.get('add_offset')
            if s is not None: d = d * float(np.ravel(s)[0])
            if o is not None: d = d + float(np.ravel(o)[0])
            return d
        lat, lon, q = val('flash_lat'), val('flash_lon'), f['flash_quality_flag'][:]
        t = val('flash_time_offset_of_first_event')
        u = f['flash_time_offset_of_first_event'].attrs['units']; u = u.decode() if isinstance(u, bytes) else u
    base = datetime.strptime(u.split('since ')[1][:19], '%Y-%m-%d %H:%M:%S')
    lat0, lat1, lon0, lon1 = box
    m = (q == 0) & (lat > lat0) & (lat < lat1) & (lon > lon0) & (lon < lon1)
    return [((base + timedelta(seconds=float(s))).strftime('%Y-%m-%dT%H:%M'), round(float(a), 3), round(float(o), 3)) for s, a, o in zip(t[m], lat[m], lon[m])]


def fetch(start, end, box, workers=16):
    """Todos os flashes entre start e end (UTC, sem fuso), ordenados pelo minuto."""
    hours, h = [], start.replace(minute=0, second=0, microsecond=0)
    while h <= end:
        hours.append(h); h += timedelta(hours=1)
    with ThreadPoolExecutor(8) as pool:
        ns = [n for part in pool.map(names, hours) for n in part]
    ns = [n for n in ns if start <= start_of(n) <= end]
    rows = []
    with ThreadPoolExecutor(workers) as pool:
        for part in pool.map(lambda n: read(n, box), ns):
            rows += part
    rows.sort()
    return ns, rows
