"""Estágio — mapa de ritmo: copiar o ritmo de cortes de um vídeo de referência.

Conceito 10 do estudo @hollyfield.ia (padrão MotionClone). O que se
copia é o **ritmo de cortes** (timestamps), não o movimento nem o
conteúdo: só números saem da referência (V03). A referência é um
arquivo local — nada é baixado. Ver ``specs/RHYTHM.md``.
"""

from __future__ import annotations

import json
import os
import re
import subprocess
from dataclasses import dataclass

from dark_video_generator.stages.word_srt import ffprobe_duration

NL = chr(10)
MIN_INTERVAL_SEC = 0.4


@dataclass
class RhythmMap:
    source: str
    duration_sec: float
    threshold: float
    cuts: list[float]  # pontos de corte em segundos, começando em 0.0


def detect_scenes(video_path: str, threshold: float = 0.4) -> RhythmMap:
    """Detecta os cortes do vídeo de referência (ffmpeg scene detection)."""
    if not 0 < threshold <= 1.0:
        raise ValueError(f"threshold inválido: {threshold} (válido: 0–1)")
    if not os.path.exists(video_path):
        raise FileNotFoundError(f"vídeo não encontrado: {video_path}")
    result = subprocess.run(
        ["ffmpeg", "-v", "info", "-i", video_path,
         "-vf", f"select='gt(scene,{threshold})',showinfo",
         "-f", "null", "-"],
        capture_output=True, text=True, timeout=300,
    )
    stderr = result.stderr or ""
    times = [float(m) for m in re.findall(r"pts_time:([0-9.]+)", stderr)]
    duration = ffprobe_duration(video_path)
    cuts = sorted({0.0, *[round(t, 3) for t in times if 0 < t < duration]})
    return RhythmMap(source=video_path, duration_sec=round(duration, 2),
                     threshold=threshold, cuts=cuts)


def apply_rhythm(rhythm_map: RhythmMap, target_duration_sec: float,
                 min_interval: float = MIN_INTERVAL_SEC) -> list[float]:
    """Escala os cortes da referência para a duração-alvo (ritmo preservado).

    Intervalos menores que ``min_interval`` após a escala são fundidos
    com o vizinho (corte a cada 0,4 s é o mínimo legível num Shorts).
    """
    if target_duration_sec <= 0:
        raise ValueError(f"duração-alvo inválida: {target_duration_sec}s")
    if rhythm_map.duration_sec <= 0:
        raise ValueError("mapa de ritmo sem duração — detecte os cortes antes de aplicar")
    scale = target_duration_sec / rhythm_map.duration_sec
    scaled = [round(c * scale, 3) for c in rhythm_map.cuts]
    merged: list[float] = [0.0]
    for cut in scaled[1:]:
        if cut - merged[-1] >= min_interval:
            merged.append(cut)
    if merged[-1] < target_duration_sec - min_interval:
        merged.append(round(target_duration_sec, 3))
    elif merged[-1] != target_duration_sec:
        merged[-1] = round(target_duration_sec, 3)
    return merged


def rhythm_map_to_dict(rhythm_map: RhythmMap, target_duration_sec: float | None = None) -> dict:
    data = {
        "source": rhythm_map.source,
        "source_duration_sec": rhythm_map.duration_sec,
        "threshold": rhythm_map.threshold,
        "cuts_sec": rhythm_map.cuts,
        "intervals_sec": [round(b - a, 2) for a, b in zip(rhythm_map.cuts, rhythm_map.cuts[1:])],
    }
    if target_duration_sec is not None:
        applied = apply_rhythm(rhythm_map, target_duration_sec)
        data["target_duration_sec"] = target_duration_sec
        data["applied_cuts_sec"] = applied
        data["applied_intervals_sec"] = [round(b - a, 2) for a, b in zip(applied, applied[1:])]
    return data


def rhythm_plan_to_markdown(rhythm_map: RhythmMap, target_duration_sec: float | None = None) -> str:
    data = rhythm_map_to_dict(rhythm_map, target_duration_sec)
    lines = [
        "# Mapa de ritmo",
        "",
        f"- Referência: {rhythm_map.source} ({rhythm_map.duration_sec}s, threshold {rhythm_map.threshold})",
        f"- Cortes detectados: {len(rhythm_map.cuts)} → {rhythm_map.cuts}",
        f"- Intervalos: {data['intervals_sec']}s",
        "- Só números saem da referência (V03): nenhum frame, áudio ou texto é reutilizado.",
        "",
    ]
    if target_duration_sec is not None:
        lines.append(f"## Aplicado a {target_duration_sec}s")
        lines.append("")
        lines.append(f"- Cortes: {data['applied_cuts_sec']}")
        lines.append(f"- Intervalos: {data['applied_intervals_sec']}s")
        lines.append("")
    return NL.join(lines)
