"""CLI do Gerador de Vídeo Dark.

Comandos (mensagens em pt-BR; códigos de saída: 0 sucesso, 1 falha de
validação/conformidade ou bloqueio por falta de aprovação, 2 erro de uso):

  plan             --pack <prompt-pack.json> --out out/ [--style <preset>]  (dry-run, sem chave)
  generate         --pack <pack> --out out/ --approve [--style <preset>]
  generate-visuals --pack <pack> --out out/ [--style <preset>] [--preview-only] [--max-video-clips 0..2] [--character-ref <img.png>] [--force] [--approve]
  produce          --pack <pack> --out out/ [--provider auto|elevenlabs|google-tts|piper] [--approve-motion-map] [--with-shorts] [--approve]
  narrate          --pack <pack> --out out/ [--provider auto|elevenlabs|google-tts|piper] [--scene N] [--naming muse|legacy] [--approve]
  retime           --pack <pack> --audio-dir <dir> --out out/ [--pad-sec 0.0] [--style <preset>]
  render-manifest  --pack <pack> --out out/ [--style <preset>] [--design <design.md>]
  muse-render      --manifest <render-manifest.json> --assets-dir <dir> [--out out/] [--approve]
  motion-map       --pack <pack> [--out out/] | --approve --map <motion-map.json>
  sfx-plan         --pack <pack> [--motion-map <map>] [--sfx-dir <dir>] [--out out/]
  aprendizado      --notebook <aprendizado.md> [--list | --add | --promote C1 --rule "..."]
  word-srt         --audio <audio> --text-file <txt> --out <srt> [--model tiny]
  transcribe       --audio <audio.mp3|video.mp4> --out <dir> [--model tiny] [--language pt] [--text-file <txt>]
  shorts           --video <longo.mp4> --pack <pack> --srt <narracao.srt> --out <dir> [--max-sec 60] [--approve]
  slides           --deck <deck.pptx|pasta|deck.pdf> --out out/ [--aspect 16:9|9:16]
  cost-report      [--format md|json] [--currency USD|BRL] [--out out/cost-report.md]
  story-select     --table <tabela.json>   (compara views/dia de uploads recentes; tabela humana)
  audit            --pack <pack>
  doctor           [--json] [--strict]
  check-providers
  check-ffmpeg
  cost-estimate    --pack <pack>

Em dry-run, nada é produzido de fato: só planos, manifestos e estimativas.
A palavra "gerado" nunca é usada para saídas de dry-run.
"""

from __future__ import annotations

import argparse
import json
import math
import os
import sys

from dark_video_generator import __version__
from dark_video_generator.config import (
    CostsConfig,
    ElevenLabsConfig,
    GoogleConfig,
    is_placeholder,
    load_costs_config,
    load_env_file,
    load_providers_config,
    load_styles_config,
    validate_style_name,
)
from dark_video_generator.observability import (
    LedgerEntry,
    append_entry,
    estimate_elevenlabs_cost,
    format_report_md,
    get_logger,
    load_entries,
    plain_summary,
    rate_is_stale,
    summarize,
    to_brl,
    utcnow_iso,
)
from dark_video_generator.pipeline import Pipeline, load_configs
from dark_video_generator.providers.registry import default_registry
from dark_video_generator.stages import (
    add_correction,
    align_measured_to_script,
    build_motion_map,
    build_narration_plan,
    build_render_manifest,
    build_sfx_plan,
    build_slide_plan,
    build_storyboard,
    build_visuals_plan,
    build_word_srt,
    check_environment,
    check_ffmpeg,
    estimate_word_timings,
    format_doctor_report,
    generate_visuals,
    load_candidates_table,
    load_design,
    load_manifest,
    load_notebook,
    load_pack,
    manifest_to_json,
    motion_map_from_dict,
    motion_map_to_json,
    motion_map_to_markdown,
    new_notebook,
    notebook_to_markdown,
    parse_deck,
    plan_shorts,
    promote_correction,
    render_shorts,
    resolve_narration_provider,
    run_muse_render,
    run_production,
    save_notebook,
    select_story,
    sfx_plan_to_json,
    sfx_plan_to_markdown,
    shorts_ffmpeg_script,
    shorts_plan_to_dict,
    shorts_plan_to_markdown,
    slide_plan_to_ffmpeg,
    slide_plan_to_json,
    slide_plan_to_markdown,
    slide_plan_to_srt,
    synthesize_narration,
    transcribe_audio,
    transcribe_word_timings,
    validate_design,
    validate_motion_map,
    word_srt_note,
    write_retime_artifacts,
    write_transcription_files,
)
from dark_video_generator.stages.ingest import PackValidationError, validate_pack
from dark_video_generator.stages.muse_render import pack_snapshot
from dark_video_generator.stages.word_srt import ffprobe_duration

logger = get_logger(__name__)
_ORIG_DEFAULT_REGISTRY = default_registry


def _project_root() -> str:
    return os.path.join(os.path.dirname(os.path.abspath(__file__)), "..", "..")


def _build_env_and_registry(root: str):
    try:
        providers = load_providers_config(os.path.join(root, "config", "providers.yaml"))
    except FileNotFoundError:
        providers = {}
    env = dict(os.environ)
    env.update(load_env_file(os.path.join(root, ".env")))
    config = ElevenLabsConfig.from_env_and_yaml(env, providers)
    google_cfg = GoogleConfig.from_env(env)
    piper_model = (env.get("PIPER_VOICE_MODEL") or "").strip() or None
    registry = default_registry(
        config, google_api_key=google_cfg.api_key,
        piper_voice_model=piper_model,
    )
    return env, config, google_cfg, registry


def _load_pack_or_exit(path: str):
    try:
        return load_pack(path)
    except FileNotFoundError:
        print(f"Erro: prompt pack não encontrado: {path}", file=sys.stderr)
        raise SystemExit(2)
    except (json.JSONDecodeError, ValueError) as exc:
        print(f"Erro: prompt pack inválido ({exc})", file=sys.stderr)
        raise SystemExit(2)


def _print_validation_errors(errors: list[str]) -> None:
    print("Prompt pack reprovado:")
    for error in errors:
        print(f"  - {error}")


def _style_or_exit(args: argparse.Namespace) -> str:
    styles = load_styles_config(os.path.join(_project_root(), "config", "styles.yaml"))
    try:
        return validate_style_name(args.style, styles)
    except ValueError as exc:
        print(f"Erro: {exc}", file=sys.stderr)
        raise SystemExit(2)


def cmd_plan(args: argparse.Namespace) -> int:
    pack = _load_pack_or_exit(args.pack)
    errors = validate_pack(pack)
    if errors:
        _print_validation_errors(errors)
        return 1
    style = _style_or_exit(args)
    config, _ = load_configs(_project_root())
    pipeline = Pipeline(registry=default_registry(config), elevenlabs_config=config)
    try:
        result = pipeline.run(
            pack, args.out, dry_run=True, approve=False, style=style,
            design_path=args.design, aprendizado_path=args.aprendizado,
        )
    except (ValueError, FileNotFoundError) as exc:
        print(f"Erro: {exc}", file=sys.stderr)
        return 2
    print(f"Plano pronto (dry-run): {pack.title}")
    print(f"  Estilo: {style}")
    if args.design:
        print(f"  Design do canal: {args.design} (acima do preset)")
    print(f"  Vídeo: {pack.video_type} · {pack.aspect} · {pack.duration_min} min · {len(pack.scenes)} cenas")
    print(f"  Capítulos: {len(pack.chapters)} · Caracteres de narração: {pack.total_chars}")
    print(f"  Provedor de narração: {result.provider_name or 'nenhum configurado (dry-run sem chave)'}")
    print(f"  Custo estimado (ElevenLabs): US$ {result.estimated_cost_usd:.2f} (estimativa — conferir docs/COSTS.md)")
    if result.budget_exceeded:
        print(f"  V17: estimativa acima do orçamento configurado (US$ {result.budget_usd:.2f}) — "
              f"a execução real exigirá --approve.")
    print(f"  Estágios: {', '.join(result.stage_order)}")
    print(f"  Artefatos do plano em: {args.out.rstrip('/')}/")
    for name in sorted(result.artifacts):
        print(f"    - {name}")
    print("Nenhum áudio, imagem ou vídeo foi produzido (dry-run).")
    return 0


