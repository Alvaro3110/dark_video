"""Estágio — produção completa ponta a ponta (v0.5.0).

Orquestra validação de conformidade (V01/V06), checagem de ambiente (V02),
orçamento e estimativas (V10/V17), portão de aprovação (V09), narração
retomável por cena (``narrate``), re-temporização real via ``ffprobe``
(``retime``), visuais retomáveis com prévia V14 e trava de personagem V19
(``visuals_gen``), motion map, plano de SFX, ``render-manifest.json``,
montagem final (``muse_render``) e corte opcional de Shorts 9:16 (``shorts``).
Ver ``specs/PRODUCE.md``.
"""

from __future__ import annotations

import copy
import json
import math
import os
import shutil
from dataclasses import dataclass

from dark_video_generator.config import (
    CostsConfig,
    ElevenLabsConfig,
    GoogleConfig,
    default_costs_path,
    default_providers_path,
    load_costs_config,
    load_env_file,
    load_providers_config,
    load_styles_config,
    validate_style_name,
)
from dark_video_generator.models import Chapter, PromptPack, StoryboardScene
from dark_video_generator.observability import LedgerEntry, append_entry, utcnow_iso
from dark_video_generator.providers.registry import ProviderRegistry, default_registry
from dark_video_generator.stages.design import DesignManual, load_design, validate_design
from dark_video_generator.stages.doctor import check_environment
from dark_video_generator.stages.ingest import validate_or_raise
from dark_video_generator.stages.motion_map import (
    MotionMap,
    build_motion_map,
    motion_map_from_dict,
    motion_map_to_json,
    validate_motion_map,
)
from dark_video_generator.stages.muse_render import (
    build_render_manifest,
    manifest_to_json,
    probe_file,
    run_muse_render,
)
from dark_video_generator.stages.narrate import (
    NarrationExecutionPlan,
    build_narration_plan,
    narration_plan_to_dict,
    resolve_narration_provider,
    synthesize_narration,
)
from dark_video_generator.stages.retime import discover_scene_audio, write_retime_artifacts
from dark_video_generator.stages.sfx import build_sfx_plan, sfx_plan_to_json
from dark_video_generator.stages.shorts import (
    ShortCut,
    cut_srt,
    parse_srt,
    plan_shorts,
    render_shorts,
)
from dark_video_generator.stages.storyboard import build_storyboard
from dark_video_generator.stages.visuals_gen import (
    VisualsExecutionPlan,
    build_visuals_plan,
    generate_visuals,
    visuals_plan_to_dict,
)
from dark_video_generator.stages.word_srt import ffprobe_duration

NL = chr(10)
MOTION_MAP_BLOCK_ERROR = (
    "Motion map não aprovado (V09): passe --approve-motion-map "
    "ou aprove com motion-map --approve antes de produzir."
)


@dataclass
class _ProductionContext:
    pack: PromptPack
    project_root: str
    style: str
    style_prefix: str
    design: DesignManual | None
    design_path: str | None
    readiness: dict
    costs: CostsConfig
    ledger_file: str
    registry: ProviderRegistry
    elevenlabs_config: ElevenLabsConfig
    resolved_provider: str
    narration_plan: NarrationExecutionPlan
    visuals_plan: VisualsExecutionPlan


def _default_styles_path() -> str:
    here = os.path.dirname(os.path.abspath(__file__))
    return os.path.join(here, "..", "..", "..", "config", "styles.yaml")


def _load_styles_and_design(
    project_root: str,
    style: str,
    design_path: str | None,
) -> tuple[str, DesignManual | None]:
    styles_path = os.path.join(project_root, "config", "styles.yaml")
    if not os.path.isfile(styles_path):
        styles_path = _default_styles_path()
    styles = load_styles_config(styles_path)
    validate_style_name(style, styles)
    style_prefix = str((styles.get(style) or {}).get("image_prompt_prefix", ""))
    design = None
    if design_path:
        design = load_design(design_path)
        design_errors = validate_design(design)
        if design_errors:
            raise ValueError("design.md inválido: " + "; ".join(design_errors))
        if design.image_prompt_prefix:
            style_prefix = design.image_prompt_prefix
    return style_prefix, design


