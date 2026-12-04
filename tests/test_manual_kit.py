import json
import py_compile
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / 'scripts'))
import novo_alerta  # noqa: E402
from lightning_video_engine.manual.regioes import REGIOES, TEXTOS  # noqa: E402

KIT = ROOT / 'lightning_video_engine/manual/kit'


def test_every_kit_script_compiles():
    for f in KIT.glob('*.py'):
        py_compile.compile(str(f), doraise=True)


def test_every_region_has_its_map_and_texts():
    for reg in REGIOES.values():
        assert (ROOT / 'templates/manual' / reg['mapa']).exists()
        assert set(TEXTOS['pt']) == set(TEXTOS[reg['idioma']])


def test_texts_follow_the_editorial_rules():
    for tx in TEXTOS.values():
        joined = json.dumps(tx, ensure_ascii=False)
        assert 'GFS-IA' not in joined and 'ECENS' not in joined
        assert 'previu' not in joined
        assert '@trovoxtempo' in tx['pedido_yt'] and tx['presente']


def test_new_alert_folder_is_ready_to_run(tmp_path):
    pasta = novo_alerta.criar('alerta-teste', 've', ['instagram'], 430, base=tmp_path)
    cfg = json.loads((pasta / 'alerta.json').read_text())
    assert cfg == {'nome': 'alerta-teste', 'regiao': 've', 'plataformas': ['instagram'], 'radares': {}, 'inscritos': 430}
    assert (pasta / 'mapa.jpg').exists()
    assert {p.name for p in KIT.glob('*.py')} <= {p.name for p in pasta.iterdir()}