def cmd_generate(args: argparse.Namespace) -> int:
    pack = _load_pack_or_exit(args.pack)
    errors = validate_pack(pack)
    if errors:
        _print_validation_errors(errors)
        return 1
    if not args.approve:
        print("Montagem e publicação bloqueadas: rode com --approve após revisar o plano (V09).")
        print("Rode primeiro: plan --pack <pack> --out <dir> e revise os artefatos do plano.")
        return 1
    style = _style_or_exit(args)
    config, _ = load_configs(_project_root())
    pipeline = Pipeline(registry=default_registry(config), elevenlabs_config=config)
    try:
        result = pipeline.run(
            pack, args.out, dry_run=False, approve=True, style=style,
            design_path=args.design, aprendizado_path=args.aprendizado,
        )
    except (ValueError, FileNotFoundError) as exc:
        print(f"Erro: {exc}", file=sys.stderr)
        return 2
    print(f"Pipeline executado com aprovação: {pack.title}")
    print(f"  Estilo: {style}")
    print(f"  Provedor de narração: {result.provider_name or 'nenhum configurado'}")
    print(f"  Custo estimado (ElevenLabs): US$ {result.estimated_cost_usd:.2f} (estimativa)")
    if result.budget_exceeded:
        print(f"  V17: estimativa acima do orçamento configurado (US$ {result.budget_usd:.2f}) — "
              f"aprovado por --approve.")
    print(f"  Artefatos em: {args.out.rstrip('/')}/")
    for name in sorted(result.artifacts):
        print(f"    - {name}")
    print("Atenção: os provedores de imagem/vídeo são stubs — confira o plano antes de publicar (V09).")
    return 0


def cmd_story_select(args: argparse.Namespace) -> int:
    """Etapa 0: compara uploads recentes por views/dia (tabela humana, nunca inventada)."""
    try:
        table = load_candidates_table(args.table)
    except (FileNotFoundError, json.JSONDecodeError, ValueError) as exc:
        print(f"Erro: tabela de histórias inválida ({exc})", file=sys.stderr)
        return 2
    from dark_video_generator.stages import score_candidates

    ranked = score_candidates(table["videos"])
    print(f"Seleção de história — canal: {table['channel'] or '(não informado)'}")
    for item in ranked:
        print(f"  {item.rank}. {item.candidate.title} — {item.candidate.views:,} views em "
              f"{item.candidate.days_ago} dias ({item.views_per_day:,.0f} views/dia, score {item.score:.2f})")
    top, rationale = select_story(table["videos"])
    print(f"Selecionada: {rationale}")
    return 0


def cmd_audit(args: argparse.Namespace) -> int:
    pack = _load_pack_or_exit(args.pack)
    errors = validate_pack(pack)
    checks = [
        ("V01 pack aprovado (overall_passed=true)", pack.compliance.get("overall_passed") is True),
        ("V06 divulgação de IA (ai_disclosure=true)", pack.ai_disclosure is True),
        ("V07 capítulos presentes e ordenados", bool(pack.chapters)),
        ("Y14 bibliografia com fonte academic/official",
         any(e.tier in ("academic", "official") for e in pack.bibliography)),
        ("Cenas cobrem a duração sem lacunas", not any("lacuna" in e for e in errors)),
        ("Narração sem marcadores [fonte: ...]", "[fonte:" not in pack.narration),
        ("V15 B-roll planejado em cada cena (a verificar no timestamp)",
         all(scene.broll_prompts for scene in pack.scenes)),
    ]
    print(f"Auditoria: {pack.title}")
    passed = 0
    for label, ok in checks:
        print(f"  [{'OK' if ok else 'FALHOU'}] {label}")
        passed += 1 if ok else 0
    if errors:
        _print_validation_errors(errors)
    print(f"Resultado: {passed}/{len(checks)} verificações aprovadas.")
    return 0 if not errors and passed == len(checks) else 1


def cmd_check_providers(_args: argparse.Namespace) -> int:
    root = _project_root()
    _env, config, google_cfg, registry = _build_env_and_registry(root)
    print("Provedores:")
    for name in ("elevenlabs", "google-tts", "piper-tts", "image", "video"):
        provider = registry.get(name)
        status = "disponível" if provider and provider.is_available() else "indisponível (sem chave)"
        print(f"  - {name}: {status}")
    print(
        f"ElevenLabs — modelo: {config.model_id} · "
        f"voz configurada: {'sim' if not is_placeholder(config.voice_id) else 'não'}"
    )
    print(
        f"ElevenLabs — taxas verificadas em: {config.verified_at or 'não registrada'} "
        "(conferir elevenlabs.io/pricing)"
    )
    print(
        f"Google (TTS / Imagen / Veo) — GOOGLE_API_KEY configurada: "
        f"{'sim' if google_cfg.configured else 'não'} · voz TTS: {google_cfg.tts_voice}"
    )
    if not config.configured:
        print("Sem chave ElevenLabs configurada: o pipeline segue em dry-run (plano apenas).")
    try:
        import faster_whisper  # noqa: F401

        print("  - faster-whisper (transcrição por palavra): instalado")
    except ImportError:
        print("  - faster-whisper (transcrição por palavra): NÃO instalado — "
              "SRT por palavra será estimado (ver docs/PROVIDERS-LOCAIS.md §3)")
    piper_prov = registry.get("piper-tts")
    if piper_prov and piper_prov.is_available():
        print("  - piper-tts (TTS local): disponível")
    else:
        print("Piper (TTS local): sem modelo configurado — defina PIPER_VOICE_MODEL "
              "com o caminho do .onnx (ver docs/PROVIDERS-LOCAIS.md §2).")
    return 0


def cmd_check_ffmpeg(_args: argparse.Namespace) -> int:
    found, version = check_ffmpeg()
    if found:
        print(f"ffmpeg disponível: {version or 'versão não identificada'}")
        return 0
    print("ffmpeg NÃO encontrado no PATH. Instale o ffmpeg antes de montar vídeos (ver specs/RENDER.md).")
    return 1


def cmd_slides(args: argparse.Namespace) -> int:
    """Slide-to-video: deck (.pptx, pasta de imagens ou PDF) vira plano de vídeo."""
    try:
        slides = parse_deck(args.deck)
    except (ValueError, RuntimeError) as exc:
        print(f"Erro: {exc}", file=sys.stderr)
        return 2
    try:
        plan = build_slide_plan(slides, aspect=args.aspect, title=args.title or "")
    except ValueError as exc:
        print(f"Erro: {exc}", file=sys.stderr)
        return 2
    os.makedirs(args.out, exist_ok=True)
    with open(os.path.join(args.out, "slide-plan.md"), "w", encoding="utf-8") as f:
        f.write(slide_plan_to_markdown(plan))
    with open(os.path.join(args.out, "slide-plan.json"), "w", encoding="utf-8") as f:
        f.write(slide_plan_to_json(plan))
    with open(os.path.join(args.out, "legendas.srt"), "w", encoding="utf-8") as f:
        f.write(slide_plan_to_srt(plan))
    with open(os.path.join(args.out, "ffmpeg-plano-slides.sh"), "w", encoding="utf-8") as f:
        f.write(slide_plan_to_ffmpeg(plan))
    config, _ = load_configs(_project_root())
    cost = estimate_elevenlabs_cost(plan.total_chars, config)
    try:
        costs = CostsConfig.from_yaml(load_costs_config(os.path.join(_project_root(), "config", "costs.yaml")))
        ledger = os.path.join(_project_root(), costs.ledger_rel_path)
        append_entry(
            ledger,
            LedgerEntry(
                ts=utcnow_iso(), video=plan.title, project="dark-video-generator",
                provider="elevenlabs", item="narracao-slides",
                quantity=float(plan.total_chars), unit="caracteres",
                unit_price_usd=round(cost.rate_per_1000_chars_usd / 1000.0, 6),
                total_usd=cost.cost_usd, dry_run=True,
                source="elevenlabs.io/pricing", verified_at=cost.verified_at,
            ),
        )
    except OSError:
        pass
    print(f"Plano slide-to-video pronto (dry-run): {plan.title}")
    print(f"  Fonte: {plan.source} · Aspecto: {args.aspect} · Slides: {len(plan.scenes)} (1 cena por slide)")
    print(f"  Duração total: {plan.total_sec:.0f}s ({plan.total_sec / 60:.1f} min, ~150 palavras/min)")
    print(f"  Caracteres de narração: {plan.total_chars} · Custo estimado (ElevenLabs): US$ {cost.cost_usd:.2f}")
    print(f"  Enquadramento: pad/letterbox — o texto do slide nunca é cortado ({args.aspect})")
    print(f"  Artefatos em: {args.out.rstrip('/')}/ (slide-plan.md, slide-plan.json, legendas.srt, ffmpeg-plano-slides.sh)")
    print("Nenhum áudio, imagem ou vídeo foi produzido (dry-run).")
    return 0


