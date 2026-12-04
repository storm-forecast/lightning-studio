"""Raios GLM desde uma hora local até agora, para o "a Trovox avisou?" (previsão × raios reais). Uso: dia.py 2026-12-04T12:00 (hora local da região).
Salva dia.npz (lat, lon, minutos desde o início)."""
import sys
from datetime import datetime, timedelta, timezone
import numpy as np
from cfg import OUT, REG
from lightning_video_engine.manual import glm
t0 = datetime.fromisoformat(sys.argv[1]) - timedelta(hours=REG['utc'])
now = datetime.now(timezone.utc).replace(tzinfo=None)
ns, rows = glm.fetch(t0, now, REG['glm'], workers=24)
mi = [(datetime.strptime(r[0], '%Y-%m-%dT%H:%M') - t0).total_seconds() / 60 for r in rows]
np.savez_compressed(OUT / 'dia.npz', lat=np.array([r[1] for r in rows], np.float32), lon=np.array([r[2] for r in rows], np.float32),
                    mi=np.array(mi, np.float32), t0=str(t0))
print(len(ns), 'arquivos', len(rows), 'raios desde', t0, 'UTC')
