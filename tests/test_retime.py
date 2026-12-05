"""Testes do estágio de re-temporização pelas durações reais do áudio (v0.4.0)."""

from __future__ import annotations

import json
import re
import subprocess
from pathlib import Path

import pytest

from dark_video_generator.config import ElevenLabsConfig
from dark_video_generator.models import PromptPack
from dark_video_generator.stages.ingest import load_pack, validate_pack
from dark_video_generator.stages.retime import (
    AUDIO_EXTENSIONS,
    discover_scene_audio,
    format_chapter_time,
    generate_retimed_srt,
    measure_scene_audios,
    retime_pack,
    retime_report_to_dict,
    retime_report_to_markdown,
    write_retime_artifacts,
)
from dark_video_generator.stages.shorts import parse_srt
from dark_video_generator.stages.word_srt import ffprobe_duration
from tests.conftest import make_pack_dict

ROOT = Path(__file__).resolve().parents[1]
EXAMPLE_PACK = ROOT / "examples" / "prompt-pack-exemplo.json"


def _make_sine_audio(path: Path, duration_sec: float) -> None:
    cmd = ["ffmpeg", "-y", "-f", "lavfi", "-i", f"sine=frequency=440:duration={duration_sec}"]
    if path.suffix == ".mp3":
        cmd += ["-c:a", "libmp3lame"]
    elif path.suffix == ".ogg":
        cmd += ["-c:a", "libvorbis"]
    cmd.append(str(path))
    subprocess.run(cmd, capture_output=True, check=True)


def _parse_ffmetadata_chapters(text: str) -> list[tuple[int, int, str]]:
    chapters: list[tuple[int, int, str]] = []
    blocks = text.split("[CHAPTER]")[1:]
    for block in blocks:
        start = int(re.search(r"^START=(\d+)$", block, re.MULTILINE).group(1))
        end = int(re.search(r"^END=(\d+)$", block, re.MULTILINE).group(1))
        title = re.search(r"^title=(.*)$", block, re.MULTILINE).group(1)
        chapters.append((start, end, title))
    return chapters


def test_format_chapter_time():
    assert format_chapter_time(0) == "00:00"
    assert format_chapter_time(32) == "00:32"
    assert format_chapter_time(682) == "11:22"
    assert format_chapter_time(3599) == "59:59"
    assert format_chapter_time(3599.9) == "1:00:00"
    assert format_chapter_time(3600) == "1:00:00"
    assert format_chapter_time(3665) == "1:01:05"


def test_discover_scene_audio_ambos_padroes_e_prioridade(tmp_path):
    assert AUDIO_EXTENSIONS == (".mp3", ".wav", ".m4a", ".ogg")
    # Cena 1: ambos os padrões existem -> narracao-cena01.* tem prioridade, mesmo em .ogg vs .mp3
    (tmp_path / "narracao_01.mp3").write_bytes(b"a")
    (tmp_path / "narracao-cena01.ogg").write_bytes(b"b")
    # Cena 2: padrão ElevenLabs narracao_02.* com prioridade .mp3 antes de .wav
    (tmp_path / "narracao_02.wav").write_bytes(b"c")
    (tmp_path / "narracao_02.mp3").write_bytes(b"d")
    # Cena 3: .m4a
    (tmp_path / "narracao-cena03.m4a").write_bytes(b"e")
    # Cena 4: ausente

    found = discover_scene_audio(str(tmp_path), 4)
    assert len(found) == 4
    assert Path(found[0]).name == "narracao-cena01.ogg"
    assert Path(found[1]).name == "narracao_02.mp3"
    assert Path(found[2]).name == "narracao-cena03.m4a"
    assert found[3] is None

    assert discover_scene_audio(str(tmp_path / "inexistente"), 2) == [None, None]


def test_measure_scene_audios_erro_honesto_quando_falta_ou_invalido(tmp_path, pack):
    # Sem nenhum áudio: lista todas as cenas ausentes sem inventar duração
    with pytest.raises(ValueError) as exc_info:
        measure_scene_audios(pack, str(tmp_path))
    msg = str(exc_info.value)
    assert "cena 1" in msg
    assert "cena 2" in msg

    # Cena 1 com arquivo corrompido (ffprobe real falha), cena 2 ausente
    (tmp_path / "narracao-cena01.mp3").write_bytes(b"nao-e-audio")
    with pytest.raises(ValueError) as exc_real:
        measure_scene_audios(pack, str(tmp_path), measure_fn=ffprobe_duration)
    msg_real = str(exc_real.value)
    assert "cena 1" in msg_real
    assert "cena 2" in msg_real

    # Duração <= 0 via measure_fn injetável
    (tmp_path / "narracao_02.mp3").write_bytes(b"fake")
    with pytest.raises(ValueError) as exc_zero:
        measure_scene_audios(pack, str(tmp_path), measure_fn=lambda _p: 0.0)
    assert "cena 1" in str(exc_zero.value)
    assert "cena 2" in str(exc_zero.value)