def _load_costs_or_exit() -> CostsConfig:
    try:
        return CostsConfig.from_yaml(load_costs_config(os.path.join(_project_root(), "config", "costs.yaml")))
    except (FileNotFoundError, RuntimeError) as exc:
        print(f"Erro: {exc}", file=sys.stderr)
        raise SystemExit(2)


def cmd_cost_report(args: argparse.Namespace) -> int:
    """Quanto gastou: resume o ledger out/cost-ledger.jsonl."""
    costs = _load_costs_or_exit()
    ledger = os.path.join(_project_root(), costs.ledger_rel_path)
    entries = load_entries(ledger)
    summary = summarize(entries)
    if args.format == "json":
        out = dict(summary)
        if args.currency == "BRL":
            out["total_real_brl"] = to_brl(summary["total_real_usd"], costs.fx_usd_brl)
            out["rate_usd_brl"] = costs.fx_usd_brl
            out["rate_date"] = costs.fx_rate_date
        print(json.dumps(out, ensure_ascii=False, indent=2))
        return 0
    report = format_report_md(summary, costs.fx_usd_brl if args.currency == "BRL" else 0.0, costs.fx_rate_date)
    out_path = args.out or os.path.join(_project_root(), "out", "cost-report.md")
    os.makedirs(os.path.dirname(out_path), exist_ok=True)
    with open(out_path, "w", encoding="utf-8") as f:
        f.write(report)
    print(report)
    print(plain_summary(summary))
    if args.currency == "BRL":
        print(f"Em reais: ~R$ {to_brl(summary['total_real_usd'], costs.fx_usd_brl):.2f} "
              f"(taxa US$ 1 = R$ {costs.fx_usd_brl:.2f}, {costs.fx_rate_date} — conferir antes de gastar).")
    print(f"Relatório em: {out_path}")
    if rate_is_stale(costs.elevenlabs_verified_at, costs.stale_after_days):
        print(f"Aviso: taxas ElevenLabs verificadas em {costs.elevenlabs_verified_at} "
              f"(mais de {costs.stale_after_days} dias) — conferir elevenlabs.io/pricing.")
    return 0


def cmd_cost_estimate(args: argparse.Namespace) -> int:
    pack = _load_pack_or_exit(args.pack)
    errors = validate_pack(pack)
    if errors:
        _print_validation_errors(errors)
        return 1
    config, _ = load_configs(_project_root())
    cost = estimate_elevenlabs_cost(pack.total_chars, config)
    print(f"Estimativa de custo — {pack.title}")
    print(f"  Provedor: ElevenLabs · modelo: {cost.model_id}")
    print(f"  Caracteres de narração: {cost.total_chars}")
    print(f"  Duração estimada da narração: {cost.estimated_minutes:.1f} min (~1.000 caracteres ≈ 1 min)")
    print(f"  Taxa: US$ {cost.rate_per_1000_chars_usd:.2f} / 1.000 caracteres")
    print(f"  Custo estimado: US$ {cost.cost_usd:.2f}")
    print(f"  Taxas verificadas em: {cost.verified_at} — conferir elevenlabs.io/pricing antes de rodar.")
    print("Estimativa apenas: nada foi cobrado.")
    return 0


def _load_design_or_exit(path: str | None):
    if not path:
        return None
    try:
        design = load_design(path)
    except FileNotFoundError as exc:
        print(f"Erro: {exc}", file=sys.stderr)
        raise SystemExit(2)
    errors = validate_design(design)
    if errors:
        print(f"Erro: design.md inválido: {'; '.join(errors)}", file=sys.stderr)
        raise SystemExit(2)
    return design


def cmd_render_manifest(args: argparse.Namespace) -> int:
    """Emite o render-manifest.json: o contrato do provedor Muse (v0.2.0)."""
    pack = _load_pack_or_exit(args.pack)
    errors = validate_pack(pack)
    if errors:
        _print_validation_errors(errors)
        return 1
    style = _style_or_exit(args)
    design = _load_design_or_exit(args.design)
    config, _ = load_configs(_project_root())
    styles = load_styles_config(os.path.join(_project_root(), "config", "styles.yaml"))
    style_prefix = str((styles.get(style) or {}).get("image_prompt_prefix", ""))
    if design and design.image_prompt_prefix:
        style_prefix = design.image_prompt_prefix
    storyboard = build_storyboard(pack, style_prefix=style_prefix)
    if args.motion_map:
        try:
            with open(args.motion_map, encoding="utf-8") as f:
                motion_map = motion_map_from_dict(json.load(f))
        except (FileNotFoundError, json.JSONDecodeError) as exc:
            print(f"Erro: motion map inválido ({exc})", file=sys.stderr)
            return 2
        motion_errors = validate_motion_map(motion_map, pack)
        if motion_errors:
            print("Motion map inválido: " + "; ".join(motion_errors), file=sys.stderr)
            return 1
    else:
        motion_map = build_motion_map(pack, storyboard, density=args.density)
        motion_errors = validate_motion_map(motion_map, pack)
        if motion_errors:
            print("Motion map inválido: " + "; ".join(motion_errors), file=sys.stderr)
            return 1
    sfx_plan = build_sfx_plan(
        pack, motion_map=motion_map,
        sfx_dir=args.sfx_dir or os.path.join(_project_root(), "assets", "sfx"),
    )
    with open(args.pack, encoding="utf-8") as f:
        pack_dict = json.load(f)
    manifest = build_render_manifest(
        pack, storyboard, motion_map=motion_map, sfx_plan=sfx_plan,
        style=style, design=design, pack_dict=pack_dict,
    )
    os.makedirs(args.out, exist_ok=True)
    manifest_path = os.path.join(args.out, "render-manifest.json")
    with open(manifest_path, "w", encoding="utf-8") as f:
        f.write(manifest_to_json(manifest))
    with open(os.path.join(args.out, "motion-map.md"), "w", encoding="utf-8") as f:
        f.write(motion_map_to_markdown(motion_map))
    with open(os.path.join(args.out, "motion-map.json"), "w", encoding="utf-8") as f:
        f.write(motion_map_to_json(motion_map))
    with open(os.path.join(args.out, "sfx-plan.json"), "w", encoding="utf-8") as f:
        f.write(sfx_plan_to_json(sfx_plan))
    print(f"Render manifest pronto (dry-run): {pack.title}")
    print(f"  Estilo: {style}" + (f" · design do canal: {args.design}" if args.design else ""))
    print(f"  Cenas: {len(manifest['scenes'])} · assets esperados: {len(manifest['expected_assets'])}")
    print(f"  Motion map: densidade {motion_map.density}, "
          f"{'APROVADO' if motion_map.approved else 'NÃO aprovado — aprovar com motion-map --approve antes de renderizar.'}")
    print(f"  SFX: {len(sfx_plan.events)} eventos "
          f"({sum(1 for e in sfx_plan.events if e.source == 'local')} locais, "
          f"{sum(1 for e in sfx_plan.events if e.source == 'pendente')} pendentes)")
    print(f"  Manifest em: {manifest_path}")
    print("O agente (Muse) gera a mídia com as ferramentas do Muse seguindo o manifest;")
    print("depois, muse-render valida e monta. Nada foi produzido de fato (dry-run).")
    return 0


def cmd_motion_map(args: argparse.Namespace) -> int:
    """Emite o motion map ou carimba a aprovação humana."""
    if args.approve:
        if not args.map:
            print("Erro: --approve exige --map <motion-map.json>", file=sys.stderr)
            return 2
        try:
            with open(args.map, encoding="utf-8") as f:
                data = json.load(f)
        except (FileNotFoundError, json.JSONDecodeError) as exc:
            print(f"Erro: mapa inválido ({exc})", file=sys.stderr)
            return 2
        motion_map = motion_map_from_dict(data)
        pack = _load_pack_or_exit(args.pack) if args.pack else None
        if pack is not None:
            errors = validate_motion_map(motion_map, pack)
            if errors:
                print("Motion map inválido: " + "; ".join(errors), file=sys.stderr)
                return 1
        from dark_video_generator.observability import utcnow_iso

        motion_map.approved = True
        motion_map.approved_at = utcnow_iso()
        with open(args.map, "w", encoding="utf-8") as f:
            f.write(motion_map_to_json(motion_map))
        print(f"Motion map aprovado: {args.map} (em {motion_map.approved_at})")
        return 0
    if not args.pack:
        print("Erro: motion-map exige --pack <pack> (ou --approve --map <map>)", file=sys.stderr)
        return 2
    pack = _load_pack_or_exit(args.pack)
    errors = validate_pack(pack)
    if errors:
        _print_validation_errors(errors)
        return 1
    storyboard = build_storyboard(pack)
    motion_map = build_motion_map(pack, storyboard, density=args.density)
    motion_errors = validate_motion_map(motion_map, pack)
    if motion_errors:
        print("Motion map inválido: " + "; ".join(motion_errors), file=sys.stderr)
        return 1
    out_dir = args.out or "."
    os.makedirs(out_dir, exist_ok=True)
    with open(os.path.join(out_dir, "motion-map.md"), "w", encoding="utf-8") as f:
        f.write(motion_map_to_markdown(motion_map))
    with open(os.path.join(out_dir, "motion-map.json"), "w", encoding="utf-8") as f:
        f.write(motion_map_to_json(motion_map))
    print(f"Motion map pronto (dry-run): {pack.title}")
    print(f"  Densidade: {motion_map.density} · eventos: "
          f"{sum(len(s.events) for s in motion_map.scenes)} · NÃO aprovado")
    print(f"  Artefatos em: {out_dir.rstrip('/')}/ (motion-map.md, motion-map.json)")
    print("Aprovar antes de renderizar: motion-map --approve --map <motion-map.json>")
    return 0


