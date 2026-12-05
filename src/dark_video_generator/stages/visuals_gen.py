"""Estágio — geração de visuais cena a cena (Google Imagen + Google Veo).

Constrói o plano de ativos visuais por cena (``cenaNN.png`` / ``cenaNN.mp4``)
aplicando os guardrails V03 (ativos licenciados/originais), V09 (``--approve``
e dry-run honesto), V13 (stills-first: no máximo 2 clipes de vídeo de até 8 s),
V14 (``preview_only`` com até 3 cenas para trava de estilo) e V19 (referência
visual de personagem travado passada como ``image_bytes`` ao ``VideoProvider``).
Ver ``specs/VISUALS_GEN.md``.
"""

from __future__ import annotations

import json
import os
from dataclasses import dataclass

from dark_video_generator.models import PromptPack, StoryboardScene
from dark_video_generator.observability.cost_ledger import LedgerEntry, append_entry, utcnow_iso

NL = chr(10)
MAX_VIDEO_CLIPS = 2
MAX_VIDEO_CLIP_SEC = 8
MIN_VIDEO_CLIP_SEC = 4
PREVIEW_SCENE_LIMIT = 3
CHARACTER_REF_PREFIX = (
    "Manter exatamente o mesmo personagem da referência "
    "(mesmo rosto, cabelo, roupa e traço em todas as cenas)."
)


@dataclass
class SceneVisualTask:
    scene_index: int
    scene_number: int
    filename: str
    kind: str
    prompt: str
    aspect_ratio: str
    duration_sec: int


@dataclass
class VisualsExecutionPlan:
    title: str
    style: str
    aspect_ratio: str
    preview_only: bool
    max_video_clips: int
    character_ref: str | None
    tasks: list[SceneVisualTask]


def _normalize_character_ref(character_ref: str | None) -> str | None:
    if character_ref is None:
        return None
    cleaned = str(character_ref).strip()
    return cleaned or None


def _compose_scene_prompt(base_prompt: str, has_ref_file: bool) -> str:
    clean_prompt = (base_prompt or "").strip()
    if not has_ref_file:
        return clean_prompt
    if clean_prompt.startswith("Manter exatamente o mesmo personagem da referência"):
        return clean_prompt
    if clean_prompt:
        return f"{CHARACTER_REF_PREFIX} {clean_prompt}"
    return CHARACTER_REF_PREFIX


def build_visuals_plan(
    pack: PromptPack,
    storyboard: list[StoryboardScene],
    *,
    style: str = "documentary-illustrated",
    preview_only: bool = False,
    max_video_clips: int = 0,
    character_ref: str | None = None,
) -> VisualsExecutionPlan:
    """Constrói o plano de execução visual por cena respeitando V13, V14 e V19."""
    if isinstance(max_video_clips, bool) or not (0 <= max_video_clips <= MAX_VIDEO_CLIPS):
        raise ValueError(
            f"V13: max_video_clips deve estar entre 0 e {MAX_VIDEO_CLIPS} "
            f"(recebido: {max_video_clips})"
        )
    normalized_ref = _normalize_character_ref(character_ref)
    has_ref_file = bool(normalized_ref and os.path.isfile(normalized_ref))
    aspect_ratio = "9:16" if pack.video_type == "shorts" else "16:9"
    total_scenes = len(storyboard)
    selected = list(storyboard[:PREVIEW_SCENE_LIMIT]) if preview_only else list(storyboard)

    tasks: list[SceneVisualTask] = []
    for item in selected:
        num = item.scene_index + 1
        is_opening = item.scene_index == 0 and max_video_clips >= 1
        is_closing = item.scene_index == total_scenes - 1 and max_video_clips >= 2
        is_video = (
            not preview_only
            and max_video_clips > 0
            and total_scenes > 1
            and (is_opening or is_closing)
        )
        if is_video:
            kind = "video"
            filename = f"cena{num:02d}.mp4"
            duration_sec = min(
                MAX_VIDEO_CLIP_SEC, max(MIN_VIDEO_CLIP_SEC, int(round(item.duration_sec)))
            )
        else:
            kind = "image"
            filename = f"cena{num:02d}.png"
            duration_sec = 0
        tasks.append(
            SceneVisualTask(
                scene_index=item.scene_index,
                scene_number=num,
                filename=filename,
                kind=kind,
                prompt=_compose_scene_prompt(item.image_prompt, has_ref_file),
                aspect_ratio=aspect_ratio,
                duration_sec=duration_sec,
            )
        )

    return VisualsExecutionPlan(
        title=pack.title,
        style=style,
        aspect_ratio=aspect_ratio,
        preview_only=bool(preview_only),
        max_video_clips=max_video_clips,
        character_ref=normalized_ref,
        tasks=tasks,
    )


