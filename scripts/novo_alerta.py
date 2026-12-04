"""Cria a pasta de um alerta feito à mão em output/<nome>/ com os scripts do kit (lightning_video_engine/manual/kit), o mapa de fundo e o alerta.json.
Uso: python scripts/novo_alerta.py alerta-brasil-20261205-1400 --regiao br [--so youtube|instagram] [--inscritos 430]
Depois siga lightning_video_engine/manual/COMO_USAR.md."""
import argparse
import json
import shutil
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))
from lightning_video_engine.manual.regioes import REGIOES  # noqa: E402

KIT = ROOT / 'lightning_video_engine/manual/kit'
MAPAS = ROOT / 'templates/manual'


def criar(nome, regiao, plataformas=('youtube', 'instagram'), inscritos=None, base=ROOT / 'output'):
    if regiao not in REGIOES:
        raise SystemExit(f'região desconhecida: {regiao} (use {", ".join(REGIOES)})')
    pasta = base / nome
    if pasta.exists():
        raise SystemExit(f'{pasta} já existe: escolha outro nome')
    pasta.mkdir(parents=True)
    for f in sorted(KIT.glob('*.py')):
        shutil.copy2(f, pasta / f.name)
    shutil.copy2(MAPAS / REGIOES[regiao]['mapa'], pasta / 'mapa.jpg')
    cfg = {'nome': nome, 'regiao': regiao, 'plataformas': list(plataformas), 'radares': {}}
    if inscritos:
        cfg['inscritos'] = inscritos
    (pasta / 'alerta.json').write_text(json.dumps(cfg, ensure_ascii=False, indent=2) + '\n')
    return pasta


if __name__ == '__main__':
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument('nome'); ap.add_argument('--regiao', default='br', choices=sorted(REGIOES))
    ap.add_argument('--so', choices=['youtube', 'instagram'], help='publicar só nesta plataforma')
    ap.add_argument('--inscritos', type=int, help='inscritos no YouTube para a barra do fim')
    a = ap.parse_args()
    p = criar(a.nome, a.regiao, [a.so] if a.so else ['youtube', 'instagram'], a.inscritos)
    print('pasta criada:', p)
    print('próximo passo: cd', p, '&& ../../.local/venv/bin/python agora.py')
