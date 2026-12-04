"""Estágio 6 — montagem/render: plano de montagem ffmpeg.

Produz um script de montagem ffmpeg a partir do storyboard (um segmento
por cena + concatenação + exportação), o arquivo de capítulos
(ffmetadata) e o SRT. O script é um PLANO: em dry-run ele não é
executado e nenhum vídeo é renderizado. ``check_ffmpeg()`` verifica se
o ffmpeg existe (``shutil.which``) e informa a versão.
"""

from __future__ import annotations

import os
import shutil
import subprocess

from dark_video_generator.models import PromptPack, StoryboardScene

NL = chr(10)
DQ = chr(34)
SQ = chr(39)

FONT_CANDIDATES = (
    '/usr/share/fonts/truetype/dejavu/DejaVuSans.ttf',
    '/usr/share/fonts/truetype/dejavu/DejaVuSans-Bold.ttf',
)


def check_ffmpeg() -> tuple[bool, str | None]:
    """Verifica a disponibilidade do ffmpeg e devolve (encontrado, versão)."""
    path = shutil.which('ffmpeg')
    if not path:
        return False, None
    try:
        result = subprocess.run(
            ['ffmpeg', '-version'], capture_output=True, text=True, timeout=10
        )
        first_line = (result.stdout or '').splitlines()[0] if result.stdout else ''
        return True, first_line.strip()
    except (subprocess.SubprocessError, OSError):
        return True, None


def dimensions_for(pack: PromptPack) -> tuple[int, int]:
    """Resolução de exportação: 1920x1080 (long) ou 1080x1920 (Shorts)."""
    if pack.video_type == 'shorts':
        return 1080, 1920
    return 1920, 1080


def _fontfile() -> str | None:
    for candidate in FONT_CANDIDATES:
        if os.path.exists(candidate):
            return candidate
    return None


def build_assembly_script(
    pack: PromptPack,
    storyboard: list[StoryboardScene],
    out_dir: str = 'out',
) -> str:
    """Script bash de montagem ffmpeg, um segmento por cena, em ordem."""
    width, height = dimensions_for(pack)
    font = _fontfile()
    lines = [
        '#!/usr/bin/env bash',
        '# Plano de montagem ffmpeg — PLANO, não é um vídeo renderizado.',
        '# Execute somente após revisar o storyboard e a narração e após',
        '# aprovar a renderização (V09). Requer os arquivos planejados em out/:',
        '#   cena_XX.png (imagem da cena) e narracao_XX.mp3 (áudio ElevenLabs).',
        'set -euo pipefail',
        f'OUT_DIR={DQ}{out_dir}{DQ}',
        '',
    ]
    for item in storyboard:
        idx = item.scene_index + 1
        still = f'$OUT_DIR/cena_{idx:02d}.png'
        audio = f'$OUT_DIR/narracao_{idx:02d}.mp3'
        segment = f'$OUT_DIR/segmento_{idx:02d}.mp4'
        duration = f'{item.duration_sec:.1f}'
        filters = (
            f'scale={width}:{height}:force_original_aspect_ratio=decrease,'
            f'pad={width}:{height}:(ow-iw)/2:(oh-ih)/2,'
            f"zoompan=z='min(zoom+0.0005,1.10)':d={int(item.duration_sec * 25)}:s={width}x{height},"
            f'fade=t=in:st=0:d=0.5,fade=t=out:st={max(item.duration_sec - 0.5, 0):.1f}:d=0.5,format=yuv420p'
        )
        if font:
            chapter = next(
                (c for c in pack.chapters if abs(c.start_sec - item.start_sec) < 1.0),
                None,
            )
            if chapter is not None:
                safe_title = chapter.title.replace("'", '').replace(':', ' -')
                filters += (
                    f",drawtext=fontfile={font}:text='{safe_title}':"
                    'fontcolor=white:fontsize=48:x=(w-text_w)/2:y=h-120:box=1:boxcolor=black@0.5'
                )
        lines.append(f'# Cena {idx}: {item.start_sec:.0f}s–{item.end_sec:.0f}s ({item.visual_type})')
        lines.append(
            f'ffmpeg -y -loop 1 -i {DQ}{still}{DQ} -i {DQ}{audio}{DQ} '
            f'-filter_complex {DQ}[0:v]{filters}[v]{DQ} -map {DQ}[v]{DQ} -map 1:a '
            f'-t {duration} -c:v libx264 -pix_fmt yuv420p -c:a aac {DQ}{segment}{DQ}'
        )
        lines.append('')
    concat_list = '$OUT_DIR/segmentos.txt'
    lines.append('# Lista de concatenação (na ordem das cenas)')
    lines.append(f': > {DQ}{concat_list}{DQ}')
    for item in storyboard:
        idx = item.scene_index + 1
        lines.append(f'echo {DQ}file {SQ}segmento_{idx:02d}.mp4{SQ}{DQ} >> {DQ}{concat_list}{DQ}')
    lines.append('')
    lines.append('# Exportação final')
    lines.append(
        f'ffmpeg -y -f concat -safe 0 -i {DQ}{concat_list}{DQ} '
        f'-c:v libx264 -pix_fmt yuv420p -c:a aac -s {width}x{height} '
        f'{DQ}$OUT_DIR/video_final.mp4{DQ}'
    )
    lines.append('')
    lines.append('# Pré-visualização final (v0.1.2): assistir à abertura e conferir os cortes')
    lines.append('# 1. Assista aos primeiros 30 s e confira se os cortes acompanham a narração.')
    lines.append('# 2. Só então considere a exportação 1080p concluída — exportar sem assistir')
    lines.append('#    à abertura é violação do checklist de publicação (V09/V15).')
    lines.append('echo "Pré-visualização: assista à abertura (0–30s) de $OUT_DIR/video_final.mp4"')
    lines.append('ffplay -ss 0 -t 30 -autoexit "$OUT_DIR/video_final.mp4" || true')
    lines.append('')
    lines.append('echo "Montagem concluída: $OUT_DIR/video_final.mp4"')
    return NL.join(lines) + NL