def cmd_sfx_plan(args: argparse.Namespace) -> int:
    """Emite o plano de SFX a partir do motion map (ou do storyboard)."""
    pack = _load_pack_or_exit(args.pack)
    errors = validate_pack(pack)
    if errors:
        _print_validation_errors(errors)
        return 1
    motion_map = None
    if args.motion_map:
        try:
            with open(args.motion_map, encoding="utf-8") as f:
                motion_map = motion_map_from_dict(json.load(f))
        except (FileNotFoundError, json.JSONDecodeError) as exc:
            print(f"Erro: motion map inválido ({exc})", file=sys.stderr)
            return 2
    storyboard = build_storyboard(pack) if motion_map is None else None
    plan = build_sfx_plan(
        pack, storyboard=storyboard, motion_map=motion_map,
        sfx_dir=args.sfx_dir or os.path.join(_project_root(), "assets", "sfx"),
    )
    out_dir = args.out or "."
    os.makedirs(out_dir, exist_ok=True)
    with open(os.path.join(out_dir, "sfx-plan.json"), "w", encoding="utf-8") as f:
        f.write(sfx_plan_to_json(plan))
    with open(os.path.join(out_dir, "sfx-plan.md"), "w", encoding="utf-8") as f:
        f.write(sfx_plan_to_markdown(plan))
    print(f"Plano de SFX pronto (dry-run): {pack.title}")
    print(f"  Eventos: {len(plan.events)} · locais: "
          f"{sum(1 for e in plan.events if e.source == 'local')} · pendentes: "
          f"{sum(1 for e in plan.events if e.source == 'pendente')}")
    print(f"  Pasta local de SFX: {plan.sfx_dir}")
    print(f"  Artefatos em: {out_dir.rstrip('/')}/ (sfx-plan.json, sfx-plan.md)")
    print("SFX nunca cobre a narração (−18 dB abaixo da voz).")
    return 0


def cmd_aprendizado(args: argparse.Namespace) -> int:
    """Caderno de aprendizado: listar, registrar correção, promover a regra."""
    path = args.notebook or "aprendizado.md"
    notebook = load_notebook(path)
    if args.add:
        if not args.wrong or not args.changed:
            print("Erro: --add exige --wrong e --changed (e --scene)", file=sys.stderr)
            return 2
        correction = add_correction(notebook, scene=args.scene, wrong=args.wrong, changed=args.changed)
        save_notebook(notebook, path)
        print(f"Correção registrada: {correction.correction_id} — cena {correction.scene} — {path}")
        return 0
    if args.promote:
        if not args.rule:
            print("Erro: --promote exige --rule \"texto da regra\"", file=sys.stderr)
            return 2
        try:
            rule = promote_correction(notebook, args.promote, args.rule)
        except ValueError as exc:
            print(f"Erro: {exc}", file=sys.stderr)
            return 2
        save_notebook(notebook, path)
        print(f"Correção {args.promote} promovida a regra {rule.rule_id}: {rule.text}")
        return 0
    # --list (padrão)
    print(f"Caderno de aprendizado — {notebook.channel} ({path})")
    print(f"Regras ativas ({len(notebook.rules)}):")
    for rule in notebook.rules:
        print(f"  - [{rule.rule_id}] {rule.text}" + (f" ({rule.origin})" if rule.origin else ""))
    pending = notebook.pending_corrections()
    print(f"Correções registradas ({len(pending)} pendentes, {len(notebook.corrections)} no total):")
    for correction in notebook.corrections:
        print(f"  - {correction.correction_id} — {correction.when} — cena {correction.scene} "
              f"[{correction.status}]: {correction.wrong}")
    if not notebook.rules and not notebook.corrections:
        print("  (caderno vazio — registre a primeira correção com --add)")
    return 0


def cmd_word_srt(args: argparse.Namespace) -> int:
    """SRT por palavra: medido (faster-whisper) ou estimado (proporcional)."""
    if not os.path.exists(args.audio):
        print(f"Erro: áudio não encontrado: {args.audio}", file=sys.stderr)
        return 2
    text = args.text or ""
    if args.text_file:
        try:
            with open(args.text_file, encoding="utf-8") as f:
                text = f.read()
        except FileNotFoundError as exc:
            print(f"Erro: {exc}", file=sys.stderr)
            return 2
    if not text.strip():
        print("Erro: texto da narração vazio (--text ou --text-file)", file=sys.stderr)
        return 2
    try:
        duration = ffprobe_duration(args.audio)
    except RuntimeError as exc:
        print(f"Erro: {exc}", file=sys.stderr)
        return 1
    measured = False
    try:
        words = transcribe_word_timings(args.audio, model=args.model)
        words = align_measured_to_script(text, words, args.start)
        measured = any(w.measured for w in words)
    except RuntimeError as exc:
        print(f"Aviso: {exc}")
        print("Caindo para a divisão proporcional por palavra (ESTIMADA, não medida).")
        words = estimate_word_timings(text, args.start, duration)
    srt, any_measured = build_word_srt(words)
    measured = measured and any_measured
    os.makedirs(os.path.dirname(os.path.abspath(args.out)), exist_ok=True)
    with open(args.out, "w", encoding="utf-8") as f:
        f.write(srt)
    note_path = args.out + ".NOTA.md"
    with open(note_path, "w", encoding="utf-8") as f:
        f.write(word_srt_note(measured=measured, audio_path=args.audio, model=args.model))
    print(f"SRT por palavra pronto: {args.out}")
    print(f"  Origem dos tempos: {'MEDIDO (faster-whisper, modelo ' + args.model + ')' if measured else 'ESTIMADO (proporcional por palavra — não medido)'}")
    print(f"  Palavras: {len(words)} · duração do áudio: {duration:.1f}s")
    print(f"  Nota de origem em: {note_path}")
    if not measured:
        print("  Nunca apresente este SRT como medido.")
    return 0


def cmd_transcribe(args: argparse.Namespace) -> int:
    """Transcrição local com timestamps por palavra (faster-whisper)."""
    if not os.path.exists(args.audio):
        print(f"Erro: áudio não encontrado: {args.audio}", file=sys.stderr)
        return 2
    text = ""
    if args.text_file:
        try:
            with open(args.text_file, encoding="utf-8") as f:
                text = f.read()
        except FileNotFoundError as exc:
            print(f"Erro: {exc}", file=sys.stderr)
            return 2
    try:
        transcription = transcribe_audio(args.audio, model=args.model, language=args.language)
    except FileNotFoundError as exc:
        print(f"Erro: {exc}", file=sys.stderr)
        return 2
    except RuntimeError as exc:
        print(f"Erro: {exc}", file=sys.stderr)
        return 1
    paths = write_transcription_files(transcription, args.out, script_text=text)
    print(f"Transcrição pronta: {paths['json']}")
    print(f"  Fonte: {transcription.source} · modelo: {transcription.model} · "
          f"idioma: {transcription.language}")
    print(f"  Segmentos: {len(transcription.segments)} · "
          f"origem dos tempos: {'MEDIDO' if transcription.measured else 'STUB (não medido)'}")
    print(f"  SRT por segmento: {paths['srt']}")
    if "word_srt" in paths:
        print(f"  SRT por palavra: {paths['word_srt']} (texto do roteiro, tempos medidos)")
        print(f"  Nota de origem: {paths['word_srt_note']}")
    return 0


