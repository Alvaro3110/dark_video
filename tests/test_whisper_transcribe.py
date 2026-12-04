"""Testes da transcrição local (Whisper) — v0.3.0."""

from __future__ import annotations

import json

import pytest

from dark_video_generator.stages.whisper_transcribe import (
    Transcription,
    check_faster_whisper,
    transcribe_audio,
    transcription_from_dict,
    transcription_to_dict,
    transcription_to_srt,
    transcription_to_word_srt,
    write_transcription_files,
)


def _stub_transcriber(_audio_path: str):
    return [
        {"start_sec": 0.0, "end_sec": 1.8, "text": "O cavalo galopa",
         "words": [{"word": "O", "start_sec": 0.0, "end_sec": 0.2},
                   {"word": "cavalo", "start_sec": 0.2, "end_sec": 1.0},
                   {"word": "galopa", "start_sec": 1.0, "end_sec": 1.8}]},
        {"start_sec": 2.5, "end_sec": 3.6, "text": "na fazenda",
         "words": [{"word": "na", "start_sec": 2.5, "end_sec": 2.9},
                   {"word": "fazenda", "start_sec": 2.9, "end_sec": 3.6}]},
    ]


def test_stub_marcado_como_nao_medido(tmp_path):
    audio = tmp_path / "fala.mp3"
    audio.write_bytes(b"fake")
    result = transcribe_audio(str(audio), transcriber=_stub_transcriber)
    assert isinstance(result, Transcription)
    assert result.measured is False
    assert result.source == "stub"
    assert len(result.segments) == 2
    assert result.segments[0].text == "O cavalo galopa"
    assert result.segments[1].words[1].word == "fazenda"


def test_sem_faster_whisper_erro_honesto_com_comando(tmp_path):
    audio = tmp_path / "fala.mp3"
    audio.write_bytes(b"fake")
    if check_faster_whisper():
        pytest.skip("faster-whisper instalado — o erro honesto não se aplica aqui")
    with pytest.raises(RuntimeError, match="pip install faster-whisper"):
        transcribe_audio(str(audio))


def test_audio_inexistente_e_file_not_found():
    with pytest.raises(FileNotFoundError):
        transcribe_audio("/tmp/nao-existe-audio.mp3", transcriber=_stub_transcriber)


def test_srt_por_segmento_tem_tempos_e_texto(tmp_path):
    audio = tmp_path / "fala.mp3"
    audio.write_bytes(b"fake")
    result = transcribe_audio(str(audio), transcriber=_stub_transcriber)
    srt = transcription_to_srt(result)
    assert "00:00:00,000 --> 00:00:01,800" in srt
    assert "O cavalo galopa" in srt
    assert "00:00:02,500 --> 00:00:03,600" in srt


def test_word_srt_com_roteiro_usa_texto_do_roteiro(tmp_path):
    audio = tmp_path / "fala.mp3"
    audio.write_bytes(b"fake")
    result = transcribe_audio(str(audio), transcriber=_stub_transcriber)
    srt, any_measured = transcription_to_word_srt(result, "O cavalo galopa na fazenda")
    text_lines = [line for line in srt.splitlines()
                  if line and not line[0].isdigit() and "-->" not in line]
    assert " ".join(text_lines) == "O cavalo galopa na fazenda"
    assert any_measured is False  # stub nunca é medido


def test_round_trip_json_preserva_segmentos(tmp_path):
    audio = tmp_path / "fala.mp3"
    audio.write_bytes(b"fake")
    result = transcribe_audio(str(audio), transcriber=_stub_transcriber)
    back = transcription_from_dict(transcription_to_dict(result))
    assert back.segments[0].text == "O cavalo galopa"
    assert back.measured is False
    assert json.dumps(transcription_to_dict(result), ensure_ascii=False)


def test_write_files_registra_origem_stub(tmp_path):
    audio = tmp_path / "fala.mp3"
    audio.write_bytes(b"fake")
    result = transcribe_audio(str(audio), transcriber=_stub_transcriber)
    paths = write_transcription_files(result, str(tmp_path / "out"), "O cavalo galopa na fazenda")
    assert (tmp_path / "out" / "transcricao.json").exists()
    assert (tmp_path / "out" / "transcricao.srt").exists()
    assert (tmp_path / "out" / "transcricao-palavras.srt").exists()
    note = (tmp_path / "out" / "transcricao-palavras.srt.NOTA.md").read_text(encoding="utf-8")
    assert "ESTIMADO" in note
    assert "MEDIDO" not in note.split("ESTIMADO")[0]  # nunca apresentado como medido