def visuals_plan_to_dict(plan: VisualsExecutionPlan) -> dict:
    """Serializa o plano de execução visual em dicionário compatível com JSON."""
    return {
        "title": plan.title,
        "style": plan.style,
        "aspect_ratio": plan.aspect_ratio,
        "preview_only": plan.preview_only,
        "max_video_clips": plan.max_video_clips,
        "character_ref": plan.character_ref,
        "total_tasks": len(plan.tasks),
        "image_tasks": sum(1 for task in plan.tasks if task.kind == "image"),
        "video_tasks": sum(1 for task in plan.tasks if task.kind == "video"),
        "tasks": [
            {
                "scene_index": task.scene_index,
                "scene_number": task.scene_number,
                "filename": task.filename,
                "kind": task.kind,
                "prompt": task.prompt,
                "aspect_ratio": task.aspect_ratio,
                "duration_sec": task.duration_sec,
            }
            for task in plan.tasks
        ],
    }


def visuals_plan_to_markdown(plan: VisualsExecutionPlan, *, dry_run: bool = True) -> str:
    """Formata o plano de visuais em Markdown legível (dry-run honesto)."""
    lines = [f"# Plano de visuais — {plan.title}", ""]
    if dry_run:
        lines.append("Plano de visuais (dry-run): nenhuma imagem ou vídeo foi produzido.")
    else:
        lines.append("Execução aprovada (--approve): produção de visuais autorizada (V09).")
    image_count = sum(1 for task in plan.tasks if task.kind == "image")
    video_count = sum(1 for task in plan.tasks if task.kind == "video")
    lines += [
        "",
        f"- Estilo: {plan.style}",
        f"- Proporção: {plan.aspect_ratio}",
        f"- Modo prévia (V14): {'sim (até 3 cenas)' if plan.preview_only else 'não (conjunto completo)'}",
        f"- Máximo de clipes de vídeo (V13): {plan.max_video_clips} (até {MAX_VIDEO_CLIP_SEC} s cada)",
        f"- Referência de personagem (V19): {plan.character_ref or '(não informada)'}",
        f"- Ativos planejados: {len(plan.tasks)} ({image_count} imagem(ns), {video_count} vídeo(s))",
        "",
    ]
    for task in plan.tasks:
        lines.append(f"## Cena {task.scene_number:02d} — {task.filename} ({task.kind})")
        lines.append("")
        lines.append(f"- Tipo: {task.kind}")
        lines.append(f"- Proporção: {task.aspect_ratio}")
        if task.kind == "video":
            lines.append(f"- Duração do clipe (V13): {task.duration_sec} s")
        lines.append(f"- Prompt: {task.prompt}")
        lines.append("")
    return NL.join(lines)


