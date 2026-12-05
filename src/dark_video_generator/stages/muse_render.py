"""Estágio — provedor Muse: render manifest + muse-render.

O CLI Python NÃO chama os modelos do Muse diretamente. O motor emite o
``render-manifest.json`` (prompts exatos, narração, motion map, SFX,
design do canal) e o agente (Muse) gera a mídia com as suas ferramentas
e devolve os arquivos com os nomes do contrato. Depois o motor valida
os assets, monta com ffmpeg, queima legendas, normaliza loudness
(-14 LUFS), audita e emite o publish pack. Ver ``specs/MUSE_PROVIDER.md``.
"""

from __future__ import annotations

import json
import os
import re
import shutil
import subprocess
from dataclasses import dataclass, field

from dark_video_generator.models import PromptPack, StoryboardScene
from dark_video_generator.observability import LedgerEntry, append_entry, utcnow_iso
from dark_video_generator.stages.assembly import build_ffmetadata, dimensions_for
from dark_video_generator.stages.design import DesignManual
from dark_video_generator.stages.motion_map import MotionMap, motion_map_to_dict
from dark_video_generator.stages.narration import format_srt_timestamp
from dark_video_generator.stages.publish import build_publish_pack
from dark_video_generator.stages.sfx import SfxPlan, sfx_plan_to_dict

NL = chr(10)
MANIFEST_VERSION = "1.0"
LOUDNESS_TARGET_LUFS = -14.0
MAX_VIDEO_CLIPS = 2
MAX_VIDEO_CLIP_SEC = 8.0
MIN_DIMS = {"long": (1280, 720), "shorts": (720, 1280), "documentary": (1280, 720)}
AUDIO_EXTENSIONS = (".mp3", ".wav", ".m4a", ".ogg")
IMAGE_EXTENSIONS = (".png", ".jpg", ".jpeg", ".webp")
VIDEO_EXTENSIONS = (".mp4", ".mov", ".webm")


# ---------------------------------------------------------------- manifest

def pack_snapshot(pack: PromptPack) -> dict:
    """Snapshot serializável do pack para embutir no manifest (auditoria
    e publish pack na renderização usam este snapshot)."""
    return {
        "version": pack.version,
        "engine": pack.engine,
        "title": pack.title,
        "video_type": pack.video_type,
        "duration_min": pack.duration_min,
        "aspect": pack.aspect,
        "story_arc": pack.story_arc,
        "narration": pack.narration,
        "hook": pack.hook,
        "chapters": [
            {"time": c.time, "title": c.title, "start_sec": c.start_sec} for c in pack.chapters
        ],
        "bibliography": [
            {"id": b.id, "author": b.author, "date": b.date,
             "reference": b.reference, "tier": b.tier}
            for b in pack.bibliography
        ],
        "visual_direction": pack.visual_direction,
        "scenes": [
            {"start_sec": s.start_sec, "end_sec": s.end_sec, "narration": s.narration,
             "visual_direction": s.visual_direction, "broll_prompts": s.broll_prompts}
            for s in pack.scenes
        ],
        "ai_disclosure": pack.ai_disclosure,
        "disclosure_text": pack.disclosure_text,
        "sources": pack.sources,
        "compliance": pack.compliance,
        "style": pack.style,
        "data_cards": pack.data_cards,
        "chart_prompts": pack.chart_prompts,
    }


def scene_file_stem(index: int) -> str:
    return f"{index + 1:02d}"


