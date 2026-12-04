"""Estágio 3 — narração com ElevenLabs (primeira classe).

Chunking por cena, em pt-BR, com no máximo 2.500 caracteres por chunk
(configurável em ``config/providers.yaml``), corte em fronteira de frase
e estimativa de duração (~1.000 caracteres ≈ 1 min de fala). Em dry-run,
o resultado é um plano de narração + manifesto de áudio — nunca áudio.
"""

from __future__ import annotations

from dark_video_generator.config import ElevenLabsConfig
from dark_video_generator.models import NarrationChunk, PromptPack
from dark_video_generator.providers.elevenlabs import estimate_seconds, split_into_chunks

WORDS_PER_MINUTE = 150  # referência de ritmo para documentário em pt-BR
NL = chr(10)


def chunk_narration(
    pack: PromptPack,
    config: ElevenLabsConfig | None = None,
) -> list[NarrationChunk]:
    """Divide a narração de cada cena em chunks ElevenLabs."""
    cfg = config or ElevenLabsConfig()
    chunks: list[NarrationChunk] = []
    index = 0
    for scene_index, scene in enumerate(pack.scenes):
        parts = split_into_chunks(scene.narration, cfg.max_chars_per_chunk)
        offset = 0.0
        for part in parts:
            estimated = estimate_seconds(len(part))
            chunks.append(
                NarrationChunk(
                    index=index,
                    scene_index=scene_index,
                    text=part,
                    char_count=len(part),
                    estimated_sec=estimated,
                    start_sec=scene.start_sec + offset,
                    voice_id=cfg.voice_id or '',
                    model_id=cfg.model_id,
                )
            )
            offset += estimated
            index += 1
    return chunks


def format_srt_timestamp(seconds: float) -> str:
    """Formata segundos como timestamp SRT (HH:MM:SS,mmm)."""
    total_ms = max(0, int(round(seconds * 1000)))
    hours, rest = divmod(total_ms, 3_600_000)
    minutes, rest = divmod(rest, 60_000)
    secs, ms = divmod(rest, 1000)
    return f'{hours:02d}:{minutes:02d}:{secs:02d},{ms:03d}'


def generate_srt(chunks: list[NarrationChunk]) -> str:
    """SRT a partir dos chunks, com timestamps da narração planejada."""
    blocks: list[str] = []
    for chunk in chunks:
        start = format_srt_timestamp(chunk.start_sec)
        end = format_srt_timestamp(chunk.start_sec + chunk.estimated_sec)
        blocks.append(NL.join([str(chunk.index + 1), f'{start} --> {end}', chunk.text, '']))
    return NL.join(blocks)


def narration_plan_markdown(pack: PromptPack, chunks: list[NarrationChunk]) -> str:
    """Plano de narração legível: chunks, caracteres, duração estimada."""
    total_chars = sum(c.char_count for c in chunks)
    total_sec = sum(c.estimated_sec for c in chunks)
    lines = [
        f'# Plano de narração — {pack.title}',
        '',
        'Provedor: ElevenLabs (principal) · fallback: Google TTS.',
        'Plano (dry-run): nenhum áudio foi produzido.',
        '',
        f'- Chunks: {len(chunks)}',
        f'- Caracteres totais: {total_chars}',
        f'- Duração estimada da narração: {total_sec / 60:.1f} min (~{WORDS_PER_MINUTE} palavras/min)',
        '- Voz: uma só voz de narrador por canal (ver specs/ELEVENLABS.md)',
        '',
    ]
    for chunk in chunks:
        lines.append(
            f'## Chunk {chunk.index + 1} — cena {chunk.scene_index + 1} · '
            f'{chunk.char_count} caracteres · ~{chunk.estimated_sec:.0f}s · início {chunk.start_sec:.0f}s'
        )
        lines.append('')
        lines.append(chunk.text)
        lines.append('')
    return NL.join(lines)