def _check_providers(
    plan: VisualsExecutionPlan,
    out_dir: str,
    *,
    image_provider: object | None,
    video_provider: object | None,
    force: bool,
) -> None:
    needs_image = any(
        task.kind == "image" and (force or not os.path.isfile(os.path.join(out_dir, task.filename)))
        for task in plan.tasks
    )
    if needs_image and (
        image_provider is None or not image_provider.is_available()  # type: ignore[attr-defined]
    ):
        raise RuntimeError(
            "Provedor de imagem indisponível: configure GOOGLE_API_KEY no .env "
            "(nunca no código) — nenhuma imagem foi produzida."
        )
    needs_video = any(
        task.kind == "video" and (force or not os.path.isfile(os.path.join(out_dir, task.filename)))
        for task in plan.tasks
    )
    if needs_video and (
        video_provider is None or not video_provider.is_available()  # type: ignore[attr-defined]
    ):
        raise RuntimeError(
            "Provedor de vídeo indisponível: configure GOOGLE_API_KEY no .env "
            "(nunca no código) — nenhum vídeo foi produzido."
        )


def _load_character_ref_bytes(character_ref: str | None) -> bytes | None:
    if not character_ref or not os.path.isfile(character_ref):
        return None
    with open(character_ref, "rb") as f:
        data = f.read()
    return data if data else None


def _extract_asset_bytes(response: object, field_name: str, kind: str, scene_number: int) -> bytes:
    if not isinstance(response, dict):
        raise RuntimeError(
            f"Provedor de {kind} devolveu resposta inválida na cena {scene_number}."
        )
    raw = response.get(field_name)
    if not isinstance(raw, (bytes, bytearray)) or not raw:
        raise RuntimeError(
            f"Provedor de {kind} não devolveu {field_name} válidos na cena {scene_number}."
        )
    return bytes(raw)


def _synthesize_task(
    task: SceneVisualTask,
    dest: str,
    *,
    image_provider: object | None,
    video_provider: object | None,
    ref_bytes: bytes | None,
) -> int:
    if task.kind == "video":
        resp = video_provider.synthesize(  # type: ignore[union-attr]
            task.prompt,
            dry_run=False,
            aspect_ratio=task.aspect_ratio,
            duration_sec=task.duration_sec,
            image_bytes=ref_bytes,
        )
        data = _extract_asset_bytes(resp, "video_bytes", "vídeo", task.scene_number)
    else:
        resp = image_provider.synthesize(  # type: ignore[union-attr]
            task.prompt,
            dry_run=False,
            aspect_ratio=task.aspect_ratio,
        )
        data = _extract_asset_bytes(resp, "image_bytes", "imagem", task.scene_number)
    with open(dest, "wb") as f:
        f.write(data)
    return len(data)


def _record_dry_run_ledger(ledger_path: str, plan: VisualsExecutionPlan) -> None:
    append_entry(
        ledger_path,
        LedgerEntry(
            ts=utcnow_iso(),
            video=plan.title,
            project="dark-video-generator",
            provider="image",
            item="visuais-plano",
            quantity=float(len(plan.tasks)),
            unit="ativos",
            unit_price_usd=None,
            total_usd=0.0,
            price_unverified=True,
            dry_run=True,
            source="cloud.google.com (Imagen/Veo) — conferir antes de gastar",
            verified_at="",
        ),
    )


def _record_produced_ledger(ledger_path: str, plan: VisualsExecutionPlan, files: list[dict]) -> None:
    new_images = sum(1 for item in files if item["produced"] and item["kind"] == "image")
    new_videos = sum(1 for item in files if item["produced"] and item["kind"] == "video")
    now = utcnow_iso()
    if new_images > 0:
        append_entry(
            ledger_path,
            LedgerEntry(
                ts=now,
                video=plan.title,
                project="dark-video-generator",
                provider="image",
                item="imagens-produzidas",
                quantity=float(new_images),
                unit="imagens",
                unit_price_usd=None,
                total_usd=0.0,
                price_unverified=True,
                dry_run=False,
                source="cloud.google.com (Imagen) — conferir antes de gastar",
                verified_at="",
            ),
        )
    if new_videos > 0:
        append_entry(
            ledger_path,
            LedgerEntry(
                ts=now,
                video=plan.title,
                project="dark-video-generator",
                provider="video",
                item="videos-produzidos",
                quantity=float(new_videos),
                unit="videos",
                unit_price_usd=None,
                total_usd=0.0,
                price_unverified=True,
                dry_run=False,
                source="cloud.google.com (Veo) — conferir antes de gastar",
                verified_at="",
            ),
        )