def build_ffmetadata(pack: PromptPack) -> str:
    """Arquivo ffmetadata com os capítulos do vídeo.

    Fim de cada capítulo = início do próximo capítulo; o último capítulo
    termina na duração total coberta pelas cenas (ou duration_min, se não
    houver cenas). Antes de v0.1.1 o fim era fixo em início+60 s, o que
    sobrepunha capítulos com menos de 60 s entre si (ex.: 03:12→03:28).
    """
    lines = [';FFMETADATA1', f'title={pack.title}', 'artist=Canal (narração ElevenLabs)', '']
    chapters = sorted(pack.chapters, key=lambda c: c.start_sec)
    total_ms = int(pack.total_seconds * 1000)
    if total_ms <= 0:
        total_ms = int(pack.duration_min * 60 * 1000)
    for i, chapter in enumerate(chapters):
        start_ms = int(chapter.start_sec * 1000)
        if i + 1 < len(chapters):
            end_ms = int(chapters[i + 1].start_sec * 1000)
        else:
            end_ms = total_ms if total_ms > start_ms else start_ms + 60000
        lines.append('[CHAPTER]')
        lines.append('TIMEBASE=1/1000')
        lines.append(f'START={start_ms}')
        lines.append(f'END={end_ms}')
        lines.append(f'title={chapter.title}')
        lines.append('')
    return NL.join(lines)


def assembly_plan_markdown(pack: PromptPack, storyboard: list[StoryboardScene]) -> str:
    """Plano de montagem legível."""
    width, height = dimensions_for(pack)
    found, version = check_ffmpeg()
    lines = [
        f'# Plano de montagem — {pack.title}',
        '',
        'Plano (dry-run): nenhum vídeo foi renderizado.',
        '',
        f'- Resolução de exportação: {width}x{height} ({pack.aspect})',
        f"- ffmpeg disponível: {'sim' if found else 'não'}"
        + (f' — {version}' if version else ''),
        f'- Segmentos (um por cena): {len(storyboard)}',
        f'- Capítulos (ffmetadata): {len(pack.chapters)}',
        '- Pré-visualização final: assistir à abertura (0–30 s) e conferir se os cortes acompanham a narração antes de considerar a exportação 1080p concluída (V09/V15).',
        '',
    ]
    for item in storyboard:
        lines.append(
            f'- Cena {item.scene_index + 1}: {item.start_sec:.0f}s–{item.end_sec:.0f}s · '
            f'{item.visual_type} · transição {item.transition}'
        )
    return NL.join(lines)
