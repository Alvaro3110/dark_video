"""Testes do estágio 2 — storyboard."""

from __future__ import annotations

from dark_video_generator.stages.storyboard import (
    VISUAL_TYPES,
    build_storyboard,
    classify_visual_type,
)


def test_um_plano_por_cena(pack):
    storyboard = build_storyboard(pack)
    assert len(storyboard) == len(pack.scenes)
    assert [s.scene_index for s in storyboard] == [0, 1]


def test_duracao_do_plano_confere_com_a_cena(pack):
    storyboard = build_storyboard(pack)
    for item, scene in zip(storyboard, pack.scenes):
        assert item.duration_sec == scene.duration_sec
        assert item.start_sec == scene.start_sec
        assert item.end_sec == scene.end_sec


def test_tipos_visuais_validos(pack):
    storyboard = build_storyboard(pack)
    assert all(s.visual_type in VISUAL_TYPES for s in storyboard)


def test_classificacao_por_direcao_visual():
    assert classify_visual_type("Mapa da região.", []) == "map"
    assert classify_visual_type("Linha do tempo dos eventos.", []) == "timeline"
    assert classify_visual_type("Gráfico com os dados.", []) == "graph"
    assert classify_visual_type("Foto de arquivo.", []) == "licensed-photo"
    assert classify_visual_type("Cena genérica.", []) == "illustration"


def test_todo_plano_registra_licenca(pack):
    storyboard = build_storyboard(pack)
    for item in storyboard:
        assert "Wikimedia" in item.license_note
        assert "TV" in item.license_note
        assert item.image_prompt.strip()
        assert item.narration_excerpt.strip()
