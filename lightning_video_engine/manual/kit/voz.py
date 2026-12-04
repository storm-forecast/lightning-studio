"""Narração (edge-tts) de cada trecho do roteiro.py na voz da região. Salva voz-<i>.mp3, voz.mp3 e duracoes.txt (a duração de cada cena)."""
import asyncio, subprocess, sys
import edge_tts
from cfg import OUT, REG
from roteiro import SECTIONS
voz, ritmo = REG['voz']
def probe(p): return float(subprocess.check_output(['ffprobe', '-v', 'error', '-show_entries', 'format=duration', '-of', 'csv=p=0', str(p)]))
L = []
for i, t in enumerate(SECTIONS):
    p = OUT / f'voz-{i}.mp3'
    asyncio.run(edge_tts.Communicate(t, voz, rate=ritmo).save(str(p))); L.append(probe(p))
(OUT / 'voz-lista.txt').write_text(''.join(f"file 'voz-{i}.mp3'\n" for i in range(len(SECTIONS))))
subprocess.run(['ffmpeg', '-nostdin', '-y', '-v', 'error', '-f', 'concat', '-safe', '0', '-i', str(OUT / 'voz-lista.txt'), '-c:a', 'libmp3lame', '-q:a', '2', str(OUT / 'voz.mp3')], check=True)
(OUT / 'duracoes.txt').write_text(' '.join(f'{x:.3f}' for x in L))
total = probe(OUT / 'voz.mp3')
print([round(x, 1) for x in L], 'total', round(total, 1), 's')
if total > 59: print('aviso: mais de 59 s; o Instagram costuma recusar Reels longos')
