"""Estágio — re-temporização pelas durações reais do áudio (v0.4.0).

Mede a duração real de cada áudio de cena via ``ffprobe``, recalcula
cenas contiguamente (com ``pad_sec`` opcional), remapeia capítulos
proporcionalmente mantendo V07 válido e re-emite pack, SRT, ffmetadata,
plano ffmpeg e relatório. Nunca inventa duração e nunca usa a palavra
``"gerado"`` para saídas de plano/dry-run. Ver ``specs/RETIME.md``.
"""

from __future__ import annotations

import copy
import json
import math
import os
from dataclasses import asdict, dataclass

from dark_video_generator.config import ElevenLabsConfig
from dark_video_generator.models import BibliographyEntry, Chapter, PromptPack, Scene
from dark_video_generator.providers.elevenlabs import split_into_chunks
from dark_video_generator.stages.assembly import build_assembly_script, build_ffmetadata
from dark_video_generator.stages.muse_render import pack_snapshot
from dark_video_generator.stages.narration import format_srt_timestamp
from dark_video_generator.stages.storyboard import build_storyboard
from dark_video_generator.stages.word_srt import ffprobe_duration

NL = chr(10)
AUDIO_EXTENSIONS = (".mp3", ".wav", ".m4a", ".ogg")
MAX_PAD_SEC = 5.0
DIVERGENCE_WARN_RATIO = 0.30


@dataclass
class SceneTiming:
    """Comparação planejado vs medido e nova janela temporal da cena."""

    scene_index: int
    scene_number: int
    audio_file: str
    planned_sec: float
    measured_sec: float
    new_start_sec: float
    new_end_sec: float
    delta_sec: float


@dataclass
class RetimeReport:
    """Relatório estruturado de re-temporização de um prompt pack."""

    title: str
    planned_total_sec: float
    measured_total_sec: float
    pad_sec: float
    scenes: list[SceneTiming]
    chapters_before: int
    chapters_after: int
    warnings: list[str]

    @property
    def retimed_total_sec(self) -> float:
        """Duração total do pack após re-temporização (inclui ``pad_sec``)."""
        if not self.scenes:
            return 0.0
        return round(self.scenes[-1].new_end_sec, 3)


def format_chapter_time(seconds: float) -> str:
    """Formata segundos como ``MM:SS`` (< 3600) ou ``H:MM:SS`` (>= 3600)."""
    total_sec = max(0, int(round(seconds)))
    if total_sec < 3600:
        minutes, secs = divmod(total_sec, 60)
        return f"{minutes:02d}:{secs:02d}"
    hours, rest = divmod(total_sec, 3600)
    minutes, secs = divmod(rest, 60)
    return f"{hours}:{minutes:02d}:{secs:02d}"


def discover_scene_audio(audio_dir: str, scene_count: int) -> list[str | None]:
    """Descobre o arquivo de áudio de cada cena (``1..scene_count``).

    Para cada cena ``NN``, procura primeiro ``narracao-cena{NN}.{ext}`` e
    depois ``narracao_{NN}.{ext}`` em ``audio_dir`` na ordem de
    ``AUDIO_EXTENSIONS``. Devolve ``None`` na posição das cenas ausentes.
    """
    if scene_count < 0:
        raise ValueError(f"scene_count inválido: {scene_count}")
    has_dir = os.path.isdir(audio_dir)
    found: list[str | None] = []
    for scene_num in range(1, scene_count + 1):
        if not has_dir:
            found.append(None)
            continue
        stem = f"{scene_num:02d}"
        candidates = [f"narracao-cena{stem}{ext}" for ext in AUDIO_EXTENSIONS] + [
            f"narracao_{stem}{ext}" for ext in AUDIO_EXTENSIONS
        ]
        match: str | None = None
        for filename in candidates:
            path = os.path.join(audio_dir, filename)
            if os.path.isfile(path):
                match = path
                break
        found.append(match)
    return found


