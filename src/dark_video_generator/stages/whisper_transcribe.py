"""Estágio — transcrição local com timestamps por palavra (Whisper).

Conceito 3 do estudo @hollyfield.ia. O motor é o ``faster-whisper``
(opcional — ver ``docs/PROVIDERS-LOCAIS.md`` §3). Sem ele instalado,
nada é fingido: ``transcribe_audio`` levanta ``RuntimeError`` com o
comando exato de instalação. A saída alimenta o SRT por palavra
(``word_srt.py``): os tempos medidos substituem a divisão proporcional;
o texto do SRT continua sendo o do roteiro, nunca o transcrito.
Ver ``specs/WHISPER.md``.
"""

from __future__ import annotations

import json
import os
from dataclasses import dataclass, field

from dark_video_generator.stages.narration import format_srt_timestamp
from dark_video_generator.stages.word_srt import (
    WordTiming,
    align_measured_to_script,
    build_word_srt,
    transcribe_word_timings,
    word_srt_note,
)

NL = chr(10)

FASTER_WHISPER_INSTALL = (
    "faster-whisper não instalado — transcrição local indisponível. "
    "Instale com: pip install faster-whisper \"av==13.1.0\" "
    "(ver docs/PROVIDERS-LOCAIS.md §3; o pin do av é de 2026-12-04). "
    "Sem ele, nenhuma transcrição é produzida — nada aqui finge transcrever."
)


@dataclass
class TranscriptSegment:
    index: int
    start_sec: float
    end_sec: float
    text: str
    words: list[WordTiming] = field(default_factory=list)


@dataclass
class Transcription:
    audio: str
    language: str
    model: str
    measured: bool  # True só quando os tempos vieram do faster-whisper
    source: str  # "faster-whisper" | "stub"
    segments: list[TranscriptSegment] = field(default_factory=list)


def check_faster_whisper() -> bool:
    """True quando o faster-whisper está importável neste ambiente."""
    try:
        import faster_whisper  # noqa: F401
    except ImportError:
        return False
    return True


def _words_to_segments(words: list[WordTiming], gap_sec: float = 0.8) -> list[TranscriptSegment]:
    """Agrupa palavras medidas em segmentos (nova frase após pausa > gap)."""
    segments: list[TranscriptSegment] = []
    current: list[WordTiming] = []
    for word in words:
        if current and word.start_sec - current[-1].end_sec > gap_sec:
            segments.append(_finish_segment(len(segments), current))
            current = []
        current.append(word)
    if current:
        segments.append(_finish_segment(len(segments), current))
    return segments


def _finish_segment(index: int, words: list[WordTiming]) -> TranscriptSegment:
    text = " ".join(w.word for w in words)
    return TranscriptSegment(
        index=index,
        start_sec=words[0].start_sec,
        end_sec=words[-1].end_sec,
        text=text,
        words=list(words),
    )


def transcribe_audio(
    audio_path: str,
    model: str = "tiny",
    language: str = "pt",
    transcriber=None,
) -> Transcription:
    """Transcreve o áudio com timestamps por palavra.

    ``transcriber`` é um callable injetável (testes/smoke) que recebe
    o caminho do áudio e devolve uma lista de segmentos
    (``{start_sec, end_sec, text, words: [{word, start_sec, end_sec}]}``).
    Resultado de stub é marcado ``source="stub"`` e ``measured=False``.
    Sem ``transcriber`` e sem faster-whisper instalado, levanta
    ``RuntimeError`` com o comando de instalação — nunca finge.
    """
    if not os.path.exists(audio_path):
        raise FileNotFoundError(f"áudio não encontrado: {audio_path}")
    if transcriber is not None:
        segments = [_segment_from_dict(i, s) for i, s in enumerate(transcriber(audio_path))]
        return Transcription(
            audio=audio_path, language=language, model="stub",
            measured=False, source="stub", segments=segments,
        )
    if not check_faster_whisper():
        raise RuntimeError(FASTER_WHISPER_INSTALL)
    words = transcribe_word_timings(audio_path, model=model, language=language)
    return Transcription(
        audio=audio_path, language=language, model=model,
        measured=True, source="faster-whisper",
        segments=_words_to_segments(words),
    )