def build_render_manifest(
    pack: PromptPack,
    storyboard: list[StoryboardScene],
    motion_map: MotionMap | None = None,
    sfx_plan: SfxPlan | None = None,
    style: str = "documentary-illustrated",
    design: DesignManual | None = None,
    pack_dict: dict | None = None,
) -> dict:
    """Um manifest por vídeo: o contrato exato do que o agente deve gerar."""
    width, height = dimensions_for(pack)
    video_allowed_count = 0
    scenes: list[dict] = []
    expected: list[str] = []
    for item in storyboard:
        stem = scene_file_stem(item.scene_index)
        scene = pack.scenes[item.scene_index]
        # V13: vídeo (Veo) só em 1–2 planos — abertura e/ou fecho.
        video_allowed = (
            video_allowed_count < MAX_VIDEO_CLIPS
            and item.scene_index in (0, len(storyboard) - 1)
            and len(storyboard) > 1
        )
        if video_allowed:
            video_allowed_count += 1
        camera = "zoom-in lento"
        if motion_map is not None:
            for motion_scene in motion_map.scenes:
                if motion_scene.scene_index == item.scene_index:
                    for event in motion_scene.events:
                        if event.kind == "camera":
                            camera = event.description
                            break
        motion_events = []
        if motion_map is not None:
            for motion_scene in motion_map.scenes:
                if motion_scene.scene_index == item.scene_index:
                    motion_events = [
                        {"at_sec": e.at_sec, "kind": e.kind, "description": e.description,
                         "trigger_word": e.trigger_word}
                        for e in motion_scene.events
                    ]
        scenes.append(
            {
                "index": item.scene_index + 1,
                "start_sec": scene.start_sec,
                "end_sec": scene.end_sec,
                "narration_text": scene.narration,
                "narration_audio": f"narracao-cena{stem}.mp3",
                "image_prompt": item.image_prompt,
                "image_file": f"cena{stem}.png",
                "video_prompt": (
                    f"Plano de vídeo curto (máx. 8 s), mesmo estilo da imagem: {item.image_prompt}"
                    if video_allowed else None
                ),
                "video_file": f"cena{stem}.mp4" if video_allowed else None,
                "video_allowed": video_allowed,
                "camera": camera,
                "motion_events": motion_events,
            }
        )
        expected.append(f"cena{stem}.png")
        expected.append(f"narracao-cena{stem}.mp3")
        if video_allowed:
            expected.append(f"cena{stem}.mp4")
    manifest = {
        "manifest_version": MANIFEST_VERSION,
        "video": {
            "title": pack.title,
            "video_type": pack.video_type,
            "aspect": pack.aspect,
            "resolution": [width, height],
            "duration_sec": pack.total_seconds,
        },
        "channel": {
            "design_file": design.source_path if design else None,
            "design_channel": design.channel if design else None,
            "style_preset": style,
        },
        "pack": pack_dict if pack_dict is not None else pack_snapshot(pack),
        "scenes": scenes,
        "motion_map": motion_map_to_dict(motion_map) if motion_map else None,
        "sfx_plan": sfx_plan_to_dict(sfx_plan) if sfx_plan else None,
        "music": {
            "file": None,
            "note": "Trilha original do canal ou licenciada (V08); entregar como musica.mp3 (opcional).",
        },
        "expected_assets": expected,
        "output": {"file": "video_final.mp4", "loudness_lufs": LOUDNESS_TARGET_LUFS},
    }
    return manifest


def manifest_to_json(manifest: dict) -> str:
    return json.dumps(manifest, indent=2, ensure_ascii=False)


def load_manifest(path: str) -> dict:
    if not os.path.exists(path):
        raise FileNotFoundError(f"render manifest não encontrado: {path}")
    with open(path, encoding="utf-8") as f:
        data = json.load(f)
    if data.get("manifest_version") != MANIFEST_VERSION:
        raise ValueError(
            f"manifest_version incompatível: {data.get('manifest_version')!r} "
            f"(esperado {MANIFEST_VERSION!r})"
        )
    if not data.get("scenes"):
        raise ValueError("manifest sem cenas")
    return data


# ---------------------------------------------------------------- ffprobe

def probe_file(path: str) -> dict:
    """Metadados via ffprobe (JSON): duração, dimensões, codec. Erro se falhar."""
    result = subprocess.run(
        ["ffprobe", "-v", "error", "-show_entries",
         "format=duration:stream=width,height,codec_type,codec_name,duration",
         "-of", "json", path],
        capture_output=True, text=True, timeout=30,
    )
    if result.returncode != 0:
        raise RuntimeError(f"ffprobe falhou em {path}: {(result.stderr or '').strip()[:200]}")
    data = json.loads(result.stdout or "{}")
    duration = 0.0
    try:
        duration = float((data.get("format") or {}).get("duration") or 0)
    except (TypeError, ValueError):
        duration = 0.0
    video_stream = next(
        (s for s in data.get("streams", []) if s.get("codec_type") == "video"), {}
    )
    if duration <= 0:
        try:
            duration = float(video_stream.get("duration") or 0)
        except (TypeError, ValueError):
            duration = 0.0
    return {
        "duration_sec": duration,
        "width": int(video_stream.get("width") or 0),
        "height": int(video_stream.get("height") or 0),
        "codec": str(video_stream.get("codec_name") or ""),
    }