def measure_scene_audios(
    pack: PromptPack,
    audio_dir: str,
    *,
    measure_fn=ffprobe_duration,
) -> list[tuple[str, float]]:
    """Mede a duração de cada cena com ``measure_fn``; falha se faltar áudio."""
    if not pack.scenes:
        raise ValueError("prompt pack sem cenas para medir áudios")
    discovered = discover_scene_audio(audio_dir, len(pack.scenes))
    results: list[tuple[str, float]] = []
    errors: list[str] = []
    for idx, path in enumerate(discovered):
        scene_num = idx + 1
        if path is None:
            errors.append(
                f"cena {scene_num}: áudio ausente em '{audio_dir}' "
                f"(esperado narracao-cena{scene_num:02d}.* ou narracao_{scene_num:02d}.*)"
            )
            continue
        try:
            duration = float(measure_fn(path))
        except (RuntimeError, ValueError, TypeError, OSError) as exc:
            errors.append(
                f"cena {scene_num} ({os.path.basename(path)}): erro ao medir duração ({exc})"
            )
            continue
        if not math.isfinite(duration) or duration <= 0.0:
            errors.append(
                f"cena {scene_num} ({os.path.basename(path)}): "
                f"duração inválida ({duration:.3f}s — precisa ser > 0)"
            )
            continue
        results.append((path, duration))
    if errors:
        raise ValueError(
            "falha ao medir os áudios das cenas (nenhuma duração foi inventada): "
            + "; ".join(errors)
        )
    return results


def _retime_scenes(
    orig_scenes: list[Scene],
    measured_durations: list[tuple[str, float]],
    pad_sec: float,
) -> tuple[list[Scene], list[SceneTiming], list[str]]:
    """Recalcula as cenas contiguamente a partir de 0.0 e coleta avisos."""
    new_scenes: list[Scene] = []
    timings: list[SceneTiming] = []
    warnings: list[str] = []
    cursor = 0.0
    for idx, (orig_scene, (audio_file, measured_sec)) in enumerate(
        zip(orig_scenes, measured_durations)
    ):
        measured = float(measured_sec)
        if not math.isfinite(measured) or measured <= 0.0:
            raise ValueError(
                f"cena {idx + 1}: duração medida inválida ({measured_sec} — precisa ser > 0)"
            )
        planned_raw = orig_scene.duration_sec
        planned_sec = round(planned_raw, 3)
        new_start = round(cursor, 3)
        cursor += measured + pad_sec
        new_end = round(cursor, 3)
        if new_end <= new_start:
            new_end = round(new_start + 0.001, 3)
            cursor = new_end
        delta_raw = measured - planned_raw
        delta_sec = round(delta_raw, 3)
        new_scenes.append(
            Scene(
                start_sec=new_start,
                end_sec=new_end,
                narration=orig_scene.narration,
                visual_direction=orig_scene.visual_direction,
                broll_prompts=list(orig_scene.broll_prompts),
            )
        )
        timings.append(
            SceneTiming(
                scene_index=idx,
                scene_number=idx + 1,
                audio_file=str(audio_file),
                planned_sec=planned_sec,
                measured_sec=round(measured, 3),
                new_start_sec=new_start,
                new_end_sec=new_end,
                delta_sec=delta_sec,
            )
        )
        if planned_raw > 0.0 and abs(delta_raw) > DIVERGENCE_WARN_RATIO * planned_raw:
            pct = (delta_raw / planned_raw) * 100.0
            warnings.append(
                f"cena {idx + 1}: duração medida ({measured:.2f}s) diverge "
                f"{pct:+.1f}% da planejada ({planned_raw:.2f}s)"
            )
    return new_scenes, timings, warnings


def _find_scene_position(orig_scenes: list[Scene], start_sec: float) -> tuple[int, float]:
    """Localiza a cena original de ``start_sec`` e a fração relativa [0, 1]."""
    if start_sec <= orig_scenes[0].start_sec:
        return 0, 0.0
    for idx, scene in enumerate(orig_scenes):
        if scene.start_sec <= start_sec < scene.end_sec:
            dur = scene.duration_sec
            frac = (start_sec - scene.start_sec) / dur if dur > 0.0 else 0.0
            return idx, min(max(frac, 0.0), 1.0)
        if idx + 1 < len(orig_scenes) and start_sec < orig_scenes[idx + 1].start_sec:
            return idx, 1.0
    return len(orig_scenes) - 1, 1.0


