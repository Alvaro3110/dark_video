"""Orquestração do pipeline (ordem fixa, dry-run por padrão).

Ordem: story-selection (opcional, etapa 0) → ingest → storyboard →
narration → visuals → music → assembly → publish.
Em dry-run, nenhum estágio chama API real e nenhum vídeo é produzido:
os artefatos são planos, manifestos e estimativas. Sem ``--approve``,
os estágios de montagem e publicação ficam bloqueados (V09).
"""

from __future__ import annotations

import json
import os

from dark_video_generator.config import (
    CostsConfig,
    ElevenLabsConfig,
    load_costs_config,
    load_env_file,
    load_providers_config,
    load_styles_config,
    validate_style_name,
)
from dark_video_generator.models import PipelineResult, PromptPack, StageResult
from dark_video_generator.observability import (
    CostTracker,
    LedgerEntry,
    MetricsCollector,
    append_entry,
    check_budget,
    estimate_elevenlabs_cost,
    get_logger,
    ledger_path,
    rate_is_stale,
    utcnow_iso,
)
from dark_video_generator.providers.registry import ProviderRegistry, default_registry
from dark_video_generator.stages import (
    build_assembly_script,
    build_broll_checks,
    build_code_animation,
    build_ffmetadata,
    build_motion_map,
    build_publish_pack,
    build_render_manifest,
    build_sfx_plan,
    build_storyboard,
    chunk_narration,
    estimate_word_timings,
    build_word_srt,
    generate_srt,
    is_self_contained,
    load_design,
    load_notebook,
    manifest_to_json,
    motion_map_to_json,
    motion_map_to_markdown,
    music_manifest,
    plan_visuals,
    select_story,
    sfx_plan_to_json,
    storyboard_to_markdown,
    validate_design,
    validate_motion_map,
    word_srt_note,
)
from dark_video_generator.stages.ingest import validate_or_raise
from dark_video_generator.stages.music import music_manifest as _music_manifest
from dark_video_generator.stages.narration import narration_plan_markdown
from dark_video_generator.stages.visuals import visuals_plan_markdown
from dark_video_generator.stages.assembly import assembly_plan_markdown

STAGE_ORDER = ["story-selection", "ingest", "storyboard", "motion-map", "narration", "visuals", "music", "sfx", "assembly", "publish"]

logger = get_logger(__name__)


def _write(out_dir: str, name: str, content: str) -> str:
    os.makedirs(out_dir, exist_ok=True)
    path = os.path.join(out_dir, name)
    with open(path, "w", encoding="utf-8") as f:
        f.write(content)
    return path