def _load_costs_and_ledger(project_root: str) -> tuple[CostsConfig, str]:
    costs_path = os.path.join(project_root, "config", "costs.yaml")
    if not os.path.isfile(costs_path):
        costs_path = default_costs_path()
    try:
        costs = CostsConfig.from_yaml(load_costs_config(costs_path))
    except (FileNotFoundError, RuntimeError):
        costs = CostsConfig()
    ledger_file = (
        costs.ledger_rel_path
        if os.path.isabs(costs.ledger_rel_path)
        else os.path.join(project_root, costs.ledger_rel_path)
    )
    return costs, ledger_file


def _build_registry_and_el_config(
    project_root: str,
    registry: ProviderRegistry | None,
    elevenlabs_config: ElevenLabsConfig | None,
) -> tuple[ProviderRegistry, ElevenLabsConfig]:
    env = dict(os.environ)
    env.update(load_env_file(os.path.join(project_root, ".env")))
    providers_path = os.path.join(project_root, "config", "providers.yaml")
    if not os.path.isfile(providers_path):
        providers_path = default_providers_path()
    try:
        providers_yaml = load_providers_config(providers_path)
    except (FileNotFoundError, RuntimeError):
        providers_yaml = {}
    el_cfg = elevenlabs_config or ElevenLabsConfig.from_env_and_yaml(env, providers_yaml)
    if registry is None:
        google_cfg = GoogleConfig.from_env(env)
        piper_model = (env.get("PIPER_VOICE_MODEL") or "").strip() or None
        registry = default_registry(el_cfg, google_cfg.api_key, piper_model)
    return registry, el_cfg


def _prepare_context(
    pack: PromptPack,
    *,
    project_root: str,
    style: str,
    design_path: str | None,
    provider_pref: str,
    preview_only: bool,
    max_video_clips: int,
    character_ref: str | None,
    registry: ProviderRegistry | None,
    elevenlabs_config: ElevenLabsConfig | None,
) -> _ProductionContext:
    validate_or_raise(pack)
    style_prefix, design = _load_styles_and_design(project_root, style, design_path)
    initial_board = build_storyboard(pack, style_prefix=style_prefix)
    visuals_plan = build_visuals_plan(
        pack,
        initial_board,
        style=style,
        preview_only=preview_only,
        max_video_clips=max_video_clips,
        character_ref=character_ref,
    )
    readiness = check_environment(project_root)
    costs, ledger_file = _load_costs_and_ledger(project_root)
    resolved_registry, el_cfg = _build_registry_and_el_config(
        project_root, registry, elevenlabs_config
    )
    resolved_provider, _ = resolve_narration_provider(provider_pref, resolved_registry)
    narration_plan = build_narration_plan(
        pack,
        provider_name=resolved_provider,
        elevenlabs_config=el_cfg,
        budget_usd=costs.budget_usd,
        naming="muse",
    )
    return _ProductionContext(
        pack=pack,
        project_root=project_root,
        style=style,
        style_prefix=style_prefix,
        design=design,
        design_path=design_path,
        readiness=readiness,
        costs=costs,
        ledger_file=ledger_file,
        registry=resolved_registry,
        elevenlabs_config=el_cfg,
        resolved_provider=resolved_provider,
        narration_plan=narration_plan,
        visuals_plan=visuals_plan,
    )