def cmd_shorts(args: argparse.Namespace) -> int:
    """Vídeo longo vira Shorts verticais 9:16 (capítulos do pack viram cortes)."""
    pack = _load_pack_or_exit(args.pack)
    errors = validate_pack(pack)
    if errors:
        _print_validation_errors(errors)
        return 1
    if not os.path.exists(args.video):
        print(f"Erro: vídeo não encontrado: {args.video}", file=sys.stderr)
        return 2
    srt_text = ""
    if args.srt:
        try:
            with open(args.srt, encoding="utf-8") as f:
                srt_text = f.read()
        except FileNotFoundError as exc:
            print(f"Erro: {exc}", file=sys.stderr)
            return 2
    try:
        cuts = plan_shorts(pack, srt_text, max_sec=args.max_sec)
    except ValueError as exc:
        print(f"Erro: {exc}", file=sys.stderr)
        return 2
    os.makedirs(args.out, exist_ok=True)
    with open(os.path.join(args.out, "shorts-plan.md"), "w", encoding="utf-8") as f:
        f.write(shorts_plan_to_markdown(cuts, args.video, args.max_sec))
    with open(os.path.join(args.out, "shorts-plan.json"), "w", encoding="utf-8") as f:
        f.write(json.dumps(shorts_plan_to_dict(cuts, args.video, args.max_sec), indent=2, ensure_ascii=False))
    with open(os.path.join(args.out, "ffmpeg-plano-shorts.sh"), "w", encoding="utf-8") as f:
        f.write(shorts_ffmpeg_script(cuts, args.video, args.srt or "", args.out, args.max_sec))
    print(f"Plano de Shorts pronto (dry-run): {len(cuts)} Shorts, máx. {args.max_sec}s cada")
    for cut in cuts:
        mid = " — ATENÇÃO: corte no meio da fala" if cut.split_mid_sentence else ""
        print(f"  Short {cut.index + 1}: {cut.title} · {cut.start_sec:.0f}s–{cut.end_sec:.0f}s "
              f"({cut.duration_sec:.0f}s){mid}")
    print(f"  Artefatos em: {args.out.rstrip('/')}/ (shorts-plan.md, shorts-plan.json, ffmpeg-plano-shorts.sh)")
    if not args.approve:
        print("Nenhum MP4 foi produzido (dry-run) — rode com --approve para cortar.")
        return 0
    try:
        report = render_shorts(cuts, args.video, srt_text, args.out)
    except (RuntimeError, FileNotFoundError) as exc:
        print(f"Erro: {exc}", file=sys.stderr)
        return 1
    with open(os.path.join(args.out, "shorts-report.json"), "w", encoding="utf-8") as f:
        f.write(json.dumps(report, indent=2, ensure_ascii=False))
    print("Shorts cortados:")
    for item in report["shorts"]:
        print(f"  {item['file']} · {item['measured_sec']}s · "
              f"{'dentro do limite' if item['within_limit'] else 'ACIMA DO LIMITE'}")
    print(f"  Relatório em: {os.path.join(args.out, 'shorts-report.json')}")
    return 0


def cmd_muse_render(args: argparse.Namespace) -> int:
    """Valida os assets do manifest e, com --approve, monta o vídeo."""
    try:
        manifest = load_manifest(args.manifest)
    except (FileNotFoundError, ValueError, json.JSONDecodeError) as exc:
        print(f"Erro: manifest inválido ({exc})", file=sys.stderr)
        return 2
    if not args.approve:
        from dark_video_generator.stages.muse_render import validate_assets

        validation = validate_assets(manifest, args.assets_dir)
        print(f"Validação de assets (dry-run, sem montar): {manifest['video'].get('title', '')}")
        for scene in validation.scenes:
            print(f"  Cena {scene.index}: narração {scene.narration_file or 'AUSENTE'} "
                  f"({scene.narration_duration_sec:.1f}s) · visual "
                  f"{scene.visual_file or 'AUSENTE'} ({scene.visual_kind})")
        for warning in validation.warnings:
            print(f"  Aviso: {warning}")
        if validation.errors:
            print("Validação REPROVADA:")
            for error in validation.errors:
                print(f"  - {error}")
            return 1
        print("Validação OK — rode com --approve para montar o vídeo.")
        return 0
    try:
        report = run_muse_render(
            manifest, args.assets_dir, args.out or "out/render", approve=True,
            project_root=_project_root(),
        )
    except RuntimeError as exc:
        print(f"Erro na renderização: {exc}", file=sys.stderr)
        return 1
    if not report["validation"]["valid"]:
        print("Validação REPROVADA:")
        for error in report["validation"]["errors"]:
            print(f"  - {error}")
        return 1
    if not report["rendered"]:
        print("Renderização não concluída (ver relatório).", file=sys.stderr)
        return 1
    render = report["render"]
    print(f"Vídeo montado: {report['output_file']}")
    print(f"  Duração: {render['duration_sec']:.1f}s · resolução: "
          f"{render['resolution'][0]}x{render['resolution'][1]} · segmentos: {render['segments']}")
    print(f"  Legendas: {render['srt_origin']} · loudness: -14 LUFS (duas passadas)")
    print("  Auditoria:")
    for check in report["audit"]:
        print(f"    [{'OK' if check['passed'] else 'A CONFIRMAR'}] {check['id']} {check['item']}")
    print(f"  Relatório: {os.path.join(args.out or 'out/render', 'render-report.json')}")
    print("Assista à abertura (0–30 s) e confira se os cortes acompanham a narração (V09).")
    return 0


def cmd_narrate(args: argparse.Namespace) -> int:
    """Planeja e, com --approve, sintetiza a narração cena a cena."""
    pack = _load_pack_or_exit(args.pack)
    errors = validate_pack(pack)
    if errors:
        _print_validation_errors(errors)
        return 1
    root = _project_root()
    _env, config, _google_cfg, registry = _build_env_and_registry(root)
    costs = _load_costs_or_exit()
    try:
        provider_name, provider = resolve_narration_provider(args.provider, registry)
        plan = build_narration_plan(
            pack,
            provider_name=provider_name,
            elevenlabs_config=config,
            budget_usd=costs.budget_usd,
            scene_number=args.scene,
            naming=args.naming,
        )
    except ValueError as exc:
        print(f"Erro: {exc}", file=sys.stderr)
        return 2
    ledger_file = os.path.join(root, costs.ledger_rel_path)
    if not args.approve:
        result = synthesize_narration(
            plan, args.out, provider=provider, approve=False, ledger_path=ledger_file
        )
        provider_label = (
            plan.provider_name
            if plan.provider_name != "none"
            else "nenhum configurado (dry-run sem chave)"
        )
        print(f"Plano de narração pronto (dry-run): {plan.title}")
        print(f"  Provedor: {provider_label}" + (f" · modelo: {plan.model_id}" if plan.model_id else ""))
        print(
            f"  Cenas: {len(plan.scenes)} · Chunks: {plan.total_chunks} · "
            f"Caracteres: {plan.total_chars}"
        )
        print(f"  Duração estimada: {plan.estimated_sec:.1f} s ({plan.estimated_sec / 60:.1f} min)")
        print(
            f"  Custo estimado: US$ {plan.estimated_cost_usd:.2f} "
            f"(orçamento V17: US$ {plan.budget_usd:.2f})"
        )
        if plan.budget_exceeded:
            print(
                f"  V17: estimativa US$ {plan.estimated_cost_usd:.2f} acima do orçamento "
                f"configurado (US$ {plan.budget_usd:.2f}) — a execução real exigirá --approve."
            )
        print(f"  Plano JSON: {result['plan_json']}")
        print(f"  Plano Markdown: {result['plan_md']}")
        print("Nenhum áudio foi produzido (dry-run).")
        return 0
    try:
        result = synthesize_narration(
            plan, args.out, provider=provider, approve=True, ledger_path=ledger_file
        )
    except (RuntimeError, ValueError) as exc:
        print(f"Erro: {exc}", file=sys.stderr)
        return 1
    print(f"Narração produzida com aprovação (--approve): {plan.title}")
    print(
        f"  Provedor: {result['provider']} · Custo estimado: US$ {result['estimated_cost_usd']:.2f}"
    )
    if plan.budget_exceeded:
        print(
            f"  V17: estimativa US$ {plan.estimated_cost_usd:.2f} acima do orçamento "
            f"(US$ {plan.budget_usd:.2f}) — aprovado por --approve."
        )
    print(f"  Áudios produzidos ({len(result['files'])}):")
    for item in result["files"]:
        dur = (
            f"{item['measured_sec']:.2f}s"
            if item["measured_sec"] is not None
            else "duração não medida"
        )
        print(f"    - {item['path']} ({item['chunks']} chunk(s), {item['char_count']} chars, {dur})")
    print(f"  Relatório: {result['report_json']}")
    return 0


