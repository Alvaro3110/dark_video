"""Testes do mapa de ritmo — copiar o ritmo de cortes (v0.3.0)."""

from __future__ import annotations

import subprocess
from pathlib import Path

import pytest

from dark_video_generator.stages.rhythm import (
    apply_rhythm,
    detect_scenes,
    rhythm_map_to_dict,
    rhythm_plan_to_markdown,
)


def _make_3color_video(path: Path) -> None:
    subprocess.run(
        ["ffmpeg", "-y",
         "-f", "lavfi", "-i", "color=c=red:s=320x180:d=1",
         "-f", "lavfi", "-i", "color=c=blue:s=320x180:d=1",
         "-f", "lavfi", "-i", "color=c=green:s=320x180:d=1",
         "-filter_complex", "[0:v][1:v][2:v]concat=n=3:v=1:a=0",
         "-c:v", "libx264", "-pix_fmt", "yuv420p", str(path)],
        capture_output=True, check=True,
    )


def test_detecta_cortes_nas_trocas_de_cor(tmp_path):
    video = tmp_path / "cores.mp4"
    _make_3color_video(video)
    rhythm_map = detect_scenes(str(video), threshold=0.4)
    assert rhythm_map.duration_sec == pytest.approx(3.0, abs=0.2)
    assert rhythm_map.cuts[0] == 0.0
    assert any(abs(c - 1.0) < 0.15 for c in rhythm_map.cuts)
    assert any(abs(c - 2.0) < 0.15 for c in rhythm_map.cuts)
    assert len(rhythm_map.cuts) == 3


def test_aplicar_ritmo_escala_proporcionalmente(tmp_path):
    video = tmp_path / "cores.mp4"
    _make_3color_video(video)
    rhythm_map = detect_scenes(str(video), threshold=0.4)
    applied = apply_rhythm(rhythm_map, 6.0)
    assert applied[0] == 0.0
    assert applied[-1] == 6.0
    assert any(abs(c - 2.0) < 0.3 for c in applied)
    assert any(abs(c - 4.0) < 0.3 for c in applied)


def test_aplicar_ritmo_funde_intervalos_curtos(tmp_path):
    video = tmp_path / "cores.mp4"
    _make_3color_video(video)
    rhythm_map = detect_scenes(str(video), threshold=0.4)
    applied = apply_rhythm(rhythm_map, 0.5)
    assert applied == [0.0, 0.5]


def test_threshold_invalido_e_video_inexistente():
    with pytest.raises(ValueError, match="threshold inválido"):
        detect_scenes("/tmp/x.mp4", threshold=0)
    with pytest.raises(FileNotFoundError):
        detect_scenes("/tmp/nao-existe.mp4")


def test_aplicar_ritmo_com_duracao_invalida(tmp_path):
    video = tmp_path / "cores.mp4"
    _make_3color_video(video)
    rhythm_map = detect_scenes(str(video), threshold=0.4)
    with pytest.raises(ValueError, match="duração-alvo inválida"):
        apply_rhythm(rhythm_map, 0)


def test_plano_menciona_que_so_numeros_saem(tmp_path):
    video = tmp_path / "cores.mp4"
    _make_3color_video(video)
    rhythm_map = detect_scenes(str(video), threshold=0.4)
    md = rhythm_plan_to_markdown(rhythm_map, 6.0)
    assert "Só números saem da referência" in md
    data = rhythm_map_to_dict(rhythm_map, 6.0)
    assert data["applied_cuts_sec"][-1] == 6.0
