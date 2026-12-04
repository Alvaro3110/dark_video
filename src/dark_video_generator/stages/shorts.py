"""Estágio — Shorts: vídeo longo vira Shorts verticais 9:16.

Conceito 5 do estudo @hollyfield.ia. Os capítulos do prompt pack
viram os cortes (1 capítulo = 1 Short; capítulo longo é dividido no
fim de frase mais próximo do limite, usando os tempos do SRT — nunca
no meio de uma palavra). Sem ``--approve``, só o plano (V09).
Ver ``specs/SHORTS.md``.
"""

from __future__ import annotations

import json
import os
import re
import subprocess
from dataclasses import dataclass, field

from dark_video_generator.models import PromptPack
from dark_video_generator.stages.assembly import check_ffmpeg
from dark_video_generator.stages.narration import format_srt_timestamp
from dark_video_generator.stages.word_srt import ffprobe_duration

NL = chr(10)
DEFAULT_MAX_SEC = 60
MIN_MAX_SEC = 15
MAX_MAX_SEC = 90
SUBTITLE_STYLE = "FontName=DejaVu Sans,FontSize=12,PrimaryColour=&HFFFFFF,OutlineColour=&H80000000,BorderStyle=1,Outline=1,MarginV=40"


@dataclass
class ShortCut:
    index: int
    chapter: str
    title: str
    start_sec: float
    end_sec: float
    duration_sec: float
    hook: str
    split_mid_sentence: bool = False


@dataclass
class SrtCue:
    start_sec: float
    end_sec: float
    text: str


def parse_srt_timestamp(text: str) -> float:
    """'HH:MM:SS,mmm' -> segundos (inverso de format_srt_timestamp)."""
    match = re.match(r"(\d+):(\d+):(\d+)[,.](\d+)", text.strip())
    if not match:
        raise ValueError(f"timestamp SRT inválido: '{text}'")
    hours, minutes, seconds, millis = (int(g) for g in match.groups())
    return hours * 3600 + minutes * 60 + seconds + millis / 1000.0


def parse_srt(text: str) -> list[SrtCue]:
    """SRT -> lista de cues (ordem do arquivo). Blocos mal formados são ignorados."""
    cues: list[SrtCue] = []
    for block in text.split(NL + NL):
        lines = [line.strip() for line in block.strip().splitlines() if line.strip()]
        if len(lines) < 3 or "-->" not in lines[1]:
            continue
        try:
            start_txt, end_txt = [part.strip() for part in lines[1].split("-->")]
            cues.append(SrtCue(
                start_sec=parse_srt_timestamp(start_txt),
                end_sec=parse_srt_timestamp(end_txt),
                text=" ".join(lines[2:]),
            ))
        except ValueError:
            continue
    return cues


def cut_srt(cues: list[SrtCue], start_sec: float, end_sec: float) -> str:
    """SRT recortado para [start, end], com tempos zerados no início do corte."""
    blocks: list[str] = []
    for i, cue in enumerate(cues):
        if cue.end_sec <= start_sec or cue.start_sec >= end_sec:
            continue
        start = max(cue.start_sec, start_sec) - start_sec
        end = min(cue.end_sec, end_sec) - start_sec
        blocks.append(NL.join([
            str(len(blocks) + 1),
            f"{format_srt_timestamp(start)} --> {format_srt_timestamp(end)}",
            cue.text,
            "",
        ]))
    return NL.join(blocks)


def _slug(text: str) -> str:
    slug = re.sub(r"[^a-z0-9]+", "-", text.lower())
    return slug.strip("-") or "short"


def _chapter_hook(pack: PromptPack, chapter_start: float) -> str:
    """Primeira frase da narração da cena que cobre o início do capítulo."""
    for scene in pack.scenes:
        if scene.start_sec <= chapter_start < scene.end_sec:
            narration = (scene.narration or "").strip()
            if not narration:
                return ""
            first = re.split(r"(?<=[.!?])\s+", narration)[0]
            return first
    return ""


def _split_points(cues: list[SrtCue], start: float, end: float, max_sec: int) -> list[float]:
    """Pontos de divisão dentro de um capítulo longo, no fim de frase.

    Fecha cada parte no fim da última fala que cabe no limite; se uma
    só fala for maior que o limite, corta exatamente no limite (e o
    plano marca ``split_mid_sentence``).
    """
    points: list[float] = []
    cursor = start
    while end - cursor > max_sec:
        limit = cursor + max_sec
        inside = [c for c in cues if c.start_sec >= cursor and c.end_sec <= limit]
        if inside:
            points.append(inside[-1].end_sec)
            cursor = inside[-1].end_sec
        else:
            points.append(limit)
            cursor = limit
    return points


def plan_shorts(pack: PromptPack, srt_text: str = "", max_sec: int = DEFAULT_MAX_SEC) -> list[ShortCut]:
    """Planeja os Shorts a partir dos capítulos do pack."""
    if max_sec < MIN_MAX_SEC or max_sec > MAX_MAX_SEC:
        raise ValueError(f"max_sec inválido: {max_sec} (válido: {MIN_MAX_SEC}–{MAX_MAX_SEC})")
    if not pack.chapters:
        raise ValueError("pack sem capítulos — Shorts precisam de capítulos com start_sec")
    cues = parse_srt(srt_text) if srt_text.strip() else []
    total = float(pack.duration_min * 60)
    cuts: list[ShortCut] = []
    for i, chapter in enumerate(pack.chapters):
        start = float(chapter.start_sec)
        end = float(pack.chapters[i + 1].start_sec) if i + 1 < len(pack.chapters) else total
        if end <= start:
            raise ValueError(f"capítulo '{chapter.title}' sem duração (start_sec {start})")
        boundaries = [start] + _split_points(cues, start, end, max_sec) + [end]
        for j in range(len(boundaries) - 1):
            part_start, part_end = boundaries[j], boundaries[j + 1]
            split_mid = (part_end - part_start >= max_sec and j + 1 < len(boundaries) - 1
                         and not any(c.end_sec == part_end for c in cues))
            title = chapter.title if len(boundaries) == 2 else f"{chapter.title} (parte {j + 1})"
            cuts.append(ShortCut(
                index=len(cuts),
                chapter=chapter.title,
                title=title,
                start_sec=part_start,
                end_sec=part_end,
                duration_sec=part_end - part_start,
                hook=_chapter_hook(pack, part_start),
                split_mid_sentence=split_mid,
            ))
    return cuts


