"""Testes do motion map (v0.2.0, specs/MOTION_MAP.md)."""

from __future__ import annotations

from dark_video_generator.stages.motion_map import (
    build_motion_map,
    motion_map_from_dict,
    motion_map_to_dict,
    motion_map_to_markdown,
    validate_motion_map,
)
from dark_video_generator.stages.storyboard import build_storyboard


def test_mapa_tem_evento_de_camera_em_toda_cena(pack):
    board = build_storyboard(pack)
    motion_map = build_motion_map(pack, board)
    assert len(motion_map.scenes) == len(pack.scenes)
    assert motion_map.approved is False
    for scene in motion_map.scenes:
        kinds = [e.kind for e in scene.events]
        assert "camera" in kinds
        assert "transition" in kinds


def test_mapa_reaproveita_gatilhos_do_storyboard(pack):
    board = build_storyboard(pack)
    motion_map = build_motion_map(pack, board)
    graphics = [e for s in motion_map.scenes for e in s.events if e.kind == "graphic"]
    triggers = [t for s in board for t in s.graphic_triggers]
    assert len(graphics) == len(triggers)
    for event in graphics:
        assert event.trigger_word in event.description or event.trigger_word


def test_densidade_pouca_limita_a_1_grafico_por_cena(pack):
    board = build_storyboard(pack)
    motion_map = build_motion_map(pack, board, density="pouca")
    for scene in motion_map.scenes:
        graphics = [e for e in scene.events if e.kind == "graphic"]
        assert len(graphics) <= 1


def test_densidade_invalida_e_erro(pack):
    board = build_storyboard(pack)
    try:
        build_motion_map(pack, board, density="insana")
    except ValueError as exc:
        assert "densidade inválida" in str(exc)
    else:
        raise AssertionError("densidade inválida deveria levantar ValueError")


def test_validacao_reprova_evento_fora_da_cena(pack):
    board = build_storyboard(pack)
    motion_map = build_motion_map(pack, board)
    motion_map.scenes[0].events[0].at_sec = 9999.0
    errors = validate_motion_map(motion_map, pack)
    assert any("fora da cena" in e for e in errors)


def test_validacao_reprova_gatilho_que_nao_ocorre_na_narracao(pack):
    from dark_video_generator.stages.motion_map import MotionEvent

    board = build_storyboard(pack)
    motion_map = build_motion_map(pack, board)
    motion_map.scenes[0].events.append(
        MotionEvent(at_sec=5.0, kind="graphic", description="Gráfico inventado",
                    trigger_word="palavra-que-nao-existe", duration_sec=3.0)
    )
    errors = validate_motion_map(motion_map, pack)
    assert any("não ocorre na narração" in e for e in errors)


def test_mapa_serializa_e_reconstroi(pack):
    board = build_storyboard(pack)
    motion_map = build_motion_map(pack, board)
    restored = motion_map_from_dict(motion_map_to_dict(motion_map))
    assert restored.video_title == motion_map.video_title
    assert len(restored.scenes) == len(motion_map.scenes)
    assert restored.approved is False
    restored.approved = True
    restored.approved_at = "2026-12-04T00:00:00Z"
    assert motion_map_to_dict(restored)["approved"] is True


def test_markdown_diz_que_nao_esta_aprovado(pack):
    board = build_storyboard(pack)
    motion_map = build_motion_map(pack, board)
    md = motion_map_to_markdown(motion_map)
    assert "NÃO — aprovar antes de renderizar" in md
    assert "Cena 1" in md
