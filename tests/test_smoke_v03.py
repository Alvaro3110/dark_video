"""Smoke end-to-end v0.3.0: transcrever + cortar + montar um Shorts de teste.

Tudo sintético/local, sem custo, sem chave, sem rede.
"""

from __future__ import annotations

import subprocess
from pathlib import Path

import pytest

from dark_video_generator.models import PromptPack
from dark_video_generator.stages.hyperframes import (
    find_chromium,
    find_node,
    find_playwright_core,
    render_html_to_mp4,
)
from dark_video_generator.stages.rhythm import apply_rhythm, detect_scenes
from dark_video_generator.stages.shorts import plan_shorts, render_shorts
from dark_video_generator.stages.talking_head import render_talking_head
from dark_video_generator.stages.whisper_transcribe import (
    transcribe_audio,
    write_transcription_files,
)
from tests.conftest import make_pack_dict
from tests.test_hyperframes import TINY_HTML

ROOT = Path(__file__).resolve().parents[1]


def _ffmpeg(*args: str) -> None:
    subprocess.run(["ffmpeg", "-y", *args], capture_output=True, check=True)


def _stub(_audio: str):
    return [
        {"start_sec": 0.0, "end_sec": 2.0, "text": "Primeira cena de teste",
         "words": [{"word": "Primeira", "start_sec": 0.0, "end_sec": 0.7},
                   {"word": "cena", "start_sec": 0.7, "end_sec": 1.2},
                   {"word": "de", "start_sec": 1.2, "end_sec": 1.4},
                   {"word": "teste", "start_sec": 1.4, "end_sec": 2.0}]},
    ]


def _srt_every_5s(total_sec: int = 60) -> str:
    blocks = []
    for i in range(0, total_sec, 5):
        blocks.append(f"{i // 5 + 1}\n00:00:{i:02d},000 --> 00:00:{i + 5:02d},000\nFala número {i // 5 + 1}.\n")
    return "\n".join(blocks)


def test_smoke_v03_transcrever_cortar_montar(tmp_path):
    out = tmp_path / "smoke"
    out.mkdir()
    # 1. Vídeo longo sintético (60 s, com áudio).
    longo = tmp_path / "longo.mp4"
    _ffmpeg("-f", "lavfi", "-i", "testsrc=duration=60:size=320x180:rate=30",
            "-f", "lavfi", "-i", "sine=frequency=440:duration=60",
            "-c:v", "libx264", "-pix_fmt", "yuv420p", "-c:a", "aac",
            "-shortest", str(longo))
    # 2. Transcrição (stub — faster-whisper ausente; marcado como não medido).
    audio = tmp_path / "fala.mp3"
    _ffmpeg("-f", "lavfi", "-i", "sine=frequency=440:duration=3",
            "-c:a", "libmp3lame", str(audio))
    transcription = transcribe_audio(str(audio), transcriber=_stub)
    assert transcription.measured is False
    paths = write_transcription_files(
        transcription, str(out / "transcricao"), "Primeira cena de teste")
    assert Path(paths["json"]).exists()
    assert Path(paths["word_srt"]).exists()
    # 3. Shorts: planejar 2 cortes e renderizar o primeiro (com --approve).
    data = make_pack_dict(
        duration_min=1,
        chapters=[
            {"time": "00:00", "title": "Abertura", "start_sec": 0},
            {"time": "00:30", "title": "Meio", "start_sec": 30},
        ],
        scenes=[
            {"start_sec": 0, "end_sec": 30, "narration": "Primeira cena de teste. Resto.",
             "visual_direction": "Mapa de teste.", "broll_prompts": ["mapa"]},
            {"start_sec": 30, "end_sec": 60, "narration": "Segunda cena de teste. Resto.",
             "visual_direction": "Gráfico de teste.", "broll_prompts": ["gráfico"]},
        ],
    )
    pack = PromptPack.from_dict(data)
    srt = _srt_every_5s()
    cuts = plan_shorts(pack, srt, max_sec=30)
    assert len(cuts) == 2
    report = render_shorts(cuts[:1], str(longo), srt, str(out / "shorts"))
    assert report["ok"] is True
    assert Path(report["shorts"][0]["file"]).exists()
    # 4. Ritmo: detectar os cortes de um vídeo de referência e aplicar.
    ref = tmp_path / "cores.mp4"
    _ffmpeg("-f", "lavfi", "-i", "color=c=red:s=320x180:d=1",
            "-f", "lavfi", "-i", "color=c=blue:s=320x180:d=1",
            "-f", "lavfi", "-i", "color=c=green:s=320x180:d=1",
            "-filter_complex", "[0:v][1:v][2:v]concat=n=3:v=1:a=0",
            "-c:v", "libx264", "-pix_fmt", "yuv420p", str(ref))
    rhythm_map = detect_scenes(str(ref), threshold=0.4)
    applied = apply_rhythm(rhythm_map, 30.0)
    assert applied[0] == 0.0 and applied[-1] == 30.0
    # 5. HyperFrames: HTML tiny vira MP4 (só se o Chromium estiver presente).
    if find_node() and find_playwright_core() and find_chromium():
        html = tmp_path / "cena.html"
        html.write_text(TINY_HTML, encoding="utf-8")
        hf = render_html_to_mp4(str(html), str(out / "hf.mp4"),
                                duration_sec=1.0, fps=2, width=320, height=180)
        assert hf["ok"] is True
        assert Path(hf["output"]).exists()
    # 6. Talking-head: polir um clipe de 4 s com silêncios.
    fala = tmp_path / "fala.mp4"
    _ffmpeg("-f", "lavfi", "-i", "testsrc=duration=4:size=320x180:rate=30",
            "-f", "lavfi", "-i",
            "aevalsrc='sin(2*PI*440*t)*lt(mod(t,2),1)':duration=4",
            "-c:v", "libx264", "-pix_fmt", "yuv420p", "-c:a", "aac",
            "-shortest", str(fala))
    th = render_talking_head(str(fala), srt, str(out / "th"))
    assert th["ok"] is True
    assert Path(th["output"]).exists()
    assert th["removed_sec"] > 0.5