def _find_asset(assets_dir: str, stem: str, extensions: tuple[str, ...]) -> str | None:
    for ext in extensions:
        candidate = os.path.join(assets_dir, f"{stem}{ext}")
        if os.path.isfile(candidate):
            return candidate
    return None


# ---------------------------------------------------------------- validação

@dataclass
class SceneValidation:
    index: int
    narration_file: str | None = None
    narration_duration_sec: float = 0.0
    visual_file: str | None = None
    visual_kind: str = ""  # image|video
    visual_width: int = 0
    visual_height: int = 0
    visual_duration_sec: float = 0.0
    sfx_files: list[str] = field(default_factory=list)


@dataclass
class ValidationReport:
    valid: bool
    errors: list[str] = field(default_factory=list)
    warnings: list[str] = field(default_factory=list)
    scenes: list[SceneValidation] = field(default_factory=list)
    motion_map_approved: bool | None = None
    total_duration_sec: float = 0.0


def validate_assets(manifest: dict, assets_dir: str) -> ValidationReport:
    """Valida os assets devolvidos pelo agente contra o manifest."""
    errors: list[str] = []
    warnings: list[str] = []
    scenes: list[SceneValidation] = []
    video_type = str(manifest.get("video", {}).get("video_type", "long"))
    min_w, min_h = MIN_DIMS.get(video_type, (1280, 720))
    video_clips = 0

    if not os.path.isdir(assets_dir):
        return ValidationReport(
            valid=False,
            errors=[f"pasta de assets não encontrada: {assets_dir}"],
        )

    motion_map = manifest.get("motion_map")
    approved = None
    if motion_map is not None:
        approved = bool(motion_map.get("approved"))
        if not approved:
            errors.append(
                "motion map não aprovado — aprove com "
                "`motion-map --approve --map <motion-map.json>` e re-emita o manifest (V09)"
            )

    pack = manifest.get("pack") or {}
    compliance = pack.get("compliance") or {}
    if compliance.get("overall_passed") is not True:
        errors.append("pack embutido não aprovado (overall_passed != true) — V01")
    if pack.get("ai_disclosure") is not True:
        errors.append("pack embutido sem divulgação de IA (ai_disclosure != true) — V06")

    for scene in manifest.get("scenes", []):
        idx = int(scene.get("index", 0))
        duration = float(scene.get("end_sec", 0)) - float(scene.get("start_sec", 0))
        item = SceneValidation(index=idx)

        narration_path = _find_asset(
            assets_dir, os.path.splitext(str(scene.get("narration_audio", "")))[0], AUDIO_EXTENSIONS
        )
        if narration_path is None:
            errors.append(f"cena {idx}: narração ausente — esperado {scene.get('narration_audio')}")
        else:
            item.narration_file = os.path.basename(narration_path)
            try:
                item.narration_duration_sec = probe_file(narration_path)["duration_sec"]
            except RuntimeError as exc:
                errors.append(f"cena {idx}: {exc}")
            if item.narration_duration_sec <= 0:
                errors.append(f"cena {idx}: narração com duração zero ({item.narration_file})")
            elif item.narration_duration_sec > duration + 5:
                errors.append(
                    f"cena {idx}: narração ({item.narration_duration_sec:.1f}s) maior que a "
                    f"cena ({duration:.1f}s) + 5 s"
                )
            elif item.narration_duration_sec < 0.5 * duration:
                warnings.append(
                    f"cena {idx}: narração ({item.narration_duration_sec:.1f}s) cobre menos de "
                    f"50% da cena ({duration:.1f}s) — risco de trecho longo em silêncio"
                )

        image_path = _find_asset(
            assets_dir, os.path.splitext(str(scene.get("image_file", "")))[0], IMAGE_EXTENSIONS
        )
        video_path = None
        if scene.get("video_allowed"):
            video_path = _find_asset(
                assets_dir, os.path.splitext(str(scene.get("video_file", "")))[0], VIDEO_EXTENSIONS
            )
        if video_path is not None:
            video_clips += 1
            item.visual_file = os.path.basename(video_path)
            item.visual_kind = "video"
            try:
                probe = probe_file(video_path)
            except RuntimeError as exc:
                errors.append(f"cena {idx}: {exc}")
                probe = {"duration_sec": 0.0, "width": 0, "height": 0}
            item.visual_duration_sec = probe["duration_sec"]
            item.visual_width, item.visual_height = probe["width"], probe["height"]
            if item.visual_duration_sec > MAX_VIDEO_CLIP_SEC + 0.1:
                errors.append(
                    f"cena {idx}: clipe de vídeo com {item.visual_duration_sec:.1f}s "
                    f"(máximo {MAX_VIDEO_CLIP_SEC:.0f}s — V13)"
                )
            if item.visual_width < min_w or item.visual_height < min_h:
                warnings.append(
                    f"cena {idx}: clipe com {item.visual_width}x{item.visual_height}, "
                    f"abaixo do mínimo {min_w}x{min_h} — será escalado (pode perder nitidez)"
                )
        elif image_path is not None:
            item.visual_file = os.path.basename(image_path)
            item.visual_kind = "image"
            try:
                probe = probe_file(image_path)
            except RuntimeError as exc:
                errors.append(f"cena {idx}: {exc}")
                probe = {"duration_sec": 0.0, "width": 0, "height": 0}
            item.visual_width, item.visual_height = probe["width"], probe["height"]
            if item.visual_width < min_w or item.visual_height < min_h:
                errors.append(
                    f"cena {idx}: imagem {item.visual_width}x{item.visual_height} abaixo do "
                    f"mínimo {min_w}x{min_h} para {video_type}"
                )
        else:
            errors.append(
                f"cena {idx}: sem visual — esperado {scene.get('image_file')} "
                f"(ou {scene.get('video_file')} quando video_allowed)"
            )
        scenes.append(item)

    if video_clips > MAX_VIDEO_CLIPS:
        errors.append(f"{video_clips} clipes de vídeo no total (máximo {MAX_VIDEO_CLIPS} — V13)")

    sfx_plan = manifest.get("sfx_plan") or {}
    for event in sfx_plan.get("events", []):
        if event.get("file"):
            path = event["file"]
            if not os.path.isabs(path):
                path = os.path.join(assets_dir, path)
            if not os.path.isfile(path):
                errors.append(f"SFX {event.get('event_id')}: arquivo não encontrado: {event['file']}")

    total = sum(
        float(s.get("end_sec", 0)) - float(s.get("start_sec", 0)) for s in manifest.get("scenes", [])
    )
    return ValidationReport(
        valid=not errors,
        errors=errors,
        warnings=warnings,
        scenes=scenes,
        motion_map_approved=approved,
        total_duration_sec=total,
    )


