# Kit de alerta manual

Um alerta feito à mão é uma pasta em `output/<nome>/`. A pasta `output/` não vai para o Git; os modelos dos scripts ficam aqui, em `kit/`.

```bash
python scripts/novo_alerta.py alerta-brasil-20261205-1400 --regiao br   # ou --regiao ve (espanhol, hora de Caracas)
cd output/alerta-brasil-20261205-1400
```

`VENV=../../.local/venv/bin/python` e `CONDA=~/anaconda3/bin/python`.

| Passo | Comando | Saída |
|---|---|---|
| Raios agora (90 min) | `$VENV agora.py` | glm-agora.json |
| Onde estão | `$CONDA analise.py` | resumo.json (total, estados, núcleos com cidades) |
| Nuvens GOES | `$VENV nuvens.py` | nuvens.npz |
| Radar (onde houver) | `$CONDA radar.py nome 6 lat0 lat1 lon0 lon1` | radar-nome.npz; ponha a caixa em `"radares"` no alerta.json |
| Raios perto de cidades | `$CONDA perto.py cid.json` | série a cada 10 min para as barras |
| Previsão Trovox | `$CONDA risco.py 2026-12-05` | risco.npz/json (baixa a release se faltar) |
| Previsão GFS (plano B) | `$CONDA gfs.py 2026-12-05` | o mesmo risco.npz; dizer "modelo GFS (NOAA)" |
| Previu × aconteceu | `$VENV dia.py 2026-12-05T12:00` | dia.npz, para `h_scene` |
| Roteiro | editar `roteiro.py` | um trecho por cena |
| Voz | `$VENV voz.py` | voz.mp3, duracoes.txt |
| Cenas | editar o fim do `cenas.py`, depois `$CONDA cenas.py amostra` e `$CONDA cenas.py` | amostra-i.png, cena-i.mp4 |
| Montagem | `$VENV monta.py` | `<nome>.mp4` e `<nome>-instagram.mp4` |
| Publicar | editar TITULO/CORPO no `publica.py`, depois `$VENV publica.py` | youtube.json, instagram.json |

Peças prontas no `cenas.py`: `radar_scene` (agora, com radar, chuva pelo satélite ou nuvens), `f_scene` (previsão),
`h_scene` (previu × aconteceu), `cta_scene` (inscrição + presente), e `pins`, `arrow`, `bars`, `temp_box`, `risks`, `words`, `counter`, `hail`.

Regras que o kit já segue ou confere: "avisou", não "previu", sem prova; nada de "estado do RJ"; nomes internos dos modelos fora
("modelo da Trovox"; GFS só como "modelo GFS (NOAA)"); sem alerta vermelho sem radar ou raios; todo vídeo pede inscrição e presente;
Venezuela em espanhol; Reel com áudio estéreo de 44,1 kHz e até 4 tentativas.
