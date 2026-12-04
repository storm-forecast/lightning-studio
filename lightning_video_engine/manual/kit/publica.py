"""Publica no YouTube (TROVOX TEMPO) e/ou no Instagram, conforme "plataformas" no alerta.json. Pula o que já tiver youtube.json/instagram.json.
Uso: publica.py [youtube|instagram]. Preencha TITULO, CORPO, TAGS e HASHTAGS antes. O pedido de inscrição e de presente entra sozinho.
Lembretes: português feito à mão pode ir ao Instagram; Venezuela em espanhol; não escrever "estado do RJ"; no Instagram, o link vai na bio."""
import json, os, sys, time
from dotenv import load_dotenv
from cfg import OUT, ROOT, CFG, REG, TX, NOME
load_dotenv(ROOT / '.env')

TITULO = 'ATENÇÃO: ... #Shorts'
CORPO = ("⚠️ ...\n\n"
         "⚡ AGORA: ...\n\n"
         "🔮 PREVISÃO: ...")
FONTE = 'Raios GLM e nuvens GOES-19 (NOAA); radar RainViewer; previsão: modelo da Trovox.'
TAGS = ['Shorts', 'alerta', 'tempestade', 'raios', 'TROVOX TEMPO']
HASHTAGS = '#tempestade #raios #TrovoxTempo'

assert '...' not in TITULO + CORPO, 'preencha TITULO e CORPO'
assert len(TITULO) <= 100, len(TITULO)
assert 'estado do RJ' not in TITULO + CORPO, 'regra editorial: não escrever "estado do RJ"'
lang = 'pt-BR' if REG['idioma'] == 'pt' else 'es'
so = sys.argv[1:2]
alvos = [p for p in CFG.get('plataformas', ['youtube', 'instagram']) if not so or p in so]

if 'youtube' in alvos:
    f = OUT / 'youtube.json'
    if f.exists(): print('youtube já enviado', f.read_text())
    else:
        from lightning_video_engine.app.youtube import access_token, authorized_channel, upload, LINKS
        env = os.environ
        tok = access_token(env['YOUTUBE_CLIENT_ID'], env['YOUTUBE_CLIENT_SECRET'], env['YOUTUBE_REFRESH_TOKEN'])
        ch, name = authorized_channel(tok); assert ch == env['YOUTUBE_CHANNEL_ID'], 'token de outro canal'
        desc = f"{LINKS}\n\n{CORPO}\n\n{TX['pedido_yt']}\n\n{FONTE} {TX['rodape']}\n#Shorts {HASHTAGS}"
        md = {'snippet': {'title': TITULO, 'description': desc, 'categoryId': '25', 'defaultLanguage': lang, 'defaultAudioLanguage': lang, 'tags': TAGS},
              'status': {'privacyStatus': 'public', 'selfDeclaredMadeForKids': False, 'containsSyntheticMedia': True}}
        try:
            r = upload(OUT / f'{NOME}.mp4', md, tok)
            rec = {'id': r.get('id'), 'url': 'https://www.youtube.com/shorts/' + str(r.get('id')), 'privacy': r.get('status', {}).get('privacyStatus')}
            f.write_text(json.dumps(rec)); print('YT', rec)
        except Exception as e:
            print('YT ERRO', type(e).__name__, str(e)[:400])

if 'instagram' in alvos:
    f = OUT / 'instagram.json'
    if f.exists(): print('instagram já enviado', f.read_text())
    else:
        from lightning_video_engine.app.instagram import publish_reel
        cap = f"{CORPO}\n\n{TX['pedido_ig']}\n\n{FONTE} {TX['rodape']}\n\n{HASHTAGS}"
        for k in range(4):  # o ProcessingFailedError costuma passar ao reenviar o mesmo arquivo
            try:
                r = publish_reel(OUT / f'{NOME}-instagram.mp4', cap); f.write_text(json.dumps(r)); print('IG', r.get('url')); break
            except Exception as e:
                print('IG tentativa', k + 1, type(e).__name__, str(e)[-200:]); time.sleep(20)