def test_retime_com_audios_sinteticos_ffmpeg_e_pack_exemplo(tmp_path):
    pack = load_pack(str(EXAMPLE_PACK))
    durations = [1.5, 2.0, 2.5, 1.8, 3.0, 2.2, 2.0]
    audio_dir = tmp_path / "audios"
    audio_dir.mkdir()
    for idx, dur in enumerate(durations, start=1):
        name = f"narracao-cena{idx:02d}.mp3" if idx % 2 == 1 else f"narracao_{idx:02d}.wav"
        _make_sine_audio(audio_dir / name, dur)

    out_dir = tmp_path / "retime-out"
    result = write_retime_artifacts(pack, str(audio_dir), str(out_dir))
    assert result["ok"] is True

    expected_files = {
        "prompt-pack-retimado.json",
        "narracao-retimada.srt",
        "capitulos-retimados.ffmetadata",
        "ffmpeg-plano-retimado.sh",
        "retime-report.json",
        "retime-report.md",
    }
    assert set(result["artifacts"]) == expected_files
    for path in result["artifacts"].values():
        assert Path(path).is_file()

    retimed_pack = load_pack(result["artifacts"]["prompt-pack-retimado.json"])
    assert validate_pack(retimed_pack) == []
    assert retimed_pack.compliance == pack.compliance
    assert retimed_pack.ai_disclosure is True
    assert retimed_pack.disclosure_text == pack.disclosure_text
    assert len(retimed_pack.bibliography) == len(pack.bibliography)
    assert retimed_pack.sources == pack.sources

    # Cenas contíguas batendo com a soma das durações medidas pelo ffprobe real
    probed = [ffprobe_duration(p) for p in discover_scene_audio(str(audio_dir), len(pack.scenes))]
    expected_total = round(sum(probed), 3)
    assert retimed_pack.total_seconds == pytest.approx(expected_total, abs=0.01)
    assert retimed_pack.chapters[0].start_sec == 0.0
    assert retimed_pack.chapters[0].time == "00:00"

    # ffmetadata sem sobreposição e terminando exatamente na duração medida total
    ffmeta_text = Path(result["artifacts"]["capitulos-retimados.ffmetadata"]).read_text(
        encoding="utf-8"
    )
    ffchapters = _parse_ffmetadata_chapters(ffmeta_text)
    assert len(ffchapters) == len(pack.chapters)
    assert ffchapters[0][0] == 0
    for i in range(len(ffchapters) - 1):
        assert ffchapters[i][0] <= ffchapters[i][1]
        assert ffchapters[i][1] == ffchapters[i + 1][0]
    assert ffchapters[-1][1] == int(retimed_pack.total_seconds * 1000)

    # SRT re-temporizado com 7 entradas correspondendo às 7 cenas
    srt_text = Path(result["artifacts"]["narracao-retimada.srt"]).read_text(encoding="utf-8")
    cues = parse_srt(srt_text)
    assert len(cues) == len(pack.scenes)
    assert cues[0].start_sec == pytest.approx(0.0, abs=0.01)
    assert cues[-1].end_sec == pytest.approx(retimed_pack.total_seconds, abs=0.01)

    # Pack de exemplo condensado (~15s vs 690s): todas as cenas disparam aviso >30%
    report_data = json.loads(
        Path(result["artifacts"]["retime-report.json"]).read_text(encoding="utf-8")
    )
    assert len(report_data["warnings"]) == len(pack.scenes)
    assert report_data["chapters_before"] == 15
    assert report_data["chapters_after"] == 15

    # Markdown honesto: menciona ffprobe e nunca usa a palavra "gerado"
    md_text = Path(result["artifacts"]["retime-report.md"]).read_text(encoding="utf-8")
    assert "ffprobe" in md_text
    assert "gerado" not in md_text.lower()

    # Plano ffmpeg atualizado com os 7 segmentos re-temporizados
    ffmpeg_sh = Path(result["artifacts"]["ffmpeg-plano-retimado.sh"]).read_text(encoding="utf-8")
    assert "segmento_07.mp4" in ffmpeg_sh
    assert "video_final.mp4" in ffmpeg_sh