def _format_dry_run_markdown(
    ctx: _ProductionContext,
    *,
    provider_pref: str,
    music_path: str | None,
    with_shorts: bool,
) -> str:
    nplan = ctx.narration_plan
    vplan = ctx.visuals_plan
    lines = [
        f"# Plano de produção — {ctx.pack.title}",
        "",
        "Plano de produção completa (dry-run): nenhum áudio, imagem ou vídeo foi produzido.",
        "",
        f"- Formato: {ctx.pack.video_type} ({ctx.pack.aspect}) · Cenas: {len(ctx.pack.scenes)}",
        f"- Estilo visual: {ctx.style}" + (f" (design: {ctx.design_path})" if ctx.design_path else ""),
        f"- Provedor de narração ({provider_pref}): {ctx.resolved_provider}",
        f"- Custo estimado de narração: US$ {nplan.estimated_cost_usd:.2f} "
        f"(orçamento V17: US$ {ctx.costs.budget_usd:.2f})",
        f"- Visuais planejados: {len(vplan.tasks)} "
        f"(prévia V14: {'sim' if vplan.preview_only else 'não'}; "
        f"máx. clipes V13: {vplan.max_video_clips})",
        f"- Referência de personagem (V19): {vplan.character_ref or '(não informada)'}",
        f"- Trilha musical (V08): {music_path or '(não informada)'}",
        f"- Shorts 9:16 opcionais: {'sim' if with_shorts else 'não'}",
        f"- Prontidão do ambiente: narração={'sim' if ctx.readiness.get('ready_for_narration') else 'não'}, "
        f"visuais={'sim' if ctx.readiness.get('ready_for_visuals') else 'não'}, "
        f"render={'sim' if ctx.readiness.get('ready_for_render') else 'não'}",
        "",
    ]
    if nplan.budget_exceeded:
        lines.append(
            f"- V17: estimativa US$ {nplan.estimated_cost_usd:.2f} acima do orçamento "
            f"US$ {ctx.costs.budget_usd:.2f} — execução real exige --approve."
        )
        lines.append("")
    return NL.join(lines)


def _execute_dry_run(
    ctx: _ProductionContext,
    out_dir: str,
    *,
    provider_pref: str,
    music_path: str | None,
    with_shorts: bool,
) -> dict:
    os.makedirs(out_dir, exist_ok=True)
    plan_json_path = os.path.join(out_dir, "produce-plan.json")
    plan_md_path = os.path.join(out_dir, "produce-plan.md")
    plan_payload = {
        "ok": True,
        "dry_run": True,
        "produced": False,
        "rendered": False,
        "title": ctx.pack.title,
        "video_type": ctx.pack.video_type,
        "aspect": ctx.pack.aspect,
        "style": ctx.style,
        "design_path": ctx.design_path,
        "provider_pref": provider_pref,
        "resolved_provider": ctx.resolved_provider,
        "estimated_cost_usd": ctx.narration_plan.estimated_cost_usd,
        "budget_usd": ctx.costs.budget_usd,
        "budget_exceeded": ctx.narration_plan.budget_exceeded,
        "readiness": ctx.readiness,
        "narration_plan": narration_plan_to_dict(ctx.narration_plan),
        "visuals_plan": visuals_plan_to_dict(ctx.visuals_plan),
        "music_path": music_path,
        "with_shorts": with_shorts,
    }
    with open(plan_json_path, "w", encoding="utf-8") as f:
        f.write(json.dumps(plan_payload, indent=2, ensure_ascii=False))
    with open(plan_md_path, "w", encoding="utf-8") as f:
        f.write(
            _format_dry_run_markdown(
                ctx,
                provider_pref=provider_pref,
                music_path=music_path,
                with_shorts=with_shorts,
            )
        )
    try:
        nplan = ctx.narration_plan
        unit_price = (
            round(nplan.estimated_cost_usd / nplan.total_chars, 6)
            if nplan.total_chars > 0
            else 0.0
        )
        append_entry(
            ctx.ledger_file,
            LedgerEntry(
                ts=utcnow_iso(),
                video=ctx.pack.title,
                project="dark-video-generator",
                provider=ctx.resolved_provider,
                item="produce-plano",
                quantity=float(nplan.total_chars),
                unit="caracteres",
                unit_price_usd=unit_price,
                total_usd=nplan.estimated_cost_usd,
                dry_run=True,
                source="produce dry-run (estimativa)",
                verified_at=nplan.verified_at,
            ),
        )
    except OSError:
        pass
    return {
        "ok": True,
        "dry_run": True,
        "produced": False,
        "rendered": False,
        "video_file": None,
        "readiness": ctx.readiness,
        "estimated_cost_usd": ctx.narration_plan.estimated_cost_usd,
        "budget_usd": ctx.costs.budget_usd,
        "budget_exceeded": ctx.narration_plan.budget_exceeded,
        "plan_json": plan_json_path,
        "plan_md": plan_md_path,
    }