def generate_visuals(
    plan: VisualsExecutionPlan,
    out_dir: str,
    *,
    image_provider: object | None,
    video_provider: object | None = None,
    approve: bool = False,
    force: bool = False,
    ledger_path: str | None = None,
) -> dict:
    """Executa o plano visual: dry-run sem ``approve``; síntese idempotente com ``approve``."""
    os.makedirs(out_dir, exist_ok=True)
    plan_json_path = os.path.join(out_dir, "visuals-gen-plan.json")
    plan_md_path = os.path.join(out_dir, "visuals-gen-plan.md")
    with open(plan_json_path, "w", encoding="utf-8") as f:
        f.write(json.dumps(visuals_plan_to_dict(plan), indent=2, ensure_ascii=False))
    with open(plan_md_path, "w", encoding="utf-8") as f:
        f.write(visuals_plan_to_markdown(plan, dry_run=not approve))

    if not approve:
        if ledger_path:
            _record_dry_run_ledger(ledger_path, plan)
        return {
            "ok": True,
            "dry_run": True,
            "produced": False,
            "preview_only": plan.preview_only,
            "files": [],
            "plan_json": plan_json_path,
            "plan_md": plan_md_path,
        }

    _check_providers(
        plan,
        out_dir,
        image_provider=image_provider,
        video_provider=video_provider,
        force=force,
    )
    ref_bytes = _load_character_ref_bytes(plan.character_ref)

    files: list[dict] = []
    for task in plan.tasks:
        dest = os.path.join(out_dir, task.filename)
        if os.path.isfile(dest) and not force:
            files.append(
                {
                    "scene_index": task.scene_index,
                    "scene_number": task.scene_number,
                    "filename": task.filename,
                    "kind": task.kind,
                    "path": dest,
                    "aspect_ratio": task.aspect_ratio,
                    "duration_sec": task.duration_sec,
                    "bytes": os.path.getsize(dest),
                    "reused": True,
                    "produced": False,
                }
            )
            continue
        written = _synthesize_task(
            task,
            dest,
            image_provider=image_provider,
            video_provider=video_provider,
            ref_bytes=ref_bytes,
        )
        files.append(
            {
                "scene_index": task.scene_index,
                "scene_number": task.scene_number,
                "filename": task.filename,
                "kind": task.kind,
                "path": dest,
                "aspect_ratio": task.aspect_ratio,
                "duration_sec": task.duration_sec,
                "bytes": written,
                "reused": False,
                "produced": True,
            }
        )

    any_new_produced = any(item["produced"] for item in files)
    if ledger_path:
        _record_produced_ledger(ledger_path, plan, files)

    report_json_path = os.path.join(out_dir, "visuals-report.json")
    report = {
        "ok": True,
        "dry_run": False,
        "produced": any_new_produced,
        "preview_only": plan.preview_only,
        "title": plan.title,
        "style": plan.style,
        "aspect_ratio": plan.aspect_ratio,
        "max_video_clips": plan.max_video_clips,
        "character_ref": plan.character_ref,
        "reused_count": sum(1 for item in files if item["reused"]),
        "produced_count": sum(1 for item in files if item["produced"]),
        "files": files,
        "plan_json": plan_json_path,
        "plan_md": plan_md_path,
        "report_json": report_json_path,
    }
    with open(report_json_path, "w", encoding="utf-8") as f:
        f.write(json.dumps(report, indent=2, ensure_ascii=False))
    return report
