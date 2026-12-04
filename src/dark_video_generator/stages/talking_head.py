"""Estágio — talking-head: polimento de gravação falando para a câmera.

Conceito 6 do estudo @hollyfield.ia (padrão Ghost Editor). Remove
silêncios longos (só dentro de silêncio detectado — nunca corta
palavra), queima legendas e aplica um pulso de zoom sutil. Sem
``--approve``, só o plano (V09). Ver ``specs/TALKING_HEAD.md``.
"""

from __future__ import annotations

import json
import os
import re
import subprocess
from dataclasses import dataclass

from dark_video_generator.stages.assembly import check_ffmpeg
from dark_video_generator.stages.word_srt import ffprobe_duration

NL = chr(10)
DEFAULT_NOISE_DB = -40.0
DEFAULT_MIN_SILENCE = 0.5
MIN_CUT_SEC = 0.8
KEEP_BREATH_SEC = 0.25
SUBTITLE_STYLE = "FontName=DejaVu Sans,FontSize=12,PrimaryColour=&HFFFFFF,OutlineColour=&H80000000,BorderStyle=1,Outline=1,MarginV=40"


@dataclass
class Silence:
    start_sec: float
    end_sec: float

    @property
    def duration_sec(self) -> float:
        return self.end_sec - self.start_sec


def detect_silences(
    video_path: str, noise_db: float = DEFAULT_NOISE_DB, min_duration: float = DEFAULT_MIN_SILENCE
) -> list[Silence]:
    """Silêncios do áudio via ``ffmpeg silencedetect`` (lista de intervalos)."""
    if not os.path.exists(video_path):
        raise FileNotFoundError(f"vídeo não encontrado: {video_path}")
    result = subprocess.run(
        ["ffmpeg", "-v", "info", "-i", video_path,
         "-af", f"silencedetect=noise={noise_db}dB:d={min_duration}",
         "-f", "null", "-"],
        capture_output=True, text=True, timeout=300,
    )
    stderr = result.stderr or ""
    if "silence_start" not in stderr and "Audio:" not in stderr:
        raise RuntimeError(f"ffmpeg não conseguiu ler o áudio de {video_path}")
    silences: list[Silence] = []
    starts = [float(m) for m in re.findall(r"silence_start:\s*([0-9.]+)", stderr)]
    ends = [float(m) for m in re.findall(r"silence_end:\s*([0-9.]+)", stderr)]
    for start, end in zip(starts, ends):
        if end > start:
            silences.append(Silence(start_sec=start, end_sec=end))
    return silences


def plan_silence_cuts(
    silences: list[Silence], total_sec: float,
    min_cut: float = MIN_CUT_SEC, keep_sec: float = KEEP_BREATH_SEC,
) -> list[tuple[float, float]]:
    """Intervalos a remover: silêncio ≥ min_cut vira respiro de keep_sec.

    Silêncio no início ou no fim é removido por inteiro; no meio, os
    últimos ``keep_sec`` são preservados (respiro antes da próxima fala).
    """
    cuts: list[tuple[float, float]] = []
    for silence in silences:
        if silence.duration_sec < min_cut:
            continue
        if silence.start_sec <= 0.01:
            cuts.append((0.0, silence.end_sec))
        elif silence.end_sec >= total_sec - 0.01:
            cuts.append((silence.start_sec, total_sec))
        else:
            cuts.append((silence.start_sec, max(silence.start_sec, silence.end_sec - keep_sec)))
    return cuts


def segments_to_keep(total_sec: float, cuts: list[tuple[float, float]]) -> list[tuple[float, float]]:
    """Intervalos que ficam no vídeo (complemento dos cortes)."""
    kept: list[tuple[float, float]] = []
    cursor = 0.0
    for start, end in sorted(cuts):
        if start > cursor:
            kept.append((cursor, start))
        cursor = max(cursor, end)
    if cursor < total_sec:
        kept.append((cursor, total_sec))
    return [(s, e) for s, e in kept if e - s > 0.05]


def zoom_pulse_filter(width: int, height: int, fps: int = 30) -> str:
    """Pulso de zoom sutil: zoom oscila 1,00–1,05 num ciclo de 4 s."""
    return (
        f"zoompan=z='1+0.05*(0.5-0.5*cos(2*PI*on/{fps * 4}))'"
        f":d=1:s={width}x{height}:fps={fps}"
    )


def talking_head_plan(video_path: str, srt_text: str = "", aspect: str = "9:16") -> dict:
    """Plano de polimento: silêncios, cortes, durações antes/depois."""
    if aspect not in ("9:16", "16:9"):
        raise ValueError(f"aspecto inválido: '{aspect}' (válidos: 9:16, 16:9)")
    total = ffprobe_duration(video_path)
    probe = subprocess.run(
        ["ffprobe", "-v", "error", "-select_streams", "a",
         "-show_entries", "stream=codec_type", "-of", "csv=p=0", video_path],
        capture_output=True, text=True, timeout=30,
    )
    if "audio" not in (probe.stdout or ""):
        raise ValueError(f"vídeo sem faixa de áudio: {video_path} — não há o que polir")
    silences = detect_silences(video_path)
    cuts = plan_silence_cuts(silences, total)
    kept = segments_to_keep(total, cuts)
    removed = round(sum(e - s for s, e in cuts), 2)
    return {
        "video": video_path,
        "aspect": aspect,
        "duration_before_sec": round(total, 2),
        "duration_after_sec": round(total - removed, 2),
        "removed_sec": removed,
        "silences_detected": len(silences),
        "cuts": [{"start_sec": round(s, 2), "end_sec": round(e, 2)} for s, e in cuts],
        "segments_kept": len(kept),
        "has_srt": bool(srt_text.strip()),
    }