def _remap_chapters(
    orig_chapters: list[Chapter],
    orig_scenes: list[Scene],
    new_scenes: list[Scene],
    new_total_sec: float,
) -> list[Chapter]:
    """Remapeia capítulos proporcionalmente mantendo ordem monotônica em [0, total]."""
    if not orig_chapters:
        return []
    orig_total_sec = orig_scenes[-1].end_sec
    remapped: list[Chapter] = []
    prev_start = 0.0
    for idx, chapter in enumerate(orig_chapters):
        if idx == 0:
            new_start = 0.0
        else:
            orig_t = float(chapter.start_sec)
            scene_idx, frac = _find_scene_position(orig_scenes, orig_t)
            target_scene = new_scenes[scene_idx]
            mapped = round(
                target_scene.start_sec + frac * target_scene.duration_sec,
                3,
            )
            if mapped < prev_start:
                mapped = prev_start
            if mapped > new_total_sec:
                mapped = new_total_sec
            # Evita fallback de +60s no build_ffmetadata quando o capítulo
            # original estava estritamente antes do fim do vídeo.
            if (
                orig_t < orig_total_sec
                and mapped >= new_total_sec
                and new_total_sec > prev_start + 0.001
            ):
                mapped = round(new_total_sec - 0.001, 3)
            new_start = max(prev_start, mapped)
        prev_start = new_start
        remapped.append(
            Chapter(
                time=format_chapter_time(new_start),
                title=chapter.title,
                start_sec=new_start,
            )
        )
    return remapped


def retime_pack(
    pack: PromptPack,
    measured_durations: list[tuple[str, float]],
    *,
    pad_sec: float = 0.0,
) -> tuple[PromptPack, RetimeReport]:
    """Recalcula cenas, capítulos e ``duration_min`` pelas durações medidas."""
    if not math.isfinite(pad_sec) or pad_sec < 0.0 or pad_sec > MAX_PAD_SEC:
        raise ValueError(
            f"pad_sec inválido: {pad_sec} (permitido entre 0.0 e {MAX_PAD_SEC:.1f}s)"
        )
    if not pack.scenes:
        raise ValueError("prompt pack sem cenas para re-temporizar")
    if len(measured_durations) != len(pack.scenes):
        raise ValueError(
            f"quantidade de áudios medidos ({len(measured_durations)}) "
            f"difere do número de cenas ({len(pack.scenes)})"
        )

    new_scenes, timings, warnings = _retime_scenes(
        pack.scenes, measured_durations, float(pad_sec)
    )
    new_total_sec = round(new_scenes[-1].end_sec, 3)
    new_chapters = _remap_chapters(
        pack.chapters, pack.scenes, new_scenes, new_total_sec
    )
    duration_min = max(1, math.ceil(new_total_sec / 60.0))

    retimed_pack = PromptPack(
        version=pack.version,
        engine=pack.engine,
        title=pack.title,
        video_type=pack.video_type,
        duration_min=duration_min,
        aspect=pack.aspect,
        story_arc=pack.story_arc,
        narration=pack.narration,
        hook=pack.hook,
        chapters=new_chapters,
        bibliography=[
            BibliographyEntry(
                id=entry.id,
                author=entry.author,
                date=entry.date,
                reference=entry.reference,
                tier=entry.tier,
            )
            for entry in pack.bibliography
        ],
        visual_direction=copy.deepcopy(pack.visual_direction),
        scenes=new_scenes,
        ai_disclosure=pack.ai_disclosure,
        disclosure_text=pack.disclosure_text,
        sources=copy.deepcopy(pack.sources),
        compliance=copy.deepcopy(pack.compliance),
        style=pack.style,
        data_cards=copy.deepcopy(pack.data_cards),
        chart_prompts=list(pack.chart_prompts),
    )

    planned_total = round(pack.total_seconds, 3)
    measured_total = round(sum(item.measured_sec for item in timings), 3)
    report = RetimeReport(
        title=pack.title,
        planned_total_sec=planned_total,
        measured_total_sec=measured_total,
        pad_sec=round(float(pad_sec), 3),
        scenes=timings,
        chapters_before=len(pack.chapters),
        chapters_after=len(new_chapters),
        warnings=warnings,
    )
    return retimed_pack, report


def generate_retimed_srt(
    retimed_pack: PromptPack,
    config: ElevenLabsConfig | None = None,
) -> str:
    """SRT com tempos reais das cenas distribuídos proporcionalmente por chunk."""
    cfg = config or ElevenLabsConfig()
    blocks: list[str] = []
    cue_index = 1
    for scene in retimed_pack.scenes:
        parts = split_into_chunks(scene.narration, cfg.max_chars_per_chunk)
        scene_dur = scene.duration_sec
        if not parts or scene_dur <= 0.0:
            continue
        total_chars = sum(len(part) for part in parts)
        cursor = scene.start_sec
        for idx, part in enumerate(parts):
            if idx == len(parts) - 1:
                end_sec = scene.end_sec
            else:
                share = (len(part) / total_chars) if total_chars > 0 else (1.0 / len(parts))
                end_sec = cursor + scene_dur * share
            blocks.append(
                NL.join(
                    [
                        str(cue_index),
                        f"{format_srt_timestamp(cursor)} --> {format_srt_timestamp(end_sec)}",
                        part,
                        "",
                    ]
                )
            )
            cursor = end_sec
            cue_index += 1
    return NL.join(blocks)