# ---------------------------------------------------------------- montagem

def _camera_filter(camera: str, width: int, height: int, duration_sec: float) -> str:
    """Filtro de movimento de câmera do mapa para stills (zoompan)."""
    desc = (camera or "").lower()
    frames = max(int(duration_sec * 30), 1)
    base = (
        f"scale={width}:{height}:force_original_aspect_ratio=decrease,"
        f"pad={width}:{height}:(ow-iw)/2:(oh-ih)/2,"
    )
    if "zoom-out" in desc:
        zoom = f"zoompan=z='if(eq(on,1),1.15,max(zoom-0.0015,1.0))':d={frames}:s={width}x{height}"
    elif "pan" in desc:
        zoom = (
            f"zoompan=z=1.2:x='(iw-iw/zoom)*on/{frames}':y='(ih-ih/zoom)/2'"
            f":d={frames}:s={width}x{height}"
        )
    else:  # zoom-in lento (padrão)
        zoom = f"zoompan=z='min(zoom+0.0015,1.15)':d={frames}:s={width}x{height}"
    return base + zoom + ",format=yuv420p"


def _run_ffmpeg(args: list[str], label: str) -> None:
    result = subprocess.run(args, capture_output=True, text=True, timeout=900)
    if result.returncode != 0:
        tail = (result.stderr or "").strip().splitlines()[-5:]
        raise RuntimeError(f"ffmpeg falhou ({label}): " + " | ".join(tail))