def talking_head_ffmpeg_cmd(
    video_path: str, srt_path: str | None, out_path: str,
    cuts: list[tuple[float, float]], total_sec: float, aspect: str = "9:16",
) -> list[str]:
    """Comando ffmpeg do polimento (trim + concat + crop + zoom + legendas)."""
    kept = segments_to_keep(total_sec, cuts)
    if not kept:
        raise ValueError("nenhum segmento restante após remover os silêncios")
    width, height = (1080, 1920) if aspect == "9:16" else (1280, 720)
    v_parts, a_parts = [], []
    for i, (start, end) in enumerate(kept):
        v_parts.append(f"[0:v]trim=start={start:.3f}:end={end:.3f},setpts=PTS-STARTPTS[v{i}]")
        a_parts.append(f"[0:a]atrim=start={start:.3f}:end={end:.3f},asetpts=PTS-STARTPTS[a{i}]")
    v_labels = "".join(f"[v{i}]" for i in range(len(kept)))
    a_labels = "".join(f"[a{i}]" for i in range(len(kept)))
    if aspect == "9:16":
        resize = "crop=ih*9/16:ih,scale=1080:1920"
    else:
        resize = "scale=1280:720"
    subs = ""
    if srt_path:
        escaped = srt_path.replace("\\", "\\\\").replace(":", "\\:").replace("'", "\\'")
        subs = f",subtitles='{escaped}':force_style='{SUBTITLE_STYLE}'"
    filt = (
        ";".join(v_parts + a_parts)
        + f";{v_labels}concat=n={len(kept)}:v=1:a=0,{resize},{zoom_pulse_filter(width, height)}"
        + subs + "[v]"
        + f";{a_labels}concat=n={len(kept)}:v=0:a=1,loudnorm=I=-14:TP=-1:LRA=11[a]"
    )
    return [
        "ffmpeg", "-y", "-v", "error", "-i", video_path,
        "-filter_complex", filt,
        "-map", "[v]", "-map", "[a]",
        "-c:v", "libx264", "-pix_fmt", "yuv420p",
        "-c:a", "aac", "-b:a", "128k",
        "-movflags", "+faststart", out_path,
    ]


def talking_head_plan_to_markdown(plan: dict) -> str:
    lines = [
        "# Plano talking-head",
        "",
        f"- Vídeo: {plan['video']} · aspecto: {plan['aspect']}",
        f"- Duração: {plan['duration_before_sec']}s → {plan['duration_after_sec']}s "
        f"({plan['removed_sec']}s de silêncio removidos)",
        f"- Silêncios detectados: {plan['silences_detected']} · cortes: {len(plan['cuts'])} "
        f"· segmentos mantidos: {plan['segments_kept']}",
        f"- Legendas: {'sim (SRT queimado)' if plan['has_srt'] else 'não'} · zoom: pulso sutil 1,00–1,05",
        "- Plano (dry-run): nenhum MP4 foi produzido.",
        "",
    ]
    for cut in plan["cuts"]:
        lines.append(f"- Remover {cut['start_sec']}s–{cut['end_sec']}s (silêncio)")
    return NL.join(lines)


def render_talking_head(
    video_path: str, srt_text: str, out_dir: str, aspect: str = "9:16"
) -> dict:
    """Executa o polimento com ffmpeg; devolve o relatório medido."""
    found, version = check_ffmpeg()
    if not found:
        raise RuntimeError("ffmpeg não encontrado — instale o ffmpeg para polir o talking-head")
    plan = talking_head_plan(video_path, srt_text, aspect)
    total = plan["duration_before_sec"]
    cuts = [(c["start_sec"], c["end_sec"]) for c in plan["cuts"]]
    os.makedirs(out_dir, exist_ok=True)
    srt_path = None
    if srt_text.strip():
        srt_path = os.path.join(out_dir, "talking-head.srt")
        with open(srt_path, "w", encoding="utf-8") as f:
            f.write(srt_text)
    out_path = os.path.join(out_dir, "talking-head.mp4")
    result = subprocess.run(
        talking_head_ffmpeg_cmd(video_path, srt_path, out_path, cuts, total, aspect),
        capture_output=True, text=True, timeout=600,
    )
    if result.returncode != 0:
        raise RuntimeError(f"ffmpeg falhou no talking-head: {(result.stderr or '').strip()[-300:]}")
    measured = ffprobe_duration(out_path)
    return {**plan, "output": out_path, "measured_sec": round(measured, 2),
            "ffmpeg": version, "ok": True}