def shorts_plan_to_dict(cuts: list[ShortCut], video: str, max_sec: int) -> dict:
    return {
        "video": video,
        "max_sec": max_sec,
        "shorts": [
            {
                "index": c.index,
                "chapter": c.chapter,
                "title": c.title,
                "start_sec": c.start_sec,
                "end_sec": c.end_sec,
                "duration_sec": round(c.duration_sec, 2),
                "hook": c.hook,
                "split_mid_sentence": c.split_mid_sentence,
                "file": f"short-{c.index + 1:02d}-{_slug(c.title)}.mp4",
            }
            for c in cuts
        ],
    }


def shorts_plan_to_markdown(cuts: list[ShortCut], video: str, max_sec: int) -> str:
    lines = [
        f"# Plano de Shorts — {video}",
        "",
        f"- Máximo por Short: {max_sec}s · Shorts planejados: {len(cuts)}",
        "- Plano (dry-run): nenhum MP4 foi produzido.",
        "",
    ]
    for cut in cuts:
        mid = " — ATENÇÃO: corte no meio da fala" if cut.split_mid_sentence else ""
        lines.append(
            f"## Short {cut.index + 1} — {cut.title}{mid}\n"
            f"- Capítulo: {cut.chapter} · {cut.start_sec:.1f}s–{cut.end_sec:.1f}s "
            f"({cut.duration_sec:.1f}s)\n"
            f"- Gancho: {cut.hook or '(sem narração no trecho)'}"
        )
        lines.append("")
    return NL.join(lines)


def _escape_filter_path(path: str) -> str:
    return path.replace("\\", "\\\\").replace(":", "\\:").replace("'", "\\'")


def short_ffmpeg_cmd(cut: ShortCut, video: str, srt_path: str, out_path: str) -> list[str]:
    """Comando ffmpeg de um Short: crop central 9:16 + legendas queimadas + loudnorm."""
    vf = (
        f"crop=ih*9/16:ih,scale=1080:1920,fps=30,"
        f"subtitles='{_escape_filter_path(srt_path)}':force_style='{SUBTITLE_STYLE}'"
    )
    return [
        "ffmpeg", "-y", "-v", "error",
        "-ss", f"{cut.start_sec:.3f}", "-to", f"{cut.end_sec:.3f}", "-i", video,
        "-vf", vf,
        "-af", "loudnorm=I=-14:TP=-1:LRA=11",
        "-c:v", "libx264", "-pix_fmt", "yuv420p",
        "-c:a", "aac", "-b:a", "128k",
        "-movflags", "+faststart", out_path,
    ]


def shorts_ffmpeg_script(cuts: list[ShortCut], video: str, srt_path: str, out_dir: str,
                         max_sec: int = DEFAULT_MAX_SEC) -> str:
    """Script bash com um comando ffmpeg por Short (plano, não executado)."""
    lines = ["#!/bin/bash", "# Plano de Shorts (dry-run) — rode com `shorts --approve` para executar.", ""]
    plan = shorts_plan_to_dict(cuts, video, max_sec)
    for cut, entry in zip(cuts, plan["shorts"]):
        out_path = os.path.join(out_dir, entry["file"])
        cmd = short_ffmpeg_cmd(cut, video, srt_path, out_path)
        lines.append(" ".join(f"'{part}'" if " " in part else part for part in cmd))
    return NL.join(lines) + NL


def render_shorts(
    cuts: list[ShortCut], video: str, srt_text: str, out_dir: str
) -> dict:
    """Executa o corte dos Shorts com ffmpeg; devolve o relatório medido."""
    found, version = check_ffmpeg()
    if not found:
        raise RuntimeError("ffmpeg não encontrado — instale o ffmpeg para cortar os Shorts")
    if not os.path.exists(video):
        raise FileNotFoundError(f"vídeo não encontrado: {video}")
    cues = parse_srt(srt_text) if srt_text.strip() else []
    os.makedirs(out_dir, exist_ok=True)
    plan = shorts_plan_to_dict(cuts, video, DEFAULT_MAX_SEC)
    results = []
    for cut, entry in zip(cuts, plan["shorts"]):
        cut_srt_path = os.path.join(out_dir, f"short-{cut.index + 1:02d}.srt")
        with open(cut_srt_path, "w", encoding="utf-8") as f:
            f.write(cut_srt(cues, cut.start_sec, cut.end_sec))
        out_path = os.path.join(out_dir, entry["file"])
        result = subprocess.run(
            short_ffmpeg_cmd(cut, video, cut_srt_path, out_path),
            capture_output=True, text=True, timeout=600,
        )
        if result.returncode != 0:
            raise RuntimeError(f"ffmpeg falhou no Short {cut.index + 1}: {(result.stderr or '').strip()[-300:]}")
        measured = ffprobe_duration(out_path)
        results.append({**entry, "file": out_path, "measured_sec": round(measured, 2),
                        "within_limit": measured <= cut.duration_sec + 0.5})
    return {"video": video, "ffmpeg": version, "shorts": results,
            "ok": all(r["within_limit"] for r in results)}