def retime_report_to_dict(report: RetimeReport) -> dict:
    """Converte ``RetimeReport`` em dicionário JSON-serializável."""
    return {
        "title": report.title,
        "planned_total_sec": report.planned_total_sec,
        "measured_total_sec": report.measured_total_sec,
        "pad_sec": report.pad_sec,
        "retimed_total_sec": report.retimed_total_sec,
        "chapters_before": report.chapters_before,
        "chapters_after": report.chapters_after,
        "warnings": list(report.warnings),
        "scenes": [asdict(scene) for scene in report.scenes],
    }


def retime_report_to_markdown(report: RetimeReport) -> str:
    """Relatório legível em Markdown com os tempos medidos por ffprobe."""
    lines = [
        f"# Relatório de re-temporização — {report.title}",
        "",
        "Tempos de narração medidos por `ffprobe` (nenhum áudio ou vídeo foi "
        "produzido nesta etapa; o script `ffmpeg-plano-retimado.sh` é um plano "
        "para revisão humana antes da montagem — V07/V09).",
        "",
        f"- **Duração planejada total:** {report.planned_total_sec:.3f}s "
        f"({format_chapter_time(report.planned_total_sec)})",
        f"- **Duração medida total (áudios):** {report.measured_total_sec:.3f}s "
        f"({format_chapter_time(report.measured_total_sec)})",
        f"- **Pausa entre cenas (`pad_sec`):** {report.pad_sec:.3f}s",
        f"- **Duração total re-temporizada:** {report.retimed_total_sec:.3f}s "
        f"({format_chapter_time(report.retimed_total_sec)})",
        f"- **Capítulos:** {report.chapters_before} → {report.chapters_after}",
        "",
        "## Cenas (tempos medidos por ffprobe)",
        "",
        "| Cena | Áudio | Planejado (s) | Medido (s) | Nova janela (s) | Delta (s) |",
        "|---:|---|---:|---:|---|---:|",
    ]
    for scene in report.scenes:
        audio_name = os.path.basename(scene.audio_file) or scene.audio_file
        lines.append(
            f"| {scene.scene_number} | `{audio_name}` | {scene.planned_sec:.3f} | "
            f"{scene.measured_sec:.3f} | {scene.new_start_sec:.3f}–{scene.new_end_sec:.3f} | "
            f"{scene.delta_sec:+.3f} |"
        )
    lines.append("")
    if report.warnings:
        lines.append("## Avisos de divergência (> 30%)")
        lines.append("")
        for warning in report.warnings:
            lines.append(f"- {warning}")
        lines.append("")
    return NL.join(lines)


def write_retime_artifacts(
    pack: PromptPack,
    audio_dir: str,
    out_dir: str,
    *,
    pad_sec: float = 0.0,
    style_prefix: str = "",
    config: ElevenLabsConfig | None = None,
    measure_fn=ffprobe_duration,
) -> dict:
    """Mede os áudios, re-temporiza o pack e grava os 6 artefatos em ``out_dir``."""
    measured = measure_scene_audios(pack, audio_dir, measure_fn=measure_fn)
    retimed_pack, report = retime_pack(pack, measured, pad_sec=pad_sec)
    storyboard = build_storyboard(retimed_pack, style_prefix=style_prefix)
    snapshot = pack_snapshot(retimed_pack)
    report_dict = retime_report_to_dict(report)

    os.makedirs(out_dir, exist_ok=True)
    contents = {
        "prompt-pack-retimado.json": json.dumps(snapshot, indent=2, ensure_ascii=False),
        "narracao-retimada.srt": generate_retimed_srt(retimed_pack, config=config),
        "capitulos-retimados.ffmetadata": build_ffmetadata(retimed_pack),
        "ffmpeg-plano-retimado.sh": build_assembly_script(
            retimed_pack, storyboard, out_dir=out_dir
        ),
        "retime-report.json": json.dumps(report_dict, indent=2, ensure_ascii=False),
        "retime-report.md": retime_report_to_markdown(report),
    }
    artifacts: dict[str, str] = {}
    for name, text in contents.items():
        path = os.path.join(out_dir, name)
        with open(path, "w", encoding="utf-8") as f:
            f.write(text)
        artifacts[name] = path

    return {
        "ok": True,
        "report": report_dict,
        "retimed_pack": snapshot,
        "artifacts": artifacts,
    }
