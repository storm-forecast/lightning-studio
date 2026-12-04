"""Apresentadora (Wav2Lip), montagem final e a cópia do Instagram (áudio estéreo de 44,1 kHz, que evita o ProcessingFailedError).
Rode com o venv do Studio depois de voz.py e cenas.py. Nunca publica."""
import subprocess
from cfg import OUT, ROOT, NOME
from lightning_video_engine.app.shorts_presenter import synchronize
L = [float(x) for x in (OUT / 'duracoes.txt').read_text().split()]
presenter = synchronize(OUT, timeout=1500)
(OUT / 'cenas-lista.txt').write_text(''.join(f"file 'cena-{i}.mp4'\n" for i in range(len(L))))
subprocess.run(['ffmpeg', '-nostdin', '-y', '-v', 'error', '-f', 'concat', '-safe', '0', '-i', str(OUT / 'cenas-lista.txt'), '-c', 'copy', str(OUT / 'cenas.mp4')], check=True)
total = float(subprocess.check_output(['ffprobe', '-v', 'error', '-show_entries', 'format=duration', '-of', 'csv=p=0', str(OUT / 'voz.mp3')]))
video = ("[0:v]fps=25,setpts=PTS-STARTPTS[bg];"
         "[1:v]crop=trunc(iw*0.70/2)*2:trunc(ih*0.62/2)*2:(iw-ow)/2:ih*0.06,scale=190:230:force_original_aspect_ratio=increase,"
         "crop=190:230,setsar=1,pad=198:238:4:4:color=0xFFB238,fps=25,setpts=PTS-STARTPTS[p];[bg][p]overlay=30:996[v]")
audio = '[2:a]volume=1[n];[3:a]volume=0.07[m];[n][m]amix=inputs=2:duration=first:normalize=0,alimiter=limit=0.95[s]'
V = OUT / f'{NOME}.mp4'
subprocess.run(['ffmpeg', '-nostdin', '-y', '-v', 'error', '-i', str(OUT / 'cenas.mp4'), '-i', str(presenter), '-i', str(OUT / 'voz.mp3'),
                '-stream_loop', '-1', '-i', str(ROOT / 'templates/fundo-musical.wav'), '-filter_complex', f'{video};{audio}',
                '-map', '[v]', '-map', '[s]', '-t', f'{total:.3f}', '-c:v', 'libx264', '-preset', 'veryfast', '-crf', '21',
                '-threads', '2', '-pix_fmt', 'yuv420p', '-r', '25', '-c:a', 'aac', '-movflags', '+faststart', str(V)], check=True, timeout=600)
subprocess.run(['ffmpeg', '-nostdin', '-y', '-v', 'error', '-i', str(V), '-c:v', 'copy', '-c:a', 'aac', '-ar', '44100', '-ac', '2', str(OUT / f'{NOME}-instagram.mp4')], check=True)
from roteiro import SECTIONS
(OUT / 'roteiro.txt').write_text('\n\n'.join(SECTIONS))
print(V, round(total, 1), 's  | assista no VLC antes de publicar')
