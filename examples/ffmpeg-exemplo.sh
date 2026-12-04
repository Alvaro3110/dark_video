#!/usr/bin/env bash
# Plano de montagem ffmpeg — PLANO, não é um vídeo renderizado.
# Execute somente após revisar o storyboard e a narração e após
# aprovar a renderização (V09). Requer os arquivos planejados em out/:
#   cena_XX.png (imagem da cena) e narracao_XX.mp3 (áudio ElevenLabs).
set -euo pipefail
OUT_DIR="out"

# Cena 1: 0s–32s (map)
ffmpeg -y -loop 1 -i "$OUT_DIR/cena_01.png" -i "$OUT_DIR/narracao_01.mp3" -filter_complex "[0:v]scale=1920:1080:force_original_aspect_ratio=decrease,pad=1920:1080:(ow-iw)/2:(oh-ih)/2,zoompan=z='min(zoom+0.0005,1.10)':d=800:s=1920x1080,fade=t=in:st=0:d=0.5,fade=t=out:st=31.5:d=0.5,format=yuv420p,drawtext=fontfile=/usr/share/fonts/truetype/dejavu/DejaVuSans.ttf:text='Um brasileiro contra uma moeda':fontcolor=white:fontsize=48:x=(w-text_w)/2:y=h-120:box=1:boxcolor=black@0.5[v]" -map "[v]" -map 1:a -t 32.0 -c:v libx264 -pix_fmt yuv420p -c:a aac "$OUT_DIR/segmento_01.mp4"

# Cena 2: 32s–72s (timeline)
ffmpeg -y -loop 1 -i "$OUT_DIR/cena_02.png" -i "$OUT_DIR/narracao_02.mp3" -filter_complex "[0:v]scale=1920:1080:force_original_aspect_ratio=decrease,pad=1920:1080:(ow-iw)/2:(oh-ih)/2,zoompan=z='min(zoom+0.0005,1.10)':d=1000:s=1920x1080,fade=t=in:st=0:d=0.5,fade=t=out:st=39.5:d=0.5,format=yuv420p,drawtext=fontfile=/usr/share/fonts/truetype/dejavu/DejaVuSans.ttf:text='Quem é Armínio Fraga':fontcolor=white:fontsize=48:x=(w-text_w)/2:y=h-120:box=1:boxcolor=black@0.5[v]" -map "[v]" -map 1:a -t 40.0 -c:v libx264 -pix_fmt yuv420p -c:a aac "$OUT_DIR/segmento_02.mp4"

# Cena 3: 72s–192s (graph)
ffmpeg -y -loop 1 -i "$OUT_DIR/cena_03.png" -i "$OUT_DIR/narracao_03.mp3" -filter_complex "[0:v]scale=1920:1080:force_original_aspect_ratio=decrease,pad=1920:1080:(ow-iw)/2:(oh-ih)/2,zoompan=z='min(zoom+0.0005,1.10)':d=3000:s=1920x1080,fade=t=in:st=0:d=0.5,fade=t=out:st=119.5:d=0.5,format=yuv420p,drawtext=fontfile=/usr/share/fonts/truetype/dejavu/DejaVuSans.ttf:text='A taxa de câmbio fixa da Tailândia':fontcolor=white:fontsize=48:x=(w-text_w)/2:y=h-120:box=1:boxcolor=black@0.5[v]" -map "[v]" -map 1:a -t 120.0 -c:v libx264 -pix_fmt yuv420p -c:a aac "$OUT_DIR/segmento_03.mp4"

# Cena 4: 192s–309s (illustration)
ffmpeg -y -loop 1 -i "$OUT_DIR/cena_04.png" -i "$OUT_DIR/narracao_04.mp3" -filter_complex "[0:v]scale=1920:1080:force_original_aspect_ratio=decrease,pad=1920:1080:(ow-iw)/2:(oh-ih)/2,zoompan=z='min(zoom+0.0005,1.10)':d=2925:s=1920x1080,fade=t=in:st=0:d=0.5,fade=t=out:st=116.5:d=0.5,format=yuv420p,drawtext=fontfile=/usr/share/fonts/truetype/dejavu/DejaVuSans.ttf:text='A aposta de Fraga':fontcolor=white:fontsize=48:x=(w-text_w)/2:y=h-120:box=1:boxcolor=black@0.5[v]" -map "[v]" -map 1:a -t 117.0 -c:v libx264 -pix_fmt yuv420p -c:a aac "$OUT_DIR/segmento_04.mp4"