class Pipeline:
    def __init__(
        self,
        registry: ProviderRegistry | None = None,
        elevenlabs_config: ElevenLabsConfig | None = None,
    ) -> None:
        self.registry = registry or default_registry(elevenlabs_config)
        self.elevenlabs_config = elevenlabs_config or ElevenLabsConfig()
        self.costs = CostTracker()
        self.metrics = MetricsCollector()

    def run(
        self,
        pack: PromptPack,
        out_dir: str,
        dry_run: bool = True,
        approve: bool = False,
        style: str = "documentary-illustrated",
        story_candidates: list | None = None,
        design_path: str | None = None,
        aprendizado_path: str | None = None,
        sfx_dir: str | None = None,
    ) -> PipelineResult:
        validate_or_raise(pack)
        styles = load_styles_config(os.path.join(_project_root(), "config", "styles.yaml"))
        validate_style_name(style, styles)
        style_prefix = str((styles.get(style) or {}).get("image_prompt_prefix", ""))
        # design.md do canal está acima do preset (specs/STYLES.md § design.md).
        design = None
        if design_path:
            design = load_design(design_path)
            design_errors = validate_design(design)
            if design_errors:
                raise ValueError("design.md inválido: " + "; ".join(design_errors))
            if design.image_prompt_prefix:
                style_prefix = design.image_prompt_prefix
        # Caderno de aprendizado: lê as regras ativas do canal (specs/APRENDIZADO.md).
        notebook_path = aprendizado_path or os.path.join(out_dir, "aprendizado.md")
        notebook = load_notebook(notebook_path)
        active_rules = notebook.active_rules()
        stages: list[StageResult] = []
        artifacts: dict[str, str] = {}
        blocked = False

        if story_candidates:
            top, rationale = select_story(story_candidates)
            stages.append(StageResult("story-selection", "ok", rationale))
            self.metrics.increment("stage:story-selection")

        stages.append(
            StageResult(
                "ingest",
                "ok",
                "prompt pack v2.0 válido e aprovado (V01)"
                + (f"; aprendizado: {len(active_rules)} regra(s) ativa(s) do canal"
                   if active_rules else ""),
            )
        )
        self.metrics.increment("stage:ingest")

        storyboard = build_storyboard(pack, style_prefix=style_prefix)
        stages.append(
            StageResult(
                "storyboard",
                "plano",
                f"{len(storyboard)} cenas planejadas (estilo {style}; "
                f"{sum(len(s.graphic_triggers) for s in storyboard)} gatilhos de motion graphics)",
            )
        )
        self.metrics.increment("stage:storyboard")
        artifacts["storyboard.md"] = _write(
            out_dir, "storyboard.md", storyboard_to_markdown(pack, storyboard)
        )
        for item in storyboard:
            if item.visual_type == "code-animation" and item.code_animation_file:
                html = build_code_animation("timeline-sweep", pack.title, {"events": []})
                if not is_self_contained(html):
                    raise ValueError(f"animação por código da cena {item.scene_index + 1} não é autocontida (V16)")
                artifacts[item.code_animation_file] = _write(out_dir, item.code_animation_file, html)

        # Motion map (v0.2.0): artefato próprio, sempre não aprovado — a
        # aprovação é humana, nunca automática (specs/MOTION_MAP.md).
        motion_map = build_motion_map(pack, storyboard)
        motion_errors = validate_motion_map(motion_map, pack)
        if motion_errors:
            raise ValueError("motion map inválido: " + "; ".join(motion_errors))
        stages.append(
            StageResult(
                "motion-map",
                "plano",
                f"mapa de motion com {sum(len(s.events) for s in motion_map.scenes)} eventos "
                f"(densidade {motion_map.density}); NÃO aprovado — aprovar antes de renderizar",
            )
        )
        self.metrics.increment("stage:motion-map")
        artifacts["motion-map.md"] = _write(out_dir, "motion-map.md", motion_map_to_markdown(motion_map))
        artifacts["motion-map.json"] = _write(out_dir, "motion-map.json", motion_map_to_json(motion_map))

        chunks = chunk_narration(pack, self.elevenlabs_config)
        cost = estimate_elevenlabs_cost(pack.total_chars, self.elevenlabs_config)
        self.costs.add("elevenlabs:narracao", cost.cost_usd)
        budget, budget_exceeded = self._budget_check(cost.cost_usd, dry_run, approve)
        if rate_is_stale(cost.verified_at):
            logger.warning(
                "taxa ElevenLabs verificada em %s (mais de 90 dias) — conferir elevenlabs.io/pricing",
                cost.verified_at or "data não registrada",
            )
        provider = self.registry.select_or_none("elevenlabs", "google-tts")
        provider_name = provider.name if provider is not None else ""
        if provider is not None and provider_name != "elevenlabs":
            self.metrics.increment("provider_fallback")
            logger.info("fallback de narração: elevenlabs -> %s", provider_name)
        stages.append(
            StageResult(
                "narration",
                "plano",
                f"{len(chunks)} chunks ElevenLabs, {pack.total_chars} caracteres, "
                f"custo estimado US$ {cost.cost_usd:.2f}",
                estimated_cost_usd=cost.cost_usd,
            )
        )
        self.metrics.increment("stage:narration")
        artifacts["narracao-plano.md"] = _write(
            out_dir, "narracao-plano.md", narration_plan_markdown(pack, chunks)
        )
        artifacts["narracao.srt"] = _write(out_dir, "narracao.srt", generate_srt(chunks))
        # SRT por palavra (v0.2.0): divisão proporcional a partir das durações
        # estimadas — ESTIMADO, nunca medido (specs/RENDER.md §5).
        word_timings = []
        for chunk in chunks:
            word_timings.extend(
                estimate_word_timings(chunk.text, chunk.start_sec, chunk.estimated_sec)
            )
        word_srt, _measured = build_word_srt(word_timings)
        artifacts["narracao-palavras.srt"] = _write(out_dir, "narracao-palavras.srt", word_srt)
        artifacts["narracao-palavras.NOTA.md"] = _write(
            out_dir, "narracao-palavras.NOTA.md", word_srt_note(measured=False)
        )
        artifacts["custo.json"] = _write(
            out_dir,
            "custo.json",
            json.dumps(
                {
                    "provider": cost.provider,
                    "model_id": cost.model_id,
                    "total_chars": cost.total_chars,
                    "estimated_minutes": cost.estimated_minutes,
                    "rate_per_1000_chars_usd": cost.rate_per_1000_chars_usd,
                    "cost_usd": cost.cost_usd,
                    "verified_at": cost.verified_at,
                    "note": cost.note,
                },
                indent=2,
                ensure_ascii=False,
            ),
        )

        visuals = plan_visuals(pack, storyboard)
        broll_checks = build_broll_checks(pack, storyboard)
        self._append_ledger(pack, cost, len(visuals), dry_run)
        stages.append(
            StageResult(
                "visuals",
                "plano",
                f"{len(visuals)} visuais planejados (licenciados); "
                f"{len(broll_checks)} clipes de B-roll aguardando verificação no timestamp (V15)",
            )
        )
        self.metrics.increment("stage:visuals")
        artifacts["visuais-plano.md"] = _write(out_dir, "visuais-plano.md", visuals_plan_markdown(visuals))

        music = _music_manifest(pack)
        stages.append(StageResult("music", "plano", "manifesto de trilha original; alvo -14 LUFS"))
        self.metrics.increment("stage:music")
        artifacts["musica.json"] = _write(out_dir, "musica.json", json.dumps(music, indent=2, ensure_ascii=False))

        # Plano de SFX (v0.2.0): um som por movimento do mapa (specs/SFX.md).
        sfx_plan = build_sfx_plan(
            pack,
            motion_map=motion_map,
            sfx_dir=sfx_dir or os.path.join(_project_root(), "assets", "sfx"),
        )
        stages.append(
            StageResult(
                "sfx",
                "plano",
                f"{len(sfx_plan.events)} eventos de SFX "
                f"({sum(1 for e in sfx_plan.events if e.source == 'local')} locais, "
                f"{sum(1 for e in sfx_plan.events if e.source == 'pendente')} pendentes); "
                f"nível -18 dB, nunca sobre a narração",
            )
        )
        self.metrics.increment("stage:sfx")
        artifacts["sfx-plan.json"] = _write(out_dir, "sfx-plan.json", sfx_plan_to_json(sfx_plan))

        # Render manifest (v0.2.0): o contrato do provedor Muse (specs/MUSE_PROVIDER.md).
        manifest = build_render_manifest(
            pack, storyboard, motion_map=motion_map, sfx_plan=sfx_plan,
            style=style, design=design,
        )
        artifacts["render-manifest.json"] = _write(
            out_dir, "render-manifest.json", manifest_to_json(manifest)
        )

        if not dry_run and not approve:
            blocked = True
            stages.append(StageResult("assembly", "bloqueado", "montagem bloqueada: falta --approve (V09)"))
            stages.append(StageResult("publish", "bloqueado", "publicação bloqueada: falta --approve (V09)"))
            self.metrics.increment("stage_blocked", 2)
        elif budget_exceeded and not dry_run:
            blocked = True
            stages.append(StageResult("assembly", "bloqueado", budget[1]))
            stages.append(StageResult("publish", "bloqueado", budget[1]))
            self.metrics.increment("stage_blocked", 2)
        else:
            script = build_assembly_script(pack, storyboard, out_dir=out_dir)
            stages.append(
                StageResult(
                    "assembly",
                    "plano" if dry_run else "ok",
                    f"plano de montagem ffmpeg com {len(storyboard)} segmentos"
                    + (" (dry-run: não executado)" if dry_run else ""),
                )
            )
            self.metrics.increment("stage:assembly")
            artifacts["ffmpeg-plano.sh"] = _write(out_dir, "ffmpeg-plano.sh", script)
            artifacts["capitulos.ffmetadata"] = _write(out_dir, "capitulos.ffmetadata", build_ffmetadata(pack))
            artifacts["montagem-plano.md"] = _write(
                out_dir, "montagem-plano.md", assembly_plan_markdown(pack, storyboard)
            )

            publish_pack = build_publish_pack(pack, cost)
            stages.append(
                StageResult(
                    "publish",
                    "plano" if dry_run else "ok",
                    "pacote de publicação com títulos, descrição, tags e checklist V01–V17; "
                    "assistir à abertura (0–30 s) antes de considerar a exportação concluída",
                )
            )
            self.metrics.increment("stage:publish")
            artifacts["publish-pack.json"] = _write(
                out_dir, "publish-pack.json", json.dumps(publish_pack, indent=2, ensure_ascii=False)
            )

        return PipelineResult(
            pack=pack,
            stages=stages,
            provider_name=provider_name,
            estimated_cost_usd=self.costs.total_usd,
            dry_run=dry_run,
            blocked=blocked,
            artifacts=artifacts,
            budget_usd=budget[0],
            budget_exceeded=budget_exceeded,
        )

    def _budget_check(self, estimated_cost_usd: float, dry_run: bool, approve: bool):
        """V17: orçamento de config/costs.yaml. Dry-run sempre imprime a estimativa."""
        try:
            costs = CostsConfig.from_yaml(load_costs_config(os.path.join(_project_root(), "config", "costs.yaml")))
        except (FileNotFoundError, RuntimeError):
            costs = CostsConfig()
        budget = (costs.budget_usd, "")
        if dry_run:
            return budget, estimated_cost_usd > costs.budget_usd
        blocked, message = check_budget(estimated_cost_usd, costs.budget_usd, approve)
        return (costs.budget_usd, message), blocked

    def _append_ledger(self, pack: PromptPack, cost, visuals_count: int, dry_run: bool) -> None:
        """Toda execução registra no ledger (out/cost-ledger.jsonl)."""
        try:
            costs = CostsConfig.from_yaml(load_costs_config(os.path.join(_project_root(), "config", "costs.yaml")))
            path = os.path.join(_project_root(), costs.ledger_rel_path)
        except (FileNotFoundError, RuntimeError):
            return
        try:
            append_entry(
                path,
                LedgerEntry(
                    ts=utcnow_iso(),
                    video=pack.title,
                    project="dark-video-generator",
                    provider="elevenlabs",
                    item="narracao",
                    quantity=float(pack.total_chars),
                    unit="caracteres",
                    unit_price_usd=round(cost.rate_per_1000_chars_usd / 1000.0, 6),
                    total_usd=cost.cost_usd,
                    dry_run=dry_run,
                    source="elevenlabs.io/pricing",
                    verified_at=cost.verified_at,
                ),
            )
            append_entry(
                path,
                LedgerEntry(
                    ts=utcnow_iso(),
                    video=pack.title,
                    project="dark-video-generator",
                    provider="image",
                    item="imagens-planejadas",
                    quantity=float(visuals_count),
                    unit="imagens",
                    unit_price_usd=None,
                    total_usd=0.0,
                    price_unverified=True,
                    dry_run=dry_run,
                    source="cloud.google.com (Imagen) — conferir antes de gastar",
                    verified_at="",
                ),
            )
        except OSError as exc:
            logger.warning("não foi possível escrever no ledger de custos: %s", exc)


def load_configs(project_root: str | None = None) -> tuple[ElevenLabsConfig, dict]:
    """Carrega providers.yaml + .env (ou variáveis de ambiente) do projeto."""
    root = project_root or os.path.join(os.path.dirname(os.path.abspath(__file__)), "..", "..")
    providers_path = os.path.join(root, "config", "providers.yaml")
    providers = load_providers_config(providers_path)
    env = dict(os.environ)
    env.update(load_env_file(os.path.join(root, ".env")))
    config = ElevenLabsConfig.from_env_and_yaml(env, providers)
    return config, providers


def _project_root() -> str:
    return os.path.join(os.path.dirname(os.path.abspath(__file__)), "..", "..")


def load_styles(project_root: str | None = None) -> dict:
    """Carrega config/styles.yaml (presets de estilo, v0.1.2)."""
    root = project_root or _project_root()
    return load_styles_config(os.path.join(root, "config", "styles.yaml"))