def _segment_from_dict(index: int, data: dict) -> TranscriptSegment:
    words = [
        WordTiming(word=str(w.get("word", "")), start_sec=float(w.get("start_sec", 0)),
                   end_sec=float(w.get("end_sec", 0)), measured=False)
        for w in data.get("words", [])
    ]
    return TranscriptSegment(
        index=index,
        start_sec=float(data.get("start_sec", words[0].start_sec if words else 0)),
        end_sec=float(data.get("end_sec", words[-1].end_sec if words else 0)),
        text=str(data.get("text", " ".join(w.word for w in words))),
        words=words,
    )


def transcription_to_dict(transcription: Transcription) -> dict:
    """Serialização JSON da transcrição."""
    return {
        "audio": transcription.audio,
        "language": transcription.language,
        "model": transcription.model,
        "measured": transcription.measured,
        "source": transcription.source,
        "segments": [
            {
                "index": s.index,
                "start_sec": s.start_sec,
                "end_sec": s.end_sec,
                "text": s.text,
                "words": [
                    {"word": w.word, "start_sec": w.start_sec, "end_sec": w.end_sec}
                    for w in s.words
                ],
            }
            for s in transcription.segments
        ],
    }


def transcription_from_dict(data: dict) -> Transcription:
    """Reconstrói a transcrição a partir do JSON."""
    return Transcription(
        audio=str(data.get("audio", "")),
        language=str(data.get("language", "pt")),
        model=str(data.get("model", "")),
        measured=bool(data.get("measured", False)),
        source=str(data.get("source", "")),
        segments=[_segment_from_dict(int(s.get("index", i)), s)
                  for i, s in enumerate(data.get("segments", []))],
    )


def transcription_to_srt(transcription: Transcription) -> str:
    """SRT por segmento (frases) a partir da transcrição."""
    blocks: list[str] = []
    for segment in transcription.segments:
        blocks.append(NL.join([
            str(segment.index + 1),
            f"{format_srt_timestamp(segment.start_sec)} --> {format_srt_timestamp(segment.end_sec)}",
            segment.text,
            "",
        ]))
    return NL.join(blocks)


def transcription_to_word_srt(transcription: Transcription, script_text: str = "") -> tuple[str, bool]:
    """SRT por palavra a partir da transcrição.

    Sem ``script_text``, usa as palavras transcritas. Com roteiro,
    alinha os tempos medidos ao texto do roteiro (o texto do SRT é o
    do roteiro — ver ``word_srt.py``). Devolve (srt, algum_medido).
    """
    words: list[WordTiming] = []
    for segment in transcription.segments:
        words.extend(segment.words)
    if script_text.strip():
        words = align_measured_to_script(script_text, words, 0.0)
    return build_word_srt(words)


def write_transcription_files(
    transcription: Transcription, out_dir: str, script_text: str = ""
) -> dict:
    """Escreve transcricao.json, .srt e (com roteiro) o SRT por palavra + nota."""
    os.makedirs(out_dir, exist_ok=True)
    paths = {}
    json_path = os.path.join(out_dir, "transcricao.json")
    with open(json_path, "w", encoding="utf-8") as f:
        f.write(json.dumps(transcription_to_dict(transcription), indent=2, ensure_ascii=False))
    paths["json"] = json_path
    srt_path = os.path.join(out_dir, "transcricao.srt")
    with open(srt_path, "w", encoding="utf-8") as f:
        f.write(transcription_to_srt(transcription))
    paths["srt"] = srt_path
    if script_text.strip():
        srt, any_measured = transcription_to_word_srt(transcription, script_text)
        word_path = os.path.join(out_dir, "transcricao-palavras.srt")
        with open(word_path, "w", encoding="utf-8") as f:
            f.write(srt)
        paths["word_srt"] = word_path
        note_path = word_path + ".NOTA.md"
        with open(note_path, "w", encoding="utf-8") as f:
            f.write(word_srt_note(
                measured=any_measured and transcription.measured,
                audio_path=transcription.audio, model=transcription.model,
            ))
        paths["word_srt_note"] = note_path
    return paths