def cmd_retime(args: argparse.Namespace) -> int:
    """Re-temporiza cenas, capítulos e planos pelas durações reais medidas por ffprobe."""
    pack = _load_pack_or_exit(args.pack)
    errors = validate_pack(pack)
    if errors:
        _print_validation_errors(errors)
        return 1
    style = _style_or_exit(args)
    root = _project_root()
    styles = load_styles_config(os.path.join(root, "config", "styles.yaml"))
    style_prefix = str((styles.get(style) or {}).get("image_prompt_prefix", ""))
    config, _ = load_configs(root)
    if not os.path.isdir(args.audio_dir):
        print(f"Erro: diretório de áudios não encontrado: {args.audio_dir}", file=sys.stderr)
        return 2
    if not math.isfinite(args.pad_sec) or args.pad_sec < 0.0 or args.pad_sec > 5.0:
        print(
            f"Erro: --pad-sec inválido: {args.pad_sec} (permitido entre 0.0 e 5.0s)",
            file=sys.stderr,
        )
        return 2
    try:
        result = write_retime_artifacts(
            pack,
            args.audio_dir,
            args.out,
            pad_sec=args.pad_sec,
            style_prefix=style_prefix,
            config=config,
        )
    except ValueError as exc:
        msg = str(exc)
        print(f"Erro: {msg}", file=sys.stderr)
        return 2 if "pad_sec inválido" in msg else 1
    except RuntimeError as exc:
        print(f"Erro: {exc}", file=sys.stderr)
        return 1
    report = result["report"]
    print(f"Re-temporização concluída (planos atualizados por ffprobe): {report['title']}")
    print(
        f"  Duração planejada vs medida: {report['planned_total_sec']:.3f}s → "
        f"{report['measured_total_sec']:.3f}s (total re-temporizado: {report['retimed_total_sec']:.3f}s, "
        f"pad: {report['pad_sec']:.1f}s)"
    )
    print(
        f"  Cenas: {len(report['scenes'])} · Capítulos: {report['chapters_before']} → "
        f"{report['chapters_after']} · Estilo: {style}"
    )
    for scene in report["scenes"]:
        audio_name = os.path.basename(scene["audio_file"]) or scene["audio_file"]
        print(
            f"    Cena {scene['scene_number']:02d} ({audio_name}): "
            f"{scene['planned_sec']:.2f}s → {scene['measured_sec']:.2f}s "
            f"[{scene['new_start_sec']:.2f}s–{scene['new_end_sec']:.2f}s, {scene['delta_sec']:+.2f}s]"
        )
    for warning in report["warnings"]:
        print(f"  Aviso: {warning}")
    print(f"  Artefatos em: {args.out.rstrip('/')}/")
    for name in sorted(result["artifacts"]):
        print(f"    - {name}")
    print("Nota: ffmpeg-plano-retimado.sh é um plano para revisão humana — nenhum vídeo foi montado (V09).")
    return 0


def cmd_doctor(args: argparse.Namespace) -> int:
    """Diagnostica ambiente, provedores e ferramentas externas (sem expor chaves)."""
    report = check_environment(_project_root())
    if args.json:
        print(json.dumps(report, indent=2, ensure_ascii=False))
    else:
        print(format_doctor_report(report))
    if args.strict and not report.get("ready_for_full_production"):
        return 1
    return 0


def cmd_generate_visuals(args: argparse.Namespace) -> int:
    """Planeja e, com --approve, produz visuais cena a cena (Imagen + Veo)."""
    pack = _load_pack_or_exit(args.pack)
    errors = validate_pack(pack)
    if errors:
        _print_validation_errors(errors)
        return 1
    style = _style_or_exit(args)
    design = _load_design_or_exit(args.design)
    root = _project_root()
    styles = load_styles_config(os.path.join(root, "config", "styles.yaml"))
    style_prefix = str((styles.get(style) or {}).get("image_prompt_prefix", ""))
    if design and design.image_prompt_prefix:
        style_prefix = design.image_prompt_prefix
    storyboard = build_storyboard(pack, style_prefix=style_prefix)
    try:
        plan = build_visuals_plan(
            pack,
            storyboard,
            style=style,
            preview_only=args.preview_only,
            max_video_clips=args.max_video_clips,
            character_ref=args.character_ref,
        )
    except ValueError as exc:
        print(f"Erro: {exc}", file=sys.stderr)
        return 2
    costs = _load_costs_or_exit()
    _env, _config, _google_cfg, registry = _build_env_and_registry(root)
    ledger_file = os.path.join(root, costs.ledger_rel_path)
    if not args.approve:
        result = generate_visuals(
            plan,
            args.out,
            image_provider=registry.get("image"),
            video_provider=registry.get("video"),
            approve=False,
            ledger_path=ledger_file,
        )
        img_count = sum(1 for task in plan.tasks if task.kind == "image")
        vid_count = sum(1 for task in plan.tasks if task.kind == "video")
        print(f"Plano de visuais pronto (dry-run): {plan.title}")
        print(f"  Estilo: {plan.style} · Proporção: {plan.aspect_ratio}")
        if plan.preview_only:
            print(f"  Modo prévia (V14): até 3 cenas ({len(plan.tasks)} tarefa(s))")
        if plan.character_ref:
            print(f"  Referência de personagem (V19): {plan.character_ref}")
        print(f"  Ativos planejados: {len(plan.tasks)} ({img_count} imagem(ns), {vid_count} vídeo(s))")
        print(f"  Plano JSON: {result['plan_json']}")
        print(f"  Plano Markdown: {result['plan_md']}")
        print("Nenhuma imagem ou vídeo foi produzido (dry-run).")
        return 0
    try:
        result = generate_visuals(
            plan,
            args.out,
            image_provider=registry.get("image"),
            video_provider=registry.get("video"),
            approve=True,
            force=args.force,
            ledger_path=ledger_file,
        )
    except (RuntimeError, ValueError) as exc:
        print(f"Erro: {exc}", file=sys.stderr)
        return 1
    print(f"Visuais processados com aprovação (--approve): {plan.title}")
    print(
        f"  Produzidos agora: {result['produced_count']} · "
        f"Reaproveitados: {result['reused_count']}"
    )
    for item in result["files"]:
        tag = "reaproveitado" if item["reused"] else "produzido"
        print(f"    - {item['path']} ({item['kind']}, {tag})")
    print(f"  Relatório: {result['report_json']}")
    return 0


def _print_produce_dry_run(pack, style: str, res: dict, args: argparse.Namespace) -> None:
    readiness = res.get("readiness") or {}
    missing = readiness.get("missing_for_full_production") or []
    print(f"Plano de produção completa (dry-run): {pack.title}")
    print(f"  Estilo: {style} · Provedor pedido: {args.provider}")
    print(
        f"  Custo estimado de narração: US$ {res['estimated_cost_usd']:.2f} "
        f"(orçamento V17: US$ {res['budget_usd']:.2f})"
    )
    if res.get("budget_exceeded"):
        print(
            f"  V17: estimativa acima do orçamento (US$ {res['budget_usd']:.2f}) — "
            "a execução real exigirá --approve."
        )
    print(
        f"  Prontidão (.env): narração={'OK' if readiness.get('ready_for_narration') else 'PENDENTE'}, "
        f"visuais={'OK' if readiness.get('ready_for_visuals') else 'PENDENTE'}, "
        f"render={'OK' if readiness.get('ready_for_render') else 'PENDENTE'}, "
        f"produção completa={'PRONTO' if readiness.get('ready_for_full_production') else 'INCOMPLETO'}"
    )
    if missing:
        print(f"  Pendências no .env / ambiente: {', '.join(missing)}")
    print(f"  Plano JSON: {res['plan_json']}")
    print(f"  Plano Markdown: {res['plan_md']}")
    print("Nenhum áudio, imagem ou vídeo foi produzido (dry-run).")


def _print_produce_approved(pack, res: dict) -> None:
    if res.get("preview_only"):
        print(res.get("note") or "Prévia V14 concluída (até 3 cenas).")
        print(f"  Ativos em: {res.get('assets_dir')}")
        for item in (res.get("visuals") or {}).get("files", []):
            tag = "reaproveitado" if item.get("reused") else "produzido"
            print(f"    - {item['path']} ({tag})")
        return
    print(f"Produção concluída com aprovação (--approve): {pack.title}")
    print(f"  Vídeo final: {res['video_file']}")
    print(f"  Pacote de publicação: {res['publish_pack_file']}")
    print(f"  Relatório de produção: {res['report_json']}")
    shorts_list = (res.get("shorts") or {}).get("shorts") or []
    if shorts_list:
        print(f"  Shorts 9:16 ({len(shorts_list)}):")
        for item in shorts_list:
            print(f"    - {item['file']} ({item.get('measured_sec', '?')}s)")
    print("Assista à abertura (0–30 s) e confira sincronia e legendas antes de publicar (V09).")