def _check_motion_map_gate(
    pack: PromptPack,
    motion_map_path: str | None,
    approve_motion_map: bool,
    preview_only: bool,
) -> tuple[MotionMap | None, dict | None]:
    if preview_only:
        return None, None
    loaded_mm: MotionMap | None = None
    if motion_map_path:
        with open(motion_map_path, encoding="utf-8") as f:
            loaded_mm = motion_map_from_dict(json.load(f))
        errors = validate_motion_map(loaded_mm, pack)
        if errors:
            raise ValueError("Motion map inválido: " + "; ".join(errors))
        if not loaded_mm.approved and not approve_motion_map:
            return None, {
                "ok": False,
                "blocked": True,
                "rendered": False,
                "error": MOTION_MAP_BLOCK_ERROR,
            }
        return loaded_mm, None
    if not approve_motion_map:
        return None, {
            "ok": False,
            "blocked": True,
            "rendered": False,
            "error": MOTION_MAP_BLOCK_ERROR,
        }
    return None, None


def _run_resumable_narration(
    ctx: _ProductionContext,
    assets_dir: str,
    *,
    provider_pref: str,
    force: bool,
    measure_fn,
) -> dict:
    scene_count = len(ctx.pack.scenes)
    existing = discover_scene_audio(assets_dir, scene_count)
    target_scenes = (
        list(range(1, scene_count + 1))
        if force
        else [idx + 1 for idx, path in enumerate(existing) if path is None]
    )
    reused_scenes = [
        idx + 1 for idx, path in enumerate(existing) if (idx + 1) not in target_scenes and path is not None
    ]
    synthesized_reports: list[dict] = []
    used_provider = "reused"

    if target_scenes:
        prov_name, provider = resolve_narration_provider(provider_pref, ctx.registry)
        used_provider = prov_name
        for scene_num in target_scenes:
            scene_plan = build_narration_plan(
                ctx.pack,
                provider_name=prov_name,
                elevenlabs_config=ctx.elevenlabs_config,
                budget_usd=ctx.costs.budget_usd,
                scene_number=scene_num,
                naming="muse",
            )
            old_path = existing[scene_num - 1]
            res = synthesize_narration(
                scene_plan,
                assets_dir,
                provider=provider,
                approve=True,
                ledger_path=ctx.ledger_file,
                measure_fn=measure_fn,
            )
            new_path = res["files"][0]["path"]
            if (
                force
                and old_path
                and os.path.abspath(old_path) != os.path.abspath(new_path)
                and os.path.isfile(old_path)
            ):
                os.remove(old_path)
            synthesized_reports.append(res)

    final_audios = discover_scene_audio(assets_dir, scene_count)
    return {
        "provider": used_provider,
        "total_scenes": scene_count,
        "synthesized_scenes": target_scenes,
        "reused_scenes": reused_scenes,
        "files": [
            {
                "scene_number": idx + 1,
                "path": path,
                "reused": (idx + 1) in reused_scenes,
            }
            for idx, path in enumerate(final_audios)
        ],
        "runs": synthesized_reports,
    }


