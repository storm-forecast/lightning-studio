"""Configuração da pasta do alerta: lê alerta.json (criado pelo scripts/novo_alerta.py) e a região. Todos os scripts da pasta importam daqui."""
import json, sys
from pathlib import Path
OUT = Path(__file__).resolve().parent
ROOT = OUT.parents[1]
sys.path.insert(0, str(ROOT))
from lightning_video_engine.manual.regioes import REGIOES, TEXTOS, grade_nuvens  # noqa: E402
CFG = json.loads((OUT / 'alerta.json').read_text())
REG = REGIOES[CFG['regiao']]
TX = TEXTOS[REG['idioma']]
NOME = CFG['nome']
