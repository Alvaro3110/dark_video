"""Testes do estágio 6 — montagem ffmpeg."""

from __future__ import annotations

from dark_video_generator.models import PromptPack
from dark_video_generator.stages.assembly import (
    build_assembly_script,
    build_ffmetadata,
    check_ffmpeg,
    dimensions_for,
)
from dark_video_generator.stages.storyboard import build_storyboard
from tests.conftest import make_pack_dict


def test_ffmpeg_disponivel_nesta_vm():
    found, version = check_ffmpeg()
    assert found is True
    assert version and "ffmpeg" in version.lower()


def test_script_cobre_todas_as_cenas_em_ordem(pack):
    storyboard = build_storyboard(pack)
    script = build_assembly_script(pack, storyboard, out_dir="out")
    markers = [f"segmento_{i + 1:02d}.mp4" for i in range(len(storyboard))]
    positions = [script.index(m) for m in markers]
    assert positions == sorted(positions)
    assert "video_final.mp4" in script
    assert "1920x1080" in script or "1920" in script


def test_dimensoes_por_tipo_de_video(pack):
    assert dimensions_for(pack) == (1920, 1080)
    shorts = PromptPack.from_dict(make_pack_dict(video_type="shorts", aspect="9:16"))
    assert dimensions_for(shorts) == (1080, 1920)


def test_ffmetadata_contem_capitulos(pack):
    metadata = build_ffmetadata(pack)
    assert metadata.startswith(";FFMETADATA1")
    for chapter in pack.chapters:
        assert chapter.title in metadata
        assert f"START={int(chapter.start_sec * 1000)}" in metadata


def test_ffmetadata_fim_e_inicio_do_proximo_capitulo():
    # Capítulos irregulares (como no exemplo Fraga/Soros: 0, 32, 72 s):
    # o fim de cada capítulo é o início do próximo; o último termina na
    # duração total das cenas. Antes de v0.1.1 o fim era início+60 s e
    # capítulos com menos de 60 s entre si se sobrepunham.
    pack = PromptPack.from_dict(make_pack_dict(
        chapters=[
            {"time": "00:00", "title": "Abertura", "start_sec": 0},
            {"time": "00:32", "title": "Meio", "start_sec": 32},
            {"time": "01:12", "title": "Fim", "start_sec": 72},
        ],
        scenes=[
            {"start_sec": 0, "end_sec": 120, "narration": "Primeira cena de teste.",
             "visual_direction": "Mapa de teste.", "broll_prompts": ["mapa de teste"]},
        ],
    ))
    metadata = build_ffmetadata(pack)
    assert "START=0\nEND=32000" in metadata
    assert "START=32000\nEND=72000" in metadata
    assert "START=72000\nEND=120000" in metadata
