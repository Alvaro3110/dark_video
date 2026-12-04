"""Testes dos Shorts — vídeo longo vira Shorts 9:16 (v0.3.0)."""

from __future__ import annotations

import json
import subprocess
from pathlib import Path

import pytest

from dark_video_generator.stages.shorts import (
    cut_srt,
    parse_srt,
    parse_srt_timestamp,
    plan_shorts,
    render_shorts,
    shorts_ffmpeg_script,
    shorts_plan_to_dict,
    shorts_plan_to_markdown,
)
from tests.conftest import make_pack_dict

ROOT = Path(__file__).resolve().parents[1]


def _srt_every_5s(total_sec: int = 120) -> str:
    blocks = []
    for i in range(0, total_sec, 5):
        start = f"00:00:{i:02d},000"
        end = f"00:00:{i + 5:02d},000"
        blocks.append(f"{i // 5 + 1}\n{start} --> {end}\nFala número {i // 5 + 1}.\n")
    return "\n".join(blocks)


def _pack_1min():
    data = make_pack_dict(
        duration_min=1,
        chapters=[
            {"time": "00:00", "title": "Abertura", "start_sec": 0},
            {"time": "00:30", "title": "Meio", "start_sec": 30},
        ],
        scenes=[
            {"start_sec": 0, "end_sec": 30, "narration": "Primeira cena de teste. Resto da cena.",
             "visual_direction": "Mapa de teste.", "broll_prompts": ["mapa"]},
            {"start_sec": 30, "end_sec": 60, "narration": "Segunda cena de teste. Resto da cena.",
             "visual_direction": "Gráfico de teste.", "broll_prompts": ["gráfico"]},
        ],
    )
    from dark_video_generator.models import PromptPack
    return PromptPack.from_dict(data)


def _make_long_video(path: Path, seconds: int = 60) -> None:
    subprocess.run(
        ["ffmpeg", "-y", "-f", "lavfi", "-i",
         f"testsrc=duration={seconds}:size=320x180:rate=30",
         "-f", "lavfi", "-i", f"sine=frequency=440:duration={seconds}",
         "-c:v", "libx264", "-pix_fmt", "yuv420p", "-c:a", "aac",
         "-shortest", str(path)],
        capture_output=True, check=True,
    )


def test_parse_timestamp_ida_e_volta():
    from dark_video_generator.stages.narration import format_srt_timestamp
    assert parse_srt_timestamp("00:01:30,500") == 90.5
    assert format_srt_timestamp(90.5) == "00:01:30,500"


def test_plano_um_short_por_capitulo(pack):
    cuts = plan_shorts(pack, _srt_every_5s())
    assert len(cuts) == 2
    assert cuts[0].title == "Introdução"
    assert cuts[0].start_sec == 0 and cuts[0].end_sec == 60
    assert cuts[1].title == "Desenvolvimento"
    assert cuts[1].duration_sec == 60
    assert cuts[0].hook.startswith("Primeira cena de teste")


def test_capitulo_longo_dividido_no_fim_de_frase(pack):
    cuts = plan_shorts(pack, _srt_every_5s(), max_sec=30)
    assert len(cuts) == 4
    assert all(c.duration_sec <= 30 for c in cuts)
    assert all(not c.split_mid_sentence for c in cuts)
    assert cuts[0].end_sec == 30
    assert cuts[2].title == "Desenvolvimento (parte 1)"


def test_max_sec_fora_do_intervalo_e_erro(pack):
    with pytest.raises(ValueError, match="max_sec inválido"):
        plan_shorts(pack, "", max_sec=10)
    with pytest.raises(ValueError, match="max_sec inválido"):
        plan_shorts(pack, "", max_sec=120)


def test_pack_sem_capitulos_e_erro(pack):
    pack.chapters = []
    with pytest.raises(ValueError, match="sem capítulos"):
        plan_shorts(pack)


def test_cut_srt_recorta_e_zera_tempos():
    cues = parse_srt(_srt_every_5s(30))
    assert len(cues) == 6
    cut = cut_srt(cues, 10, 20)
    assert "00:00:00,000 --> 00:00:05,000" in cut
    assert "Fala número 3." in cut
    assert "Fala número 2." not in cut


def test_script_ffmpeg_tem_crop_vertical_e_legendas(pack):
    cuts = plan_shorts(pack, _srt_every_5s())
    script = shorts_ffmpeg_script(cuts, "/tmp/longo.mp4", "/tmp/narracao.srt", "/tmp/out")
    assert "crop=ih*9/16:ih" in script
    assert "scale=1080:1920" in script
    assert "subtitles=" in script
    assert "short-01" in script and "short-02" in script


def test_plano_markdown_e_json(pack):
    cuts = plan_shorts(pack, _srt_every_5s())
    assert "Short 1" in shorts_plan_to_markdown(cuts, "longo.mp4", 60)
    data = shorts_plan_to_dict(cuts, "longo.mp4", 60)
    assert data["shorts"][0]["file"].startswith("short-01-")
    assert json.dumps(data, ensure_ascii=False)


def test_render_shorts_com_video_sintetico(tmp_path):
    video = tmp_path / "longo.mp4"
    _make_long_video(video, 60)
    pack = _pack_1min()
    cuts = plan_shorts(pack, _srt_every_5s(60))
    assert len(cuts) == 2
    report = render_shorts(cuts, str(video), _srt_every_5s(60), str(tmp_path / "out"))
    assert report["ok"] is True
    for item in report["shorts"]:
        assert Path(item["file"]).exists()
        assert 29.0 <= item["measured_sec"] <= 30.5
        assert item["within_limit"] is True
