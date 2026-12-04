"""Nuvens GOES-19 (canal 13, infravermelho) dos últimos 75 min na região. Salva nuvens.npz (UTC). Sem radar, a chuva sai daqui (topo das nuvens)."""
from datetime import datetime, timedelta, timezone
import numpy as np
from cfg import OUT, REG, grade_nuvens
from lightning_video_engine.app.alert_clouds import list_scans, scan_start, fetch, read_scan
now = datetime.now(timezone.utc)
keys = [k for k in list_scans(now) if scan_start(k) >= now - timedelta(minutes=75)][-7:]
assert keys, 'sem varreduras do GOES na última hora'
lons, lats = grade_nuvens(REG)
grid = np.meshgrid(lons, lats)
fields = [read_scan(fetch(k, OUT / 'goes-cache'), grid).astype(np.float32) for k in keys]
np.savez_compressed(OUT / 'nuvens.npz', fields=np.array(fields), times=np.array([scan_start(k).strftime('%Y-%m-%dT%H:%M') for k in keys]), lons=lons, lats=lats)
print([scan_start(k).strftime('%H:%M') for k in keys], fields[0].shape, 'mais fria', float(np.nanmin(fields[-1])), '°C')