# Cena 5: 309s–463s (map)
ffmpeg -y -loop 1 -i "$OUT_DIR/cena_05.png" -i "$OUT_DIR/narracao_05.mp3" -filter_complex "[0:v]scale=1920:1080:force_original_aspect_ratio=decrease,pad=1920:1080:(ow-iw)/2:(oh-ih)/2,zoompan=z='min(zoom+0.0005,1.10)':d=3850:s=1920x1080,fade=t=in:st=0:d=0.5,fade=t=out:st=153.5:d=0.5,format=yuv420p,drawtext=fontfile=/usr/share/fonts/truetype/dejavu/DejaVuSans.ttf:text='A batalha pelo baht':fontcolor=white:fontsize=48:x=(w-text_w)/2:y=h-120:box=1:boxcolor=black@0.5[v]" -map "[v]" -map 1:a -t 154.0 -c:v libx264 -pix_fmt yuv420p -c:a aac "$OUT_DIR/segmento_05.mp4"

# Cena 6: 463s–578s (text-on-screen)
ffmpeg -y -loop 1 -i "$OUT_DIR/cena_06.png" -i "$OUT_DIR/narracao_06.mp3" -filter_complex "[0:v]scale=1920:1080:force_original_aspect_ratio=decrease,pad=1920:1080:(ow-iw)/2:(oh-ih)/2,zoompan=z='min(zoom+0.0005,1.10)':d=2875:s=1920x1080,fade=t=in:st=0:d=0.5,fade=t=out:st=114.5:d=0.5,format=yuv420p,drawtext=fontfile=/usr/share/fonts/truetype/dejavu/DejaVuSans.ttf:text='A acusação contra Soros':fontcolor=white:fontsize=48:x=(w-text_w)/2:y=h-120:box=1:boxcolor=black@0.5[v]" -map "[v]" -map 1:a -t 115.0 -c:v libx264 -pix_fmt yuv420p -c:a aac "$OUT_DIR/segmento_06.mp4"

# Cena 7: 578s–690s (illustration)
ffmpeg -y -loop 1 -i "$OUT_DIR/cena_07.png" -i "$OUT_DIR/narracao_07.mp3" -filter_complex "[0:v]scale=1920:1080:force_original_aspect_ratio=decrease,pad=1920:1080:(ow-iw)/2:(oh-ih)/2,zoompan=z='min(zoom+0.0005,1.10)':d=2800:s=1920x1080,fade=t=in:st=0:d=0.5,fade=t=out:st=111.5:d=0.5,format=yuv420p,drawtext=fontfile=/usr/share/fonts/truetype/dejavu/DejaVuSans.ttf:text='Um final menos glorioso':fontcolor=white:fontsize=48:x=(w-text_w)/2:y=h-120:box=1:boxcolor=black@0.5[v]" -map "[v]" -map 1:a -t 112.0 -c:v libx264 -pix_fmt yuv420p -c:a aac "$OUT_DIR/segmento_07.mp4"

# Lista de concatenação (na ordem das cenas)
: > "$OUT_DIR/segmentos.txt"
echo "file 'segmento_01.mp4'" >> "$OUT_DIR/segmentos.txt"
echo "file 'segmento_02.mp4'" >> "$OUT_DIR/segmentos.txt"
echo "file 'segmento_03.mp4'" >> "$OUT_DIR/segmentos.txt"
echo "file 'segmento_04.mp4'" >> "$OUT_DIR/segmentos.txt"
echo "file 'segmento_05.mp4'" >> "$OUT_DIR/segmentos.txt"
echo "file 'segmento_06.mp4'" >> "$OUT_DIR/segmentos.txt"
echo "file 'segmento_07.mp4'" >> "$OUT_DIR/segmentos.txt"

# Exportação final
ffmpeg -y -f concat -safe 0 -i "$OUT_DIR/segmentos.txt" -c:v libx264 -pix_fmt yuv420p -c:a aac -s 1920x1080 "$OUT_DIR/video_final.mp4"

echo "Montagem concluída: $OUT_DIR/video_final.mp4"
