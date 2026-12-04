"""Testes dos CLIs novos da v0.3.0: transcribe e shorts."""

from __future__ import annotations

import json
import subprocess
from pathlib import Path

import pytest

from dark_video_generator.cli import main
from dark_video_generator.stages.whisper_transcribe import check_faster_whisper
from tests.conftest import make_pack_dict
from tests.test_shorts import _srt_every_5s


def _make_long_video(path: Path, seconds: int = 60) -> None:
    subprocess.run(
        ["ffmpeg", "-y", "-f", "lavfi", "-i",
         f"testsrc=duration={seconds}:size=320x180:rate=30",
         "-f", "lavfi", "-i", f"sine=frequency=440:duration={seconds}",
         "-c:v", "libx264", "-pix_fmt", "yuv420p", "-c:a", "aac",
         "-shortest", str(path)],
        capture_output=True, check=True,
    )


def test_cli_transcribe_sem_faster_whisper_erro_1(tmp_path, capsys):
    audio = tmp_path / "fala.mp3"
    audio.write_bytes(b"fake")
    if check_faster_whisper():
        pytest.skip("faster-whisper instalado — o erro honesto não se aplica aqui")
    code = main(["transcribe", "--audio", str(audio), "--out", str(tmp_path / "out")])
    assert code == 1
    assert "pip install faster-whisper" in capsys.readouterr().err


def test_cli_transcribe_audio_inexistente_erro_2(tmp_path):
    code = main(["transcribe", "--audio", str(tmp_path / "nao-existe.mp3"),
                 "--out", str(tmp_path / "out")])
    assert code == 2


def test_cli_shorts_dry_run_so_plano(tmp_path, pack_path):
    video = tmp_path / "longo.mp4"
    _make_long_video(video, 60)
    srt = tmp_path / "narracao.srt"
    srt.write_text(_srt_every_5s(), encoding="utf-8")
    out = tmp_path / "out"
    code = main(["shorts", "--video", str(video), "--pack", str(pack_path),
                 "--srt", str(srt), "--out", str(out)])
    assert code == 0
    assert (out / "shorts-plan.md").exists()
    assert (out / "shorts-plan.json").exists()
    assert (out / "ffmpeg-plano-shorts.sh").exists()
    assert not list(out.glob("short-*.mp4"))  # dry-run: nenhum MP4


def test_cli_shorts_approve_corta(tmp_path):
    video = tmp_path / "longo.mp4"
    _make_long_video(video, 60)
    pack_data = make_pack_dict(
        duration_min=1,
        chapters=[{"time": "00:00", "title": "Único", "start_sec": 0}],
        scenes=[{"start_sec": 0, "end_sec": 60, "narration": "Cena única de teste.",
                 "visual_direction": "Mapa.", "broll_prompts": ["mapa"]}],
    )
    pack_file = tmp_path / "pack.json"
    pack_file.write_text(json.dumps(pack_data, ensure_ascii=False), encoding="utf-8")
    srt = tmp_path / "narracao.srt"
    srt.write_text(_srt_every_5s(), encoding="utf-8")
    out = tmp_path / "out"
    code = main(["shorts", "--video", str(video), "--pack", str(pack_file),
                 "--srt", str(srt), "--out", str(out), "--approve"])
    assert code == 0
    mp4s = list(out.glob("short-*.mp4"))
    assert len(mp4s) == 1
    assert (out / "shorts-report.json").exists()
    report = json.loads((out / "shorts-report.json").read_text(encoding="utf-8"))
    assert report["ok"] is True