def cmd_produce(args: argparse.Namespace) -> int:
    """Executa produção completa ponta a ponta (dry-run por padrão; --approve renderiza)."""
    pack = _load_pack_or_exit(args.pack)
    errors = validate_pack(pack)
    if errors:
        _print_validation_errors(errors)
        return 1
    style = _style_or_exit(args)
    root = _project_root()
    extra_kwargs: dict[str, object] = {}
    if default_registry is not _ORIG_DEFAULT_REGISTRY:
        _env, config, _google_cfg, reg = _build_env_and_registry(root)
        extra_kwargs["registry"] = reg
        extra_kwargs["elevenlabs_config"] = config
    try:
        res = run_production(
            pack,
            args.out,
            project_root=root,
            style=style,
            design_path=args.design,
            provider_pref=args.provider,
            approve=args.approve,
            approve_motion_map=args.approve_motion_map,
            motion_map_path=args.motion_map,
            music_path=args.music,
            character_ref=args.character_ref,
            preview_only=args.preview_only,
            max_video_clips=args.max_video_clips,
            with_shorts=args.with_shorts,
            force=args.force,
            **extra_kwargs,
        )
    except (FileNotFoundError, ValueError) as exc:
        print(f"Erro: {exc}", file=sys.stderr)
        return 2
    except RuntimeError as exc:
        print(f"Erro: {exc}", file=sys.stderr)
        return 1
    if res.get("blocked"):
        print(res.get("error") or "Execução bloqueada: aprovação pendente (V09).", file=sys.stderr)
        return 1
    if not args.approve:
        _print_produce_dry_run(pack, style, res, args)
    else:
        _print_produce_approved(pack, res)
    return 0


def _register_planning_parsers(sub) -> None:
    plan = sub.add_parser("plan", help="Plano completo em dry-run (sem chave).")
    plan.add_argument("--pack", required=True, help="prompt-pack.json v2.0/v2.1")
    plan.add_argument("--out", required=True, help="diretório de saída do plano")
    plan.add_argument("--style", default="documentary-illustrated", help="preset de estilo (ver config/styles.yaml)")
    plan.add_argument("--design", default=None, help="design.md do canal (acima do preset)")
    plan.add_argument("--aprendizado", default=None, help="aprendizado.md do canal (regras ativas)")
    plan.set_defaults(func=cmd_plan)

    narrate = sub.add_parser("narrate", help="Narração cena a cena (dry-run por padrão; --approve sintetiza).")
    narrate.add_argument("--pack", required=True, help="prompt-pack.json v2.0/v2.1")
    narrate.add_argument("--out", required=True, help="diretório de saída dos áudios e planos")
    narrate.add_argument("--provider", choices=["auto", "elevenlabs", "google-tts", "piper"], default="auto", help="provedor de narração")
    narrate.add_argument("--scene", type=int, default=None, help="só uma cena (1-based, para teste de voz antes de produzir tudo)")
    narrate.add_argument("--naming", choices=["muse", "legacy"], default="muse", help="padrão de nome dos arquivos de áudio")
    narrate.add_argument("--approve", action="store_true", help="aprovação humana: chama o provedor e produz os arquivos (V09; V17 acima do orçamento)")
    narrate.set_defaults(func=cmd_narrate)

    retime = sub.add_parser("retime", help="Re-temporiza cenas e capítulos pelas durações reais do áudio.")
    retime.add_argument("--pack", required=True, help="prompt-pack.json v2.0/v2.1")
    retime.add_argument("--audio-dir", required=True, help="pasta com os áudios por cena (narracao-cenaNN.* ou narracao_NN.*)")
    retime.add_argument("--out", required=True, help="diretório de saída dos artefatos re-temporizados")
    retime.add_argument("--pad-sec", type=float, default=0.0, help="pausa opcional entre cenas em segundos (0.0–5.0)")
    retime.add_argument("--style", default="documentary-illustrated", help="preset de estilo (ver config/styles.yaml)")
    retime.set_defaults(func=cmd_retime)

    slides = sub.add_parser("slides", help="Slide-to-video: deck (.pptx, pasta de imagens ou PDF) vira plano de vídeo.")
    slides.add_argument("--deck", required=True, help="arquivo .pptx, pasta de imagens PNG/JPG ou .pdf")
    slides.add_argument("--out", required=True, help="diretório de saída do plano")
    slides.add_argument("--aspect", default="16:9", choices=["16:9", "9:16"], help="aspecto do vídeo (pad, sem corte)")
    slides.add_argument("--title", default="", help="título do vídeo (default: título do primeiro slide)")
    slides.set_defaults(func=cmd_slides)

    render_manifest = sub.add_parser("render-manifest", help="Emite o render-manifest.json (contrato do provedor Muse).")
    render_manifest.add_argument("--pack", required=True, help="prompt-pack.json v2.0/v2.1")
    render_manifest.add_argument("--out", required=True, help="diretório de saída do manifest")
    render_manifest.add_argument("--style", default="documentary-illustrated", help="preset de estilo (ver config/styles.yaml)")
    render_manifest.add_argument("--design", default=None, help="design.md do canal (acima do preset)")
    render_manifest.add_argument("--density", default="media", choices=["pouca", "media", "alta"], help="densidade do motion map")
    render_manifest.add_argument("--motion-map", default=None, help="motion-map.json existente (ex.: já aprovado) a embutir no manifest")
    render_manifest.add_argument("--sfx-dir", default=None, help="pasta local de SFX (default: assets/sfx do projeto)")
    render_manifest.set_defaults(func=cmd_render_manifest)

    motion_map = sub.add_parser("motion-map", help="Emite o motion map ou aprova o mapa existente.")
    motion_map.add_argument("--pack", default=None, help="prompt-pack.json v2.0/v2.1")
    motion_map.add_argument("--out", default=None, help="diretório de saída do mapa")
    motion_map.add_argument("--density", default="media", choices=["pouca", "media", "alta"], help="densidade do mapa")
    motion_map.add_argument("--approve", action="store_true", help="carimba a aprovação humana no mapa")
    motion_map.add_argument("--map", default=None, help="motion-map.json a aprovar (com --approve)")
    motion_map.set_defaults(func=cmd_motion_map)

    sfx_plan = sub.add_parser("sfx-plan", help="Emite o plano de SFX a partir do motion map.")
    sfx_plan.add_argument("--pack", required=True, help="prompt-pack.json v2.0/v2.1")
    sfx_plan.add_argument("--motion-map", default=None, help="motion-map.json (sem ele, deriva do storyboard)")
    sfx_plan.add_argument("--sfx-dir", default=None, help="pasta local de SFX (default: assets/sfx do projeto)")
    sfx_plan.add_argument("--out", default=None, help="diretório de saída do plano")
    sfx_plan.set_defaults(func=cmd_sfx_plan)