def _escape_filter_path(path: str) -> str:
    return path.replace("'", "'\\''")


def build_render_srt(manifest: dict, validation: ValidationReport) -> str:
    """SRT por frase a partir do manifest + durações medidas com ffprobe.

    Fallback quando o assets-dir não traz SRT: os tempos vêm da duração
    real da narração de cada cena. Marcado como estimado no relatório.
    """
    blocks: list[str] = []
    index = 0
    for scene, item in zip(manifest.get("scenes", []), validation.scenes):
        start = float(scene.get("start_sec", 0))
        text = str(scene.get("narration_text", "")).strip()
        if not text or item.narration_duration_sec <= 0:
            continue
        index += 1
        blocks.append(
            NL.join(
                [
                    str(index),
                    f"{format_srt_timestamp(start)} --> "
                    f"{format_srt_timestamp(start + item.narration_duration_sec)}",
                    text,
                    "",
                ]
            )
        )
    return NL.join(blocks)


def _measure_loudnorm(input_path: str) -> dict:
    """Passada 1 do loudnorm: mede os valores do arquivo."""
    result = subprocess.run(
        ["ffmpeg", "-i", input_path, "-vn", "-af",
         f"loudnorm=I={LOUDNESS_TARGET_LUFS}:TP=-1:LRA=11:print_format=json",
         "-f", "null", "-"],
        capture_output=True, text=True, timeout=600,
    )
    text = result.stderr or ""
    match = re.search(r"\{[^}]*\"input_i\"[^}]*\}", text, re.DOTALL)
    if not match:
        raise RuntimeError("loudnorm (passada 1) não devolveu as medições JSON")
    return json.loads(match.group(0))


def normalize_loudness(input_path: str, output_path: str) -> None:
    """Duas passadas do loudnorm para -14 LUFS / pico -1 dBFS / LRA 11."""
    measured = _measure_loudnorm(input_path)
    afilter = (
        f"loudnorm=I={LOUDNESS_TARGET_LUFS}:TP=-1:LRA=11:"
        f"measured_I={measured['input_i']}:measured_TP={measured['input_tp']}:"
        f"measured_LRA={measured['input_lra']}:measured_thresh={measured['input_thresh']}:"
        f"offset={measured['target_offset']}:linear=true"
    )
    _run_ffmpeg(
        ["ffmpeg", "-y", "-i", input_path, "-map", "0:v", "-map", "0:a",
         "-af", afilter, "-c:v", "copy", "-c:a", "aac", output_path],
        "loudnorm passada 2",
    )


def _resolve_music_path(manifest: dict, assets_dir: str) -> str | None:
    """Resolve a trilha de fundo pelo manifest (music.file) ou na raiz de assets_dir."""
    raw_ref = (manifest.get("music") or {}).get("file")
    file_ref = str(raw_ref).strip() if raw_ref else ""
    if file_ref:
        candidate = file_ref if os.path.isabs(file_ref) else os.path.join(assets_dir, file_ref)
        if os.path.isfile(candidate):
            return candidate
    for name in ("musica.mp3", "musica.wav"):
        candidate = os.path.join(assets_dir, name)
        if os.path.isfile(candidate):
            return candidate
    return None


def _mix_background_music(
    concat_path: str,
    music_path: str,
    output_path: str,
    duration_sec: float,
) -> None:
    """Aplica ducking automático da música de fundo sob a narração via ffmpeg (V08)."""
    filter_complex = (
        f"[1:a]atrim=0:{duration_sec:.2f},asetpts=PTS-STARTPTS,volume=-16dB[bg];"
        "[0:a]asplit=2[voice][sc];"
        "[bg][sc]sidechaincompress=threshold=0.03:ratio=8:attack=15:release=300[ducked];"
        "[voice][ducked]amix=inputs=2:duration=first:dropout_transition=2[aout]"
    )
    _run_ffmpeg(
        [
            "ffmpeg", "-y",
            "-i", concat_path,
            "-stream_loop", "-1", "-i", music_path,
            "-filter_complex", filter_complex,
            "-map", "0:v", "-map", "[aout]",
            "-c:v", "copy", "-c:a", "aac",
            "-t", f"{duration_sec:.2f}",
            output_path,
        ],
        "mixagem música + ducking",
    )