def _run_retime_step(
    ctx: _ProductionContext,
    assets_dir: str,
    retime_dir: str,
    measure_fn,
) -> tuple[dict, PromptPack]:
    retime_res = write_retime_artifacts(
        ctx.pack,
        assets_dir,
        retime_dir,
        style_prefix=ctx.style_prefix,
        config=ctx.elevenlabs_config,
        measure_fn=measure_fn,
    )
    retimed_pack = PromptPack.from_dict(retime_res["retimed_pack"])
    word_srt_path = os.path.join(assets_dir, "legenda-palavras.srt")
    narr_srt_path = os.path.join(assets_dir, "narracao.srt")
    retimed_srt_src = retime_res["artifacts"]["narracao-retimada.srt"]
    if not os.path.isfile(word_srt_path) and not os.path.isfile(narr_srt_path):
        shutil.copyfile(retimed_srt_src, narr_srt_path)
    return retime_res, retimed_pack


def _clamp_motion_map(motion_map: MotionMap, storyboard: list[StoryboardScene]) -> None:
    by_idx = {s.scene_index: s for s in storyboard}
    for m_scene in motion_map.scenes:
        sb = by_idx.get(m_scene.scene_index)
        if sb is None:
            continue
        old_start = float(m_scene.start_sec)
        old_end = float(m_scene.end_sec)
        old_dur = old_end - old_start
        new_start = float(sb.start_sec)
        new_end = float(sb.end_sec)
        new_dur = new_end - new_start
        needs_remap = (
            abs(old_start - new_start) > 0.001
            or abs(old_end - new_end) > 0.001
        )
        max_at = round(max(new_start, new_end - 0.001), 3)
        for ev in m_scene.events:
            if needs_remap:
                frac = (ev.at_sec - old_start) / old_dur if old_dur > 0.0 else 0.0
                frac = min(max(frac, 0.0), 0.999)
                ev.at_sec = round(new_start + frac * new_dur, 3)
                if ev.kind == "camera":
                    ev.duration_sec = round(max(new_dur, 1.0), 3)
            if ev.at_sec < new_start:
                ev.at_sec = new_start
            elif ev.at_sec >= new_end:
                ev.at_sec = max_at
        m_scene.start_sec = new_start
        m_scene.end_sec = new_end
        m_scene.events.sort(key=lambda e: (e.at_sec, e.kind))


def _prepare_motion_map(
    retimed_pack: PromptPack,
    storyboard: list[StoryboardScene],
    loaded_mm: MotionMap | None,
    approve_motion_map: bool,
) -> MotionMap:
    if loaded_mm is not None:
        motion_map = loaded_mm
    else:
        motion_map = build_motion_map(retimed_pack, storyboard)
    _clamp_motion_map(motion_map, storyboard)
    if approve_motion_map:
        motion_map.approved = True
        motion_map.approved_at = utcnow_iso()
    errors = validate_motion_map(motion_map, retimed_pack)
    if errors:
        raise ValueError("Motion map inválido após retime: " + "; ".join(errors))
    return motion_map


def _build_and_write_manifest(
    ctx: _ProductionContext,
    retimed_pack: PromptPack,
    storyboard: list[StoryboardScene],
    motion_map: MotionMap,
    out_dir: str,
    pack_dict: dict,
    character_ref: str | None,
    music_path: str | None,
) -> tuple[dict, dict[str, str]]:
    sfx_plan = build_sfx_plan(
        retimed_pack,
        motion_map=motion_map,
        sfx_dir=os.path.join(ctx.project_root, "assets", "sfx"),
    )
    manifest = build_render_manifest(
        retimed_pack,
        storyboard,
        motion_map=motion_map,
        sfx_plan=sfx_plan,
        style=ctx.style,
        design=ctx.design,
        pack_dict=pack_dict,
    )
    norm_ref = (character_ref or "").strip()
    if norm_ref:
        manifest["channel"]["character_ref"] = norm_ref
    if music_path:
        if not os.path.isfile(music_path):
            raise FileNotFoundError(f"Arquivo de música não encontrado: {music_path}")
        manifest["music"]["file"] = os.path.abspath(music_path)

    motion_map_path = os.path.join(out_dir, "motion-map.json")
    sfx_plan_path = os.path.join(out_dir, "sfx-plan.json")
    manifest_path = os.path.join(out_dir, "render-manifest.json")
    with open(motion_map_path, "w", encoding="utf-8") as f:
        f.write(motion_map_to_json(motion_map))
    with open(sfx_plan_path, "w", encoding="utf-8") as f:
        f.write(sfx_plan_to_json(sfx_plan))
    with open(manifest_path, "w", encoding="utf-8") as f:
        f.write(manifest_to_json(manifest))
    return manifest, {
        "motion_map_json": motion_map_path,
        "sfx_plan_json": sfx_plan_path,
        "manifest_json": manifest_path,
    }


