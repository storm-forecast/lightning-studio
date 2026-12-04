"""Raios GLM dos últimos 90 minutos na região. Salva glm-agora.json (linhas [minuto UTC, lat, lon]). Rode de novo logo antes de gravar."""
from datetime import datetime, timedelta, timezone
import json
from cfg import OUT, REG
from lightning_video_engine.manual import glm
now = datetime.now(timezone.utc).replace(tzinfo=None)
ns, rows = glm.fetch(now - timedelta(minutes=90), now, REG['glm'])
(OUT / 'glm-agora.json').write_text(json.dumps(rows))
print('arquivos', len(ns), 'raios', len(rows), rows[0][0] if rows else '', '->', rows[-1][0] if rows else '', 'UTC')