def _register_production_parsers(sub) -> None:
    generate = sub.add_parser("generate", help="Pipeline completo (exige --approve).")
    generate.add_argument("--pack", required=True, help="prompt-pack.json v2.0/v2.1")
    generate.add_argument("--out", required=True, help="diretório de saída")
    generate.add_argument("--approve", action="store_true", help="aprovação humana (V09; V17 se acima do orçamento)")
    generate.add_argument("--style", default="documentary-illustrated", help="preset de estilo (ver config/styles.yaml)")
    generate.add_argument("--design", default=None, help="design.md do canal (acima do preset)")
    generate.add_argument("--aprendizado", default=None, help="aprendizado.md do canal (regras ativas)")
    generate.set_defaults(func=cmd_generate)

    gen_vis = sub.add_parser("generate-visuals", help="Visuais cena a cena via Imagen/Veo (dry-run por padrão; --approve sintetiza).")
    gen_vis.add_argument("--pack", required=True, help="prompt-pack.json v2.0/v2.1")
    gen_vis.add_argument("--out", required=True, help="diretório de saída dos visuais e planos")
    gen_vis.add_argument("--style", default="documentary-illustrated", help="preset de estilo (ver config/styles.yaml)")
    gen_vis.add_argument("--design", default=None, help="design.md do canal (acima do preset)")
    gen_vis.add_argument("--preview-only", action="store_true", help="prévia de estilo em até 3 cenas (V14)")
    gen_vis.add_argument("--max-video-clips", type=int, default=0, help="máximo de clipes Veo (0–2, V13)")
    gen_vis.add_argument("--character-ref", default=None, help="imagem de referência do personagem (V19)")
    gen_vis.add_argument("--force", action="store_true", help="regera arquivos existentes no diretório de saída")
    gen_vis.add_argument("--approve", action="store_true", help="aprovação humana: chama o provedor e produz os ativos (V09)")
    gen_vis.set_defaults(func=cmd_generate_visuals)

    produce = sub.add_parser("produce", help="Produção completa ponta a ponta (dry-run por padrão; --approve renderiza).")
    produce.add_argument("--pack", required=True, help="prompt-pack.json v2.0/v2.1")
    produce.add_argument("--out", required=True, help="diretório de saída")
    produce.add_argument("--style", default="documentary-illustrated", help="preset de estilo (ver config/styles.yaml)")
    produce.add_argument("--design", default=None, help="design.md do canal (acima do preset)")
    produce.add_argument("--provider", choices=["auto", "elevenlabs", "google-tts", "piper"], default="auto", help="provedor de narração")
    produce.add_argument("--motion-map", default=None, help="motion-map.json existente (ex.: já aprovado)")
    produce.add_argument("--approve-motion-map", action="store_true", help="aprova o motion map nesta execução (V09)")
    produce.add_argument("--music", default=None, help="trilha musical original ou licenciada (V08)")
    produce.add_argument("--character-ref", default=None, help="imagem de referência do personagem (V19)")
    produce.add_argument("--preview-only", action="store_true", help="prévia de estilo em até 3 cenas (V14)")
    produce.add_argument("--max-video-clips", type=int, default=0, help="máximo de clipes Veo (0–2, V13)")
    produce.add_argument("--with-shorts", action="store_true", help="corta Shorts 9:16 ao final da produção")
    produce.add_argument("--force", action="store_true", help="regera áudios e visuais já existentes")
    produce.add_argument("--approve", action="store_true", help="aprovação humana: executa provedores e monta o vídeo (V09)")
    produce.set_defaults(func=cmd_produce)

    shorts = sub.add_parser("shorts", help="Vídeo longo vira Shorts verticais 9:16 (capítulos do pack viram cortes).")
    shorts.add_argument("--video", required=True, help="vídeo longo renderizado (.mp4)")
    shorts.add_argument("--pack", required=True, help="prompt pack aprovado (.json)")
    shorts.add_argument("--srt", default=None, help="SRT da narração (para cortar no fim de frase)")
    shorts.add_argument("--out", required=True, help="diretório de saída")
    shorts.add_argument("--max-sec", type=int, default=60, help="duração máxima por Short (15–90, default: 60)")
    shorts.add_argument("--approve", action="store_true", help="aprovação humana: executa o corte com ffmpeg (V09)")
    shorts.set_defaults(func=cmd_shorts)

    muse_render = sub.add_parser("muse-render", help="Valida os assets do manifest e monta o vídeo (exige --approve para montar).")
    muse_render.add_argument("--manifest", required=True, help="render-manifest.json")
    muse_render.add_argument("--assets-dir", required=True, help="pasta com os assets devolvidos pelo agente")
    muse_render.add_argument("--out", default=None, help="diretório de saída do vídeo (default: out/render)")
    muse_render.add_argument("--approve", action="store_true", help="aprovação humana: monta o vídeo (V09)")
    muse_render.set_defaults(func=cmd_muse_render)


def _register_utility_parsers(sub) -> None:
    doctor = sub.add_parser("doctor", help="Diagnostica ambiente, .env, provedores e ferramentas externas.")
    doctor.add_argument("--json", action="store_true", help="imprime o relatório em JSON")
    doctor.add_argument("--strict", action="store_true", help="sai com código 1 se não estiver pronto para produção completa")
    doctor.set_defaults(func=cmd_doctor)

    check_providers = sub.add_parser("check-providers", help="Mostra disponibilidade dos provedores.")
    check_providers.set_defaults(func=cmd_check_providers)

    check_ffmpeg = sub.add_parser("check-ffmpeg", help="Verifica se o ffmpeg está instalado.")
    check_ffmpeg.set_defaults(func=cmd_check_ffmpeg)

    audit = sub.add_parser("audit", help="Audita um prompt pack (V01–V17).")
    audit.add_argument("--pack", required=True, help="prompt-pack.json v2.0/v2.1")
    audit.set_defaults(func=cmd_audit)

    cost = sub.add_parser("cost-estimate", help="Estimativa de custo ElevenLabs do pack.")
    cost.add_argument("--pack", required=True, help="prompt-pack.json v2.0/v2.1")
    cost.set_defaults(func=cmd_cost_estimate)

    cost_report = sub.add_parser("cost-report", help="Quanto gastou: resume o ledger de custos.")
    cost_report.add_argument("--format", choices=["md", "json"], default="md", help="formato do relatório")
    cost_report.add_argument("--currency", choices=["USD", "BRL"], default="USD", help="moeda dos totais")
    cost_report.add_argument("--out", default=None, help="arquivo .md de saída (default: out/cost-report.md)")
    cost_report.set_defaults(func=cmd_cost_report)

    story_select = sub.add_parser("story-select", help="Etapa 0: compara uploads recentes por views/dia.")
    story_select.add_argument("--table", required=True, help="tabela JSON com vídeos recentes do canal")
    story_select.set_defaults(func=cmd_story_select)

    aprendizado = sub.add_parser("aprendizado", help="Caderno de aprendizado: listar, registrar, promover.")
    aprendizado.add_argument("--notebook", default=None, help="aprendizado.md do canal (default: ./aprendizado.md)")
    aprendizado.add_argument("--list", action="store_true", help="lista regras ativas e correções (padrão)")
    aprendizado.add_argument("--add", action="store_true", help="registra uma correção (exige --scene, --wrong, --changed)")
    aprendizado.add_argument("--scene", type=int, default=0, help="cena da correção")
    aprendizado.add_argument("--wrong", default=None, help="o que estava errado")
    aprendizado.add_argument("--changed", default=None, help="o que mudou")
    aprendizado.add_argument("--promote", default=None, help="id da correção a promover (ex.: C1)")
    aprendizado.add_argument("--rule", default=None, help="texto da regra permanente (com --promote)")
    aprendizado.set_defaults(func=cmd_aprendizado)

    word_srt = sub.add_parser("word-srt", help="SRT por palavra: medido (faster-whisper) ou estimado.")
    word_srt.add_argument("--audio", required=True, help="áudio da narração (mp3/wav)")
    word_srt.add_argument("--text", default=None, help="texto da narração (inline)")
    word_srt.add_argument("--text-file", default=None, help="arquivo com o texto da narração")
    word_srt.add_argument("--start", type=float, default=0.0, help="início do segmento em segundos")
    word_srt.add_argument("--model", default="tiny", help="modelo faster-whisper (tiny|base|small)")
    word_srt.add_argument("--out", required=True, help="arquivo .srt de saída")
    word_srt.set_defaults(func=cmd_word_srt)

    transcribe = sub.add_parser("transcribe", help="Transcrição local com timestamps por palavra (faster-whisper).")
    transcribe.add_argument("--audio", required=True, help="áudio ou vídeo com áudio")
    transcribe.add_argument("--out", required=True, help="diretório de saída")
    transcribe.add_argument("--model", default="tiny", help="modelo faster-whisper (default: tiny)")
    transcribe.add_argument("--language", default="pt", help="idioma (default: pt)")
    transcribe.add_argument("--text-file", default=None, help="texto do roteiro (alinha o SRT por palavra)")
    transcribe.set_defaults(func=cmd_transcribe)


def build_parser() -> argparse.ArgumentParser:
    parser = argparse.ArgumentParser(
        prog="dark-video-generator",
        description="Gerador de Vídeo Dark — Documentário Longo (dry-run por padrão).",
    )
    parser.add_argument("--version", action="version", version=f"%(prog)s {__version__}")
    sub = parser.add_subparsers(dest="command", required=True)
    _register_planning_parsers(sub)
    _register_production_parsers(sub)
    _register_utility_parsers(sub)
    return parser


def main(argv: list[str] | None = None) -> int:
    parser = build_parser()
    args = parser.parse_args(argv)
    try:
        return args.func(args)
    except PackValidationError as exc:
        _print_validation_errors(exc.errors)
        return 1


if __name__ == "__main__":
    raise SystemExit(main())