def _read_srt_text(assets_dir: str, retime_dir: str) -> str:
    for candidate in (
        os.path.join(assets_dir, "legenda-palavras.srt"),
        os.path.join(assets_dir, "narracao.srt"),
        os.path.join(retime_dir, "narracao-retimada.srt"),
    ):
        if os.path.isfile(candidate):
            with open(candidate, encoding="utf-8") as f:
                text = f.read()
            if text.strip():
                return text
    return ""


def _run_shorts_step(
    retimed_pack: PromptPack,
    final_video: str,
    assets_dir: str,
    retime_dir: str,
    shorts_dir: str,
    actual_dur: float,
) -> dict:
    dedup_chapters: list[Chapter] = []
    last_start = -1.0
    for ch in retimed_pack.chapters:
        st = float(ch.start_sec)
        if st < 0.0 or st >= actual_dur or st <= last_start:
            continue
        dedup_chapters.append(ch)
        last_start = st
    if not dedup_chapters:
        return {"video": final_video, "shorts": [], "ok": True}

    shorts_pack = copy.copy(retimed_pack)
    shorts_pack.chapters = dedup_chapters
    shorts_pack.duration_min = max(1, math.ceil(actual_dur / 60.0))

    srt_text = _read_srt_text(assets_dir, retime_dir)
    raw_cuts = plan_shorts(shorts_pack, srt_text)
    cues = parse_srt(srt_text) if srt_text.strip() else []
    cuts: list[ShortCut] = []
    for cut in raw_cuts:
        if cut.start_sec >= actual_dur:
            continue
        end_sec = min(cut.end_sec, actual_dur)
        dur_sec = end_sec - cut.start_sec
        if dur_sec < 0.5:
            continue
        if cues and not cut_srt(cues, cut.start_sec, end_sec).strip():
            continue
        cuts.append(
            ShortCut(
                index=len(cuts),
                chapter=cut.chapter,
                title=cut.title,
                start_sec=cut.start_sec,
                end_sec=end_sec,
                duration_sec=dur_sec,
                hook=cut.hook,
                split_mid_sentence=cut.split_mid_sentence,
            )
        )
    if not cuts:
        return {"video": final_video, "shorts": [], "ok": True}
    report = render_shorts(cuts, final_video, srt_text, shorts_dir)
    report_path = os.path.join(shorts_dir, "shorts-report.json")
    with open(report_path, "w", encoding="utf-8") as f:
        f.write(json.dumps(report, indent=2, ensure_ascii=False))
    return report


