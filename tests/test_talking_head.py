"""Testes do talking-head — polimento de gravação (v0.3.0)."""

from __future__ import annotations

import subprocess
from pathlib import Path

import pytest

from dark_video_generator.stages.talking_head import (
    detect_silences,
    plan_silence_cuts,
    render_talking_head,
    segments_to_keep,
    talking_head_ffmpeg_cmd,
    talking_head_plan,
    zoom_pulse_filter,
)


def _make_talking_video(path: Path) -> None:
    # 4 s: 1 s de tom, 1 s de silêncio, 1 s de tom, 1 s de silêncio.
    subprocess.run(
        ["ffmpeg", "-y", "-f", "lavfi", "-i",
         "testsrc=duration=4:size=320x180:rate=30",
         "-f", "lavfi", "-i",
         "aevalsrc='sin(2*PI*440*t)*lt(mod(t,2),1)':duration=4",
         "-c:v", "libx264", "-pix_fmt", "yuv420p", "-c:a", "aac",
         "-shortest", str(path)],
        capture_output=True, check=True,
    )


def test_detecta_silencios_no_audio_com_lacunas(tmp_path):
    video = tmp_path / "fala.mp4"
    _make_talking_video(video)
    silences = detect_silences(str(video))
    assert len(silences) >= 1
    middles = [s for s in silences if 0.8 < s.start_sec < 1.2]
    assert middles, f"silêncio do meio não detectado: {silences}"
    assert middles[0].duration_sec == pytest.approx(1.0, abs=0.3)


def test_plano_de_cortes_mantem_respiro(tmp_path):
    video = tmp_path / "fala.mp4"
    _make_talking_video(video)
    silences = detect_silences(str(video))
    cuts = plan_silence_cuts(silences, 4.0)
    assert cuts, "nenhum corte planejado"
    for start, end in cuts:
        assert end - start >= 0.5  # só silêncio longo vira corte
    kept = segments_to_keep(4.0, cuts)
    assert kept[0][0] == 0.0
    assert kept[0][1] == pytest.approx(1.0, abs=0.15)  # fala até o silêncio
    assert any(abs(s - 1.75) < 0.15 for s, _ in kept)  # recomeça após o respiro
    assert kept[-1][1] <= 4.0
    assert all(e - s > 0.05 for s, e in kept)


def test_silencio_curto_nao_vira_corte():
    from dark_video_generator.stages.talking_head import Silence
    cuts = plan_silence_cuts([Silence(1.0, 1.5)], 4.0)
    assert cuts == []


def test_zoom_pulse_e_sutil_e_tem_ciclo_de_4s():
    filt = zoom_pulse_filter(1080, 1920)
    assert "zoompan" in filt
    assert "1+0.05" in filt
    assert "s=1080x1920" in filt
    assert "120" in filt  # 30 fps x 4 s por ciclo


def test_comando_ffmpeg_tem_trim_concat_zoom_e_legendas(tmp_path):
    cmd = talking_head_ffmpeg_cmd(
        "/tmp/fala.mp4", "/tmp/leg.srt", "/tmp/saida.mp4",
        [(1.0, 1.75)], 4.0, "9:16",
    )
    joined = " ".join(cmd)
    assert "trim=start=0.000:end=1.000" in joined
    assert "concat=n=2" in joined
    assert "crop=ih*9/16:ih" in joined
    assert "zoompan" in joined
    assert "subtitles=" in joined
    assert "loudnorm" in joined


def test_video_sem_audio_e_erro(tmp_path):
    video = tmp_path / "mudo.mp4"
    subprocess.run(
        ["ffmpeg", "-y", "-f", "lavfi", "-i",
         "testsrc=duration=2:size=320x180:rate=30",
         "-c:v", "libx264", "-pix_fmt", "yuv420p", str(video)],
        capture_output=True, check=True,
    )
    with pytest.raises(ValueError, match="sem faixa de áudio"):
        talking_head_plan(str(video))


def test_render_pole_o_video_e_encurta(tmp_path):
    video = tmp_path / "fala.mp4"
    _make_talking_video(video)
    srt = (
        "1\n00:00:00,000 --> 00:00:01,000\nOlá, tudo bem?\n\n"
        "2\n00:00:02,000 --> 00:00:03,000\nVamos lá.\n"
    )
    report = render_talking_head(str(video), srt, str(tmp_path / "out"))
    assert report["ok"] is True
    assert Path(report["output"]).exists()
    # 4 s menos os silêncios removidos (meio: 0,75 s; fim: 1,0 s se pareado)
    assert 2.0 <= report["measured_sec"] <= 3.5
    assert report["removed_sec"] == pytest.approx(4.0 - report["measured_sec"], abs=0.15)
    assert report["removed_sec"] > 0.5
