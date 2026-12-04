"""Testes do chunking ElevenLabs e do SRT."""

from __future__ import annotations

import re

from dark_video_generator.config import ElevenLabsConfig
from dark_video_generator.providers.elevenlabs import split_into_chunks
from dark_video_generator.stages.narration import (
    chunk_narration,
    format_srt_timestamp,
    generate_srt,
)

SRT_TS = re.compile(r"^\d{2}:\d{2}:\d{2},\d{3} --> \d{2}:\d{2}:\d{2},\d{3}$")


def test_chunking_nao_excede_max_chars():
    text = " ".join(f"Frase número {i} com conteúdo suficiente para somar caracteres." for i in range(200))
    chunks = split_into_chunks(text, 2500)
    assert chunks
    assert all(len(c) <= 2500 for c in chunks)
    assert "".join(chunks).replace(" ", "") == text.replace(" ", "")


def test_chunking_corta_em_fronteira_de_frase():
    text = "Primeira frase completa. Segunda frase completa! Terceira frase completa? Quarta frase."
    chunks = split_into_chunks(text, 60)
    assert chunks
    for chunk in chunks[:-1]:
        assert chunk.rstrip()[-1] in ".!?"


def test_chunking_texto_curto_vira_um_chunk():
    assert split_into_chunks("Texto curto.", 2500) == ["Texto curto."]
    assert split_into_chunks("", 2500) == []
    assert split_into_chunks("   ", 2500) == []


def test_chunks_nao_misturam_cenas(pack):
    chunks = chunk_narration(pack, ElevenLabsConfig())
    assert chunks
    assert all(c.scene_index in (0, 1) for c in chunks)
    assert chunks[0].scene_index == 0
    assert chunks[-1].scene_index == 1
    assert all(c.char_count <= 2500 for c in chunks)


def test_format_srt_timestamp():
    assert format_srt_timestamp(0) == "00:00:00,000"
    assert format_srt_timestamp(3661.5) == "01:01:01,500"
    assert format_srt_timestamp(62.25) == "00:01:02,250"


def test_srt_timestamps_bem_formados(pack):
    chunks = chunk_narration(pack, ElevenLabsConfig())
    srt = generate_srt(chunks)
    blocks = [b for b in srt.strip().split("\n\n") if b.strip()]
    assert len(blocks) == len(chunks)
    for i, block in enumerate(blocks):
        lines = block.splitlines()
        assert lines[0] == str(i + 1)
        assert SRT_TS.match(lines[1]), f"timestamp SRT inválido: {lines[1]}"
        assert lines[2].strip()
