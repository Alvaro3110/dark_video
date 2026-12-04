"""Testes dos presets de texto cinético no motion map (v0.3.0)."""

from __future__ import annotations

import pytest

from dark_video_generator.models import StoryboardScene
from dark_video_generator.stages.motion_map import (
    build_motion_map,
    kinetic_preset_event,
    list_kinetic_presets,
    validate_motion_map,
)


def _board_text_on_screen(pack):
    return [
        StoryboardScene(
            scene_index=0, start_sec=0, end_sec=60, visual_type="text-on-screen",
            image_prompt="texto", license_note="", duration_sec=60,
            transition="fade", narration_excerpt="",
        ),
        StoryboardScene(
            scene_index=1, start_sec=60, end_sec=120, visual_type="map",
            image_prompt="mapa", license_note="", duration_sec=60,
            transition="fade", narration_excerpt="",
        ),
    ]


def test_lista_os_tres_presets():
    assert list_kinetic_presets() == ["destaque", "pop-palavra", "slide-in"]


def test_evento_cinetico_traz_preset_e_css():
    event = kinetic_preset_event("pop-palavra", "Texto na tela: baht", 12.0, 2.0)
    assert event.kind == "text"
    assert event.at_sec == 12.0
    assert "[cinético: pop-palavra]" in event.description
    assert "@keyframes pop" in event.description


def test_preset_desconhecido_e_erro():
    with pytest.raises(ValueError, match="preset cinético desconhecido"):
        kinetic_preset_event("explode", "texto", 1.0)


def test_build_motion_map_com_preset_usa_texto_cinetico(pack):
    motion_map = build_motion_map(pack, _board_text_on_screen(pack), kinetic_preset="destaque")
    texts = [e for s in motion_map.scenes for e in s.events if e.kind == "text"]
    assert len(texts) == 1
    assert "[cinético: destaque]" in texts[0].description
    assert validate_motion_map(motion_map, pack) == []


def test_build_motion_map_sem_preset_nao_muda_nada(pack):
    motion_map = build_motion_map(pack, _board_text_on_screen(pack))
    texts = [e for s in motion_map.scenes for e in s.events if e.kind == "text"]
    assert len(texts) == 1
    assert "[cinético:" not in texts[0].description
    assert validate_motion_map(motion_map, pack) == []


def test_mais_de_um_texto_cinetico_por_cena_reprova(pack):
    motion_map = build_motion_map(pack, _board_text_on_screen(pack), kinetic_preset="slide-in")
    scene = motion_map.scenes[0]
    scene.events.append(kinetic_preset_event("pop-palavra", "outro texto", 20.0, 2.0))
    errors = validate_motion_map(motion_map, pack)
    assert any("cinéticos" in e for e in errors)