def _build_scene_segment(
    scene: dict,
    item: SceneValidation,
    assets_dir: str,
    tmp_dir: str,
    width: int,
    height: int,
    sfx_inputs: list[dict],
) -> str:
    """Monta um segmento MP4 por cena (visual + narração + SFX opcionais).

    Guardrail V20 (uma só camada de áudio por vez): mesmo quando
    ``item.visual_kind == "video"``, o áudio nativo do clipe (``[0:a]``) é
    descartado — ``-map [a]`` recebe exclusivamente ``[1:a]`` (narração) e
    eventuais SFX (``[2+n:a]``), nunca ``[0:a]``.
    """
    idx = int(scene.get("index", 0))
    duration = float(scene.get("end_sec", 0)) - float(scene.get("start_sec", 0))
    segment = os.path.join(tmp_dir, f"segmento_{idx:02d}.mp4")
    visual_path = os.path.join(assets_dir, item.visual_file or "")
    narration_path = os.path.join(assets_dir, item.narration_file or "")
    inputs: list[str] = []
    if item.visual_kind == "video":
        inputs += ["-stream_loop", "-1", "-i", visual_path]
    else:
        inputs += ["-loop", "1", "-framerate", "30", "-i", visual_path]
    inputs += ["-i", narration_path]
    for event in sfx_inputs:
        path = event["file"]
        if not os.path.isabs(path):
            path = os.path.join(assets_dir, path)
        inputs += ["-i", path]
    if item.visual_kind == "video":
        vfilter = (
            f"[0:v]scale={width}:{height}:force_original_aspect_ratio=decrease,"
            f"pad={width}:{height}:(ow-iw)/2:(oh-ih)/2,format=yuv420p[v]"
        )
    else:
        vfilter = f"[0:v]{_camera_filter(str(scene.get('camera', '')), width, height, duration)}[v]"
    # V20: uma só camada de áudio — [a] vem exclusivamente de [1:a] (narração)
    # + eventuais SFX ([2+n:a]); [0:a] (áudio nativo de clipe) nunca é mapeado.
    audio_parts = [f"[1:a]apad,atrim=0:{duration:.2f}[a0]"]
    mix_inputs = ["[a0]"]
    for n, event in enumerate(sfx_inputs):
        at_ms = int(max(float(event.get("at_sec", 0)) - float(scene.get("start_sec", 0)), 0) * 1000)
        audio_parts.append(
            f"[{2 + n}:a]volume={float(event.get('level_db', -18)):.0f}dB,"
            f"adelay={at_ms}:all=1,apad,atrim=0:{duration:.2f}[s{n}]"
        )
        mix_inputs.append(f"[s{n}]")
    if len(mix_inputs) > 1:
        audio_parts.append(f"{''.join(mix_inputs)}amix=inputs={len(mix_inputs)}:duration=first[a]")
    else:
        audio_parts.append("[a0]anull[a]")
    filter_complex = ";".join([vfilter] + audio_parts)
    _run_ffmpeg(
        ["ffmpeg", "-y"] + inputs + [
            "-filter_complex", filter_complex,
            "-map", "[v]", "-map", "[a]",
            "-t", f"{duration:.2f}",
            "-c:v", "libx264", "-pix_fmt", "yuv420p", "-c:a", "aac",
            segment,
        ],
        f"segmento cena {idx}",
    )
    return segment