def test_retime_pack_preserva_v21_e_duration_min_valido_entre_61_e_89s():
    data = make_pack_dict(
        version="2.1",
        style="news-explainer",
        data_cards=[{"id": "c1", "label": "Taxa", "value": 10.0}],
        chart_prompts=["Gráfico de barras"],
    )
    pack = PromptPack.from_dict(data)
    retimed, report = retime_pack(
        pack,
        [("narracao-cena01.mp3", 35.0), ("narracao-cena02.mp3", 40.0)],
    )
    # 75.0s exige duration_min == 2 para passar em ingest.validate_pack
    assert retimed.duration_min == 2
    assert validate_pack(retimed) == []
    assert retimed.style == "news-explainer"
    assert retimed.data_cards == data["data_cards"]
    assert retimed.chart_prompts == data["chart_prompts"]
    # Cena 1: 35s vs 60s (-41.7% -> aviso); Cena 2: 40s vs 60s (-33.3% -> aviso)
    assert len(report.warnings) == 2


def test_generate_retimed_srt_proporcional_multi_chunk():
    data = make_pack_dict(
        scenes=[
            {
                "start_sec": 0,
                "end_sec": 60,
                "narration": "Primeira frase bem curta. Segunda frase muito mais longa para testar divisão proporcional.",
                "visual_direction": "Mapa.",
                "broll_prompts": ["mapa"],
            },
            {
                "start_sec": 60,
                "end_sec": 120,
                "narration": "Cena dois.",
                "visual_direction": "Gráfico.",
                "broll_prompts": ["gráfico"],
            },
        ]
    )
    pack = PromptPack.from_dict(data)
    retimed, _ = retime_pack(pack, [("a1.mp3", 10.0), ("a2.mp3", 5.0)])
    cfg = ElevenLabsConfig(max_chars_per_chunk=70)
    srt = generate_retimed_srt(retimed, config=cfg)
    cues = parse_srt(srt)
    assert len(cues) == 3
    assert cues[0].start_sec == pytest.approx(0.0, abs=0.01)
    assert cues[1].end_sec == pytest.approx(10.0, abs=0.01)
    assert cues[1].end_sec - cues[1].start_sec > cues[0].end_sec - cues[0].start_sec
    assert cues[2].start_sec == pytest.approx(10.0, abs=0.01)
    assert cues[2].end_sec == pytest.approx(15.0, abs=0.01)


def test_remap_chapters_mantem_ordem_monotonica_e_limites():
    data = make_pack_dict(
        chapters=[
            {"time": "00:05", "title": "Início deslocado", "start_sec": 5},
            {"time": "01:30", "title": "Capítulo invertido", "start_sec": 90},
            {"time": "01:00", "title": "Capítulo anterior invertido", "start_sec": 60},
            {"time": "02:30", "title": "Capítulo além do fim", "start_sec": 150},
        ]
    )
    pack = PromptPack.from_dict(data)
    retimed, _ = retime_pack(pack, [("a1.mp3", 2.0), ("a2.mp3", 2.0)])
    starts = [c.start_sec for c in retimed.chapters]
    assert starts[0] == 0.0
    assert retimed.chapters[0].time == "00:00"
    assert starts == sorted(starts)
    assert all(0.0 <= s <= retimed.total_seconds for s in starts)
    assert validate_pack(retimed) == []


def test_pad_sec_valido_e_invalido(tmp_path, pack):
    audio_dir = tmp_path / "audios"
    audio_dir.mkdir()
    _make_sine_audio(audio_dir / "narracao-cena01.mp3", 2.0)
    _make_sine_audio(audio_dir / "narracao-cena02.mp3", 3.0)

    measured = measure_scene_audios(pack, str(audio_dir))
    retimed, report = retime_pack(pack, measured, pad_sec=0.5)
    assert validate_pack(retimed) == []
    assert report.pad_sec == 0.5
    assert report.measured_total_sec == pytest.approx(sum(d for _, d in measured), abs=0.01)
    assert retimed.total_seconds == pytest.approx(report.measured_total_sec + 1.0, abs=0.01)
    assert retimed.scenes[0].duration_sec == pytest.approx(measured[0][1] + 0.5, abs=0.01)
    assert retimed.scenes[1].start_sec == retimed.scenes[0].end_sec

    report_dict = retime_report_to_dict(report)
    assert report_dict["retimed_total_sec"] == pytest.approx(retimed.total_seconds, abs=0.01)
    assert "ffprobe" in retime_report_to_markdown(report)

    # Limites válidos: 0.0 e 5.0
    retimed_max, _ = retime_pack(pack, measured, pad_sec=5.0)
    assert retimed_max.total_seconds == pytest.approx(report.measured_total_sec + 10.0, abs=0.01)

    # Inválidos
    with pytest.raises(ValueError, match="pad_sec inválido"):
        retime_pack(pack, measured, pad_sec=-0.1)
    with pytest.raises(ValueError, match="pad_sec inválido"):
        retime_pack(pack, measured, pad_sec=5.1)
    with pytest.raises(ValueError, match="quantidade de áudios"):
        retime_pack(pack, measured[:1], pad_sec=0.0)
