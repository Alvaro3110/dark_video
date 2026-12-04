"""Testes do SRT por palavra (v0.2.0, specs/RENDER.md §5)."""

from __future__ import annotations

from dark_video_generator.stages.word_srt import (
    align_measured_to_script,
    build_word_srt,
    estimate_word_timings,
    group_words_into_cues,
    word_srt_note,
)


def test_estimativa_proporcional_soma_a_duracao_do_segmento():
    words = estimate_word_timings("O cavalo galopa pelo campo verde.", 10.0, 6.0)
    assert len(words) == 6
    assert words[0].start_sec == 10.0
    assert abs(words[-1].end_sec - 16.0) < 0.001
    assert all(not w.measured for w in words)
    # Palavra maior recebe mais tempo que palavra curta.
    assert words[1].end_sec - words[1].start_sec > words[0].end_sec - words[0].start_sec


def test_estimativa_com_texto_vazio_ou_duracao_zero():
    assert estimate_word_timings("", 0.0, 5.0) == []
    assert estimate_word_timings("Olá mundo", 0.0, 0.0) == []


def test_srt_agrupa_palavras_em_cues_e_ordena_tempos():
    words = estimate_word_timings(" ".join(["palavra"] * 20), 0.0, 10.0)
    srt, measured = build_word_srt(words)
    assert measured is False
    assert "00:00:00,000 --> 00:00:02,500" in srt
    cues = group_words_into_cues(words)
    assert all(len(c) <= 6 for c in cues)
    assert all(c[-1].end_sec - c[0].start_sec <= 2.5 + 0.001 for c in cues)


def test_alinhamento_usa_texto_do_roteiro_e_tempos_medidos():
    from dark_video_generator.stages.word_srt import WordTiming

    measured = [
        WordTiming(word="estava", start_sec=0.0, end_sec=0.2, measured=True),
        WordTiming(word="a", start_sec=0.2, end_sec=0.4, measured=True),
        WordTiming(word="Logalop", start_sec=0.4, end_sec=0.7, measured=True),
    ]
    aligned = align_measured_to_script("O cavalo galopa", measured, 5.0)
    assert [w.word for w in aligned] == ["O", "cavalo", "galopa"]
    assert aligned[0].start_sec == 5.0
    assert aligned[0].measured is True
    assert aligned[2].end_sec == 5.7


def test_alinhamento_preenche_faltas_como_estimado():
    from dark_video_generator.stages.word_srt import WordTiming

    measured = [WordTiming(word="O", start_sec=0.0, end_sec=0.3, measured=True)]
    aligned = align_measured_to_script("O cavalo galopa", measured, 0.0)
    assert len(aligned) == 3
    assert aligned[0].measured is True
    assert aligned[1].measured is False  # preenchido por estimativa, marcado


def test_nota_estimada_nunca_diz_que_foi_medida():
    note = word_srt_note(measured=False)
    assert "ESTIMADO" in note
    assert "NÃO foram medidos" in note
    note_measured = word_srt_note(measured=True, audio_path="a.mp3", model="tiny")
    assert "MEDIDO" in note_measured
    assert "faster-whisper" in note_measured


def test_transcrever_sem_faster_whisper_da_erro_honesto(tmp_path):
    """Sem faster-whisper instalado, o erro diz como instalar — nunca finge medir."""
    import subprocess

    import pytest

    from dark_video_generator.stages.word_srt import transcribe_word_timings

    audio = tmp_path / "narr.mp3"
    subprocess.run(
        ["ffmpeg", "-y", "-f", "lavfi", "-i", "sine=frequency=440:duration=1",
         "-c:a", "libmp3lame", str(audio)],
        capture_output=True, check=True,
    )
    with pytest.raises(RuntimeError, match="faster-whisper não instalado"):
        transcribe_word_timings(str(audio))
