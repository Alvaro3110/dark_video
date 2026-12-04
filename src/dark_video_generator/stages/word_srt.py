"""Estágio — SRT por palavra (word-level).

A partir dos tempos reais da narração: com ``faster-whisper`` instalado
(dependência opcional — ver ``docs/PROVIDERS-LOCAIS.md`` §3), os tempos
por palavra são **medidos** por transcrição local; sem ele, a divisão é
**proporcional por palavra** (duração do segmento dividida pelo tamanho
das palavras) e o resultado é marcado como **estimado**, nunca como
medido. O texto do SRT é sempre o do roteiro — nunca o texto transcrito
(o modelo `tiny` erra palavras em pt-BR; os tempos é que são usados).
Ver ``specs/RENDER.md`` §5.
"""

from __future__ import annotations

import os
import subprocess
from dataclasses import dataclass

from dark_video_generator.stages.narration import format_srt_timestamp

NL = chr(10)
MAX_WORDS_PER_CUE = 6
MAX_CUE_SEC = 2.5


@dataclass
class WordTiming:
    word: str
    start_sec: float
    end_sec: float
    measured: bool  # True = transcrito (faster-whisper); False = estimado (proporcional)


def ffprobe_duration(path: str) -> float:
    """Duração em segundos via ffprobe; levanta RuntimeError se falhar."""
    result = subprocess.run(
        ["ffprobe", "-v", "error", "-show_entries", "format=duration",
         "-of", "csv=p=0", path],
        capture_output=True, text=True, timeout=30,
    )
    if result.returncode != 0:
        raise RuntimeError(f"ffprobe não conseguiu medir a duração de {path}")
    try:
        return float((result.stdout or "").strip())
    except ValueError as exc:
        raise RuntimeError(f"ffprobe devolveu duração inválida para {path}") from exc


def estimate_word_timings(text: str, start_sec: float, duration_sec: float) -> list[WordTiming]:
    """Divisão proporcional por palavra: cada palavra recebe tempo
    proporcional ao seu tamanho (letras + 1). Tempos ESTIMADOS."""
    words = text.split()
    if not words or duration_sec <= 0:
        return []
    weights = [len(w) + 1 for w in words]
    total = sum(weights)
    timings: list[WordTiming] = []
    cursor = start_sec
    for word, weight in zip(words, weights):
        span = duration_sec * weight / total
        timings.append(WordTiming(word=word, start_sec=cursor, end_sec=cursor + span, measured=False))
        cursor += span
    if timings:
        timings[-1].end_sec = start_sec + duration_sec
    return timings


def transcribe_word_timings(
    audio_path: str,
    model: str = "tiny",
    language: str = "pt",
) -> list[WordTiming]:
    """Tempos por palavra medidos com faster-whisper (lazy import).

    Levanta RuntimeError com as instruções de instalação quando o
    pacote não está instalado (ver docs/PROVIDERS-LOCAIS.md §3 — é
    preciso fixar ``av==13.1.0`` em 2026-12-04).
    """
    if not os.path.exists(audio_path):
        raise FileNotFoundError(f"áudio não encontrado: {audio_path}")
    try:
        from faster_whisper import WhisperModel
    except ImportError as exc:
        raise RuntimeError(
            "faster-whisper não instalado — SRT medido indisponível. "
            "Instale com: pip install faster-whisper \"av==13.1.0\" "
            "(ver docs/PROVIDERS-LOCAIS.md §3). Sem ele, use a divisão "
            "proporcional (estimada), nunca apresentada como medida."
        ) from exc
    whisper = WhisperModel(model, device="cpu", compute_type="int8")
    segments, _info = whisper.transcribe(audio_path, language=language, word_timestamps=True)
    timings: list[WordTiming] = []
    for segment in segments:
        for word in segment.words or []:
            text = (word.word or "").strip()
            if not text:
                continue
            timings.append(
                WordTiming(word=text, start_sec=float(word.start), end_sec=float(word.end), measured=True)
            )
    return timings


def align_measured_to_script(
    script_text: str,
    measured: list[WordTiming],
    start_sec: float,
) -> list[WordTiming]:
    """Alinha os tempos medidos ao texto do roteiro, palavra a palavra.

    O texto do SRT é o do roteiro (o transcrito pode errar palavras);
    os tempos são os medidos, na ordem. Quando há mais palavras
    medidas que no roteiro (ou menos), as sobras são descartadas e as
    faltas são preenchidas por estimativa proporcional no fim.
    """
    script_words = script_text.split()
    aligned: list[WordTiming] = []
    for i, word in enumerate(script_words):
        if i < len(measured):
            aligned.append(
                WordTiming(word=word, start_sec=start_sec + measured[i].start_sec,
                           end_sec=start_sec + measured[i].end_sec,
                           measured=measured[i].measured)
            )
    if len(script_words) > len(measured) and aligned:
        last_end = aligned[-1].end_sec
        remaining = script_words[len(aligned):]
        span = 0.35  # ~350 ms por palavra faltante (estimativa, marcada)
        cursor = last_end
        for word in remaining:
            aligned.append(WordTiming(word=word, start_sec=cursor, end_sec=cursor + span, measured=False))
            cursor += span
    return aligned


def group_words_into_cues(words: list[WordTiming]) -> list[list[WordTiming]]:
    """Agrupa palavras em cues de SRT (máx. 6 palavras ou 2,5 s por cue)."""
    cues: list[list[WordTiming]] = []
    current: list[WordTiming] = []
    for word in words:
        if current and (
            len(current) >= MAX_WORDS_PER_CUE
            or word.end_sec - current[0].start_sec > MAX_CUE_SEC
        ):
            cues.append(current)
            current = []
        current.append(word)
    if current:
        cues.append(current)
    return cues


def build_word_srt(words: list[WordTiming]) -> tuple[str, bool]:
    """SRT por palavra a partir dos timings. Devolve (srt, algum_medido).

    O SRT em si não carrega o flag medido/estimado — quem chama registra
    a origem no relatório/nota que acompanha o arquivo (ver CLI word-srt).
    """
    blocks: list[str] = []
    for index, cue in enumerate(group_words_into_cues(words)):
        start = format_srt_timestamp(cue[0].start_sec)
        end = format_srt_timestamp(cue[-1].end_sec)
        text = " ".join(w.word for w in cue)
        blocks.append(NL.join([str(index + 1), f"{start} --> {end}", text, ""]))
    any_measured = any(w.measured for w in words)
    return NL.join(blocks), any_measured


def word_srt_note(measured: bool, audio_path: str = "", model: str = "") -> str:
    """Nota que acompanha o SRT por palavra — registra a origem dos tempos."""
    if measured:
        return (
            "# SRT por palavra — MEDIDO\n\n"
            f"Tempos por palavra medidos por transcrição local (faster-whisper, modelo {model or 'tiny'}) "
            f"do áudio {audio_path or '(não informado)'}. O texto é o do roteiro; "
            "os tempos são os medidos. (V07)\n"
        )
    return (
        "# SRT por palavra — ESTIMADO\n\n"
        "Tempos por palavra ESTIMADOS por divisão proporcional (duração do segmento "
        "dividida pelo tamanho das palavras). NÃO foram medidos por transcrição. "
        "Para o SRT final, rode `word-srt` com o áudio real e o faster-whisper "
        "instalado (ver docs/PROVIDERS-LOCAIS.md §3). Nunca apresente este SRT como medido.\n"
    )