def _burn_subtitles_and_chapters(
    manifest: dict,
    validation: ValidationReport,
    assets_dir: str,
    tmp_dir: str,
    video_path: str,
    final_path: str,
) -> tuple[str, str]:
    """Queima legendas (SRT dos assets ou estimado) e muxa capítulos ffmetadata."""
    srt_path = None
    for name in ("legenda-palavras.srt", "narracao.srt"):
        candidate = os.path.join(assets_dir, name)
        if os.path.isfile(candidate):
            srt_path = candidate
            break
    srt_origin = "assets"
    if srt_path is None:
        srt_path = os.path.join(tmp_dir, "narracao.srt")
        with open(srt_path, "w", encoding="utf-8") as f:
            f.write(build_render_srt(manifest, validation))
        srt_origin = "estimado (manifest + ffprobe)"

    pack = PromptPack.from_dict(manifest.get("pack") or {})
    ffmetadata_path = os.path.join(tmp_dir, "capitulos.ffmetadata")
    with open(ffmetadata_path, "w", encoding="utf-8") as f:
        f.write(build_ffmetadata(pack))

    font = None
    for candidate in (
        "/usr/share/fonts/truetype/dejavu/DejaVuSans.ttf",
        "/usr/share/fonts/truetype/dejavu/DejaVuSans-Bold.ttf",
    ):
        if os.path.exists(candidate):
            font = candidate
            break
    subtitles_filter = f"subtitles='{_escape_filter_path(srt_path)}'"
    if font:
        subtitles_filter += (
            ":force_style='FontName=DejaVu Sans,FontSize=22,"
            "PrimaryColour=&HFFFFFF&,OutlineColour=&H80000000&,BorderStyle=1,Outline=1'"
        )
    _run_ffmpeg(
        [
            "ffmpeg", "-y", "-i", video_path, "-i", ffmetadata_path,
            "-vf", subtitles_filter,
            "-map", "0:v", "-map", "0:a", "-map_metadata", "1",
            "-c:v", "libx264", "-pix_fmt", "yuv420p", "-c:a", "copy",
            final_path,
        ],
        "legendas + capítulos",
    )
    return srt_origin, srt_path


def render_video(manifest: dict, assets_dir: str, out_dir: str, validation: ValidationReport) -> dict:
    """Monta o vídeo: segmentos → concat → música (opcional) → loudnorm → legendas → capítulos."""
    if not shutil.which("ffmpeg"):
        raise RuntimeError("ffmpeg não encontrado no PATH (V12)")
    width, height = manifest["video"]["resolution"]
    tmp_dir = os.path.join(out_dir, ".render-tmp")
    os.makedirs(tmp_dir, exist_ok=True)
    sfx_plan = manifest.get("sfx_plan") or {}
    sfx_by_scene: dict[int, list[dict]] = {}
    for event in sfx_plan.get("events", []):
        if event.get("file"):
            sfx_by_scene.setdefault(int(event.get("scene_index", 0)), []).append(event)

    segments = [
        _build_scene_segment(
            scene,
            item,
            assets_dir,
            tmp_dir,
            width,
            height,
            sfx_by_scene.get(int(scene.get("index", 0)) - 1, []),
        )
        for scene, item in zip(manifest.get("scenes", []), validation.scenes)
    ]

    concat_list = os.path.join(tmp_dir, "segmentos.txt")
    with open(concat_list, "w", encoding="utf-8") as f:
        for segment in segments:
            # Caminhos absolutos: o demuxer concat resolve relativos em
            # relação ao diretório do arquivo de lista, não ao cwd.
            f.write(f"file '{os.path.abspath(segment)}'\n")
    concat_path = os.path.join(tmp_dir, "concat.mp4")
    _run_ffmpeg(
        ["ffmpeg", "-y", "-f", "concat", "-safe", "0", "-i", concat_list,
         "-c", "copy", concat_path],
        "concatenação",
    )

    music_path = _resolve_music_path(manifest, assets_dir)
    if music_path:
        mixed_path = os.path.join(tmp_dir, "mixed.mp4")
        mix_duration = validation.total_duration_sec or sum(
            float(s.get("end_sec", 0)) - float(s.get("start_sec", 0))
            for s in manifest.get("scenes", [])
        )
        _mix_background_music(concat_path, music_path, mixed_path, mix_duration)
        loud_input = mixed_path
    else:
        loud_input = concat_path

    loud_path = os.path.join(tmp_dir, "loud.mp4")
    normalize_loudness(loud_input, loud_path)

    final_path = os.path.join(out_dir, manifest.get("output", {}).get("file", "video_final.mp4"))
    srt_origin, srt_path = _burn_subtitles_and_chapters(
        manifest, validation, assets_dir, tmp_dir, loud_path, final_path
    )
    shutil.rmtree(tmp_dir, ignore_errors=True)
    probe = probe_file(final_path)
    return {
        "output_file": final_path,
        "duration_sec": probe["duration_sec"],
        "resolution": [probe["width"], probe["height"]],
        "srt_origin": srt_origin,
        "srt_file": srt_path,
        "segments": len(segments),
        "music_mixed": bool(music_path),
        "music_file": os.path.basename(music_path) if music_path else None,
    }