def run_production(
    pack: PromptPack,
    out_dir: str,
    *,
    project_root: str,
    style: str = "documentary-illustrated",
    design_path: str | None = None,
    provider_pref: str = "auto",
    approve: bool = False,
    approve_motion_map: bool = False,
    motion_map_path: str | None = None,
    music_path: str | None = None,
    character_ref: str | None = None,
    preview_only: bool = False,
    max_video_clips: int = 0,
    with_shorts: bool = False,
    force: bool = False,
    registry: ProviderRegistry | None = None,
    elevenlabs_config: ElevenLabsConfig | None = None,
    measure_fn=ffprobe_duration,
) -> dict:
    """Executa o pipeline completo de ponta a ponta (dry-run sem approve)."""
    ctx = _prepare_context(
        pack,
        project_root=project_root,
        style=style,
        design_path=design_path,
        provider_pref=provider_pref,
        preview_only=preview_only,
        max_video_clips=max_video_clips,
        character_ref=character_ref,
        registry=registry,
        elevenlabs_config=elevenlabs_config,
    )
    if not approve:
        return _execute_dry_run(
            ctx,
            out_dir,
            provider_pref=provider_pref,
            music_path=music_path,
            with_shorts=with_shorts,
        )

    loaded_mm, blocked = _check_motion_map_gate(
        pack, motion_map_path, approve_motion_map, preview_only
    )
    if blocked is not None:
        return blocked
    if not preview_only and music_path and not os.path.isfile(music_path):
        raise FileNotFoundError(f"Arquivo de música não encontrado: {music_path}")

    assets_dir = os.path.join(out_dir, "assets")
    retime_dir = os.path.join(out_dir, "retime")
    final_dir = os.path.join(out_dir, "final")
    os.makedirs(assets_dir, exist_ok=True)
    os.makedirs(retime_dir, exist_ok=True)
    os.makedirs(final_dir, exist_ok=True)

    narr_res = _run_resumable_narration(
        ctx, assets_dir, provider_pref=provider_pref, force=force, measure_fn=measure_fn
    )
    retime_res, retimed_pack = _run_retime_step(ctx, assets_dir, retime_dir, measure_fn)

    storyboard = build_storyboard(retimed_pack, style_prefix=ctx.style_prefix)
    retimed_visuals_plan = build_visuals_plan(
        retimed_pack,
        storyboard,
        style=style,
        preview_only=preview_only,
        max_video_clips=max_video_clips,
        character_ref=character_ref,
    )
    vis_res = generate_visuals(
        retimed_visuals_plan,
        assets_dir,
        image_provider=ctx.registry.get("image"),
        video_provider=ctx.registry.get("video"),
        approve=True,
        force=force,
        ledger_path=ctx.ledger_file,
    )
    if preview_only:
        return {
            "ok": True,
            "dry_run": False,
            "produced": True,
            "preview_only": True,
            "rendered": False,
            "video_file": None,
            "assets_dir": assets_dir,
            "visuals": vis_res,
            "note": "Prévia V14 concluída (até 3 cenas). Revise antes de rodar sem --preview-only.",
        }

    motion_map = _prepare_motion_map(
        retimed_pack, storyboard, loaded_mm, approve_motion_map
    )
    manifest, contract_paths = _build_and_write_manifest(
        ctx,
        retimed_pack,
        storyboard,
        motion_map,
        out_dir,
        retime_res["retimed_pack"],
        character_ref,
        music_path,
    )
    render_report = run_muse_render(
        manifest, assets_dir, final_dir, approve=True, project_root=project_root
    )
    if render_report.get("rendered") is not True:
        errors = (render_report.get("validation") or {}).get("errors") or []
        detail = "; ".join(errors) if errors else "renderização não concluída"
        raise RuntimeError(f"Falha na montagem final (muse-render): {detail}")

    final_video = str(render_report["output_file"])
    shorts_res: dict | None = None
    if with_shorts and retimed_pack.video_type != "shorts":
        actual_dur = float(
            (render_report.get("render") or {}).get("duration_sec")
            or probe_file(final_video)["duration_sec"]
        )
        shorts_res = _run_shorts_step(
            retimed_pack,
            final_video,
            assets_dir,
            retime_dir,
            os.path.join(out_dir, "shorts"),
            actual_dur,
        )

    report_json_path = os.path.join(out_dir, "produce-report.json")
    result = {
        "ok": True,
        "dry_run": False,
        "produced": True,
        "rendered": True,
        "video_file": final_video,
        "publish_pack_file": os.path.join(final_dir, "publish-pack.json"),
        "render_report": render_report,
        "narration": narr_res,
        "retime": retime_res,
        "visuals": vis_res,
        "shorts": shorts_res,
        "report_json": report_json_path,
        **contract_paths,
    }
    with open(report_json_path, "w", encoding="utf-8") as f:
        f.write(json.dumps(result, indent=2, ensure_ascii=False))
    return result
