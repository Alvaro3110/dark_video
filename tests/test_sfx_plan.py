"""Testes do plano de SFX (v0.2.0, specs/SFX.md)."""

from __future__ import annotations

import subprocess

from dark_video_generator.stages.motion_map import build_motion_map
from dark_video_generator.stages.sfx import build_sfx_plan, sfx_plan_to_markdown
from dark_video_generator.stages.storyboard import build_storyboard


def test_um_sfx_por_movimento_do_mapa(pack):
    board = build_storyboard(pack)
    motion_map = build_motion_map(pack, board)
    plan = build_sfx_plan(pack, motion_map=motion_map, sfx_dir="/tmp/inexistente-sfx")
    map_events = sum(len(s.events) for s in motion_map.scenes)
    assert len(plan.events) == map_events
    assert all(e.level_db == -18 for e in plan.events)


def test_sem_pasta_local_tudo_fica_pendente(pack):
    board = build_storyboard(pack)
    plan = build_sfx_plan(pack, storyboard=board, sfx_dir="/tmp/inexistente-sfx")
    assert plan.events
    assert all(e.source == "pendente" for e in plan.events)
    assert all(e.file is None for e in plan.events)


def test_arquivo_local_e_resolvido(tmp_path, pack):
    sfx_dir = tmp_path / "sfx"
    sfx_dir.mkdir()
    # whoosh-suave é a chave dos eventos de câmera/transição.
    (sfx_dir / "whoosh-suave.mp3").write_bytes(b"fake")
    board = build_storyboard(pack)
    motion_map = build_motion_map(pack, board)
    plan = build_sfx_plan(pack, motion_map=motion_map, sfx_dir=str(sfx_dir))
    camera_events = [e for e in plan.events if e.kind == "camera"]
    assert camera_events
    assert all(e.source == "local" for e in camera_events)
    assert all(e.file and e.file.endswith("whoosh-suave.mp3") for e in camera_events)


def test_sfx_nunca_acima_de_menos_12_db(pack):
    board = build_storyboard(pack)
    plan = build_sfx_plan(pack, storyboard=board, sfx_dir="/tmp/inexistente-sfx")
    assert all(e.level_db <= -12 for e in plan.events)


def test_markdown_registra_nivel_e_pendencia(pack):
    board = build_storyboard(pack)
    plan = build_sfx_plan(pack, storyboard=board, sfx_dir="/tmp/inexistente-sfx")
    md = sfx_plan_to_markdown(plan)
    assert "−18 dB" in md
    assert "pendente" in md