def audit_render(manifest: dict, validation: ValidationReport) -> list[dict]:
    """Auditoria da renderização a partir do manifest + validação."""
    pack = manifest.get("pack") or {}
    checks = [
        ("V01", "Pack aprovado (overall_passed=true)",
         (pack.get("compliance") or {}).get("overall_passed") is True),
        ("V06", "Divulgação de IA (ai_disclosure=true)", pack.get("ai_disclosure") is True),
        ("V07", "Capítulos e SRT a partir das durações medidas (ffprobe)",
         validation.valid),
        ("V09", "Motion map aprovado + render com --approve",
         validation.motion_map_approved is not False),
        ("V13", "No máximo 2 clipes de vídeo, cada um ≤ 8 s",
         sum(1 for s in validation.scenes if s.visual_kind == "video") <= MAX_VIDEO_CLIPS
         and all(s.visual_duration_sec <= MAX_VIDEO_CLIP_SEC + 0.1
                 for s in validation.scenes if s.visual_kind == "video")),
        ("V15", "B-roll verificado no timestamp (a verificar pelo humano)",
         False),
    ]
    return [{"id": vid, "item": item, "passed": ok} for vid, item, ok in checks]


def run_muse_render(
    manifest: dict,
    assets_dir: str,
    out_dir: str,
    approve: bool,
    project_root: str,
) -> dict:
    """Valida (sempre) e, com --approve, monta, audita e publica."""
    validation = validate_assets(manifest, assets_dir)
    report: dict = {
        "manifest_version": MANIFEST_VERSION,
        "video": manifest.get("video", {}),
        "approved": approve,
        "validation": {
            "valid": validation.valid,
            "errors": validation.errors,
            "warnings": validation.warnings,
            "motion_map_approved": validation.motion_map_approved,
            "total_duration_sec": validation.total_duration_sec,
            "scenes": [
                {
                    "index": s.index,
                    "narration_file": s.narration_file,
                    "narration_duration_sec": round(s.narration_duration_sec, 2),
                    "narration_origin": "agente (Muse)",
                    "visual_file": s.visual_file,
                    "visual_kind": s.visual_kind,
                    "visual_resolution": [s.visual_width, s.visual_height],
                    "visual_duration_sec": round(s.visual_duration_sec, 2),
                    "visual_origin": "agente (Muse)",
                }
                for s in validation.scenes
            ],
        },
        "rendered": False,
        "output_file": None,
        "audit": [],
        "publish_pack": None,
    }
    if not validation.valid:
        return report
    if not approve:
        return report
    os.makedirs(out_dir, exist_ok=True)
    rendered = render_video(manifest, assets_dir, out_dir, validation)
    report["rendered"] = True
    report["output_file"] = rendered["output_file"]
    report["render"] = rendered
    report["audit"] = audit_render(manifest, validation)
    pack = PromptPack.from_dict(manifest.get("pack") or {})
    publish_pack = build_publish_pack(pack)
    report["publish_pack"] = publish_pack
    with open(os.path.join(out_dir, "publish-pack.json"), "w", encoding="utf-8") as f:
        f.write(json.dumps(publish_pack, indent=2, ensure_ascii=False))
    with open(os.path.join(out_dir, "render-report.json"), "w", encoding="utf-8") as f:
        f.write(json.dumps(report, indent=2, ensure_ascii=False))
    try:
        from dark_video_generator.config import CostsConfig, load_costs_config

        costs = CostsConfig.from_yaml(load_costs_config(os.path.join(project_root, "config", "costs.yaml")))
        append_entry(
            os.path.join(project_root, costs.ledger_rel_path),
            LedgerEntry(
                ts=utcnow_iso(),
                video=str(manifest.get("video", {}).get("title", "")),
                project="dark-video-generator",
                provider="muse-render",
                item="montagem",
                quantity=1.0,
                unit="video",
                unit_price_usd=0.0,
                total_usd=0.0,
                dry_run=False,
                source="manifest v1.0 — mídia gerada pelo agente (Muse), sem tarifa por unidade",
                verified_at="",
            ),
        )
    except (OSError, RuntimeError, FileNotFoundError):
        pass
    return report
