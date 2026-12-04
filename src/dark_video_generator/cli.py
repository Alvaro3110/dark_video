"""CLI do Gerador de Vídeo Dark.

Comandos (mensagens em pt-BR; códigos de saída: 0 sucesso, 1 falha de
validação/conformidade ou bloqueio por falta de aprovação, 2 erro de uso):

  plan           --pack <prompt-pack.json> --out out/ [--style <preset>]  (dry-run, sem chave)
  generate       --pack <pack> --out out/ --approve [--style <preset>]
  slides         --deck <deck.pptx|pasta|deck.pdf> --out out/ [--aspect 16:9|9:16]
  cost-report    [--format md|json] [--currency USD|BRL] [--out out/cost-report.md]
  story-select   --table <tabela.json>   (compara views/dia de uploads recentes; tabela humana)
  audit          --pack <pack>
  check-providers
  check-ffmpeg
  cost-estimate  --pack <pack>

Em dry-run, nada é produzido de fato: só planos, manifestos e estimativas.
A palavra "gerado" nunca é usada para saídas de dry-run.
"""

from __future__ import annotations

import argparse
import json
import os
import sys

from dark_video_generator import __version__
from dark_video_generator.config import (
    CostsConfig,
    ElevenLabsConfig,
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
    build_slide_plan,
    check_ffmpeg,
    load_candidates_table,
    parse_deck,
    select_story,
    slide_plan_to_ffmpeg,
    slide_plan_to_json,
    slide_plan_to_markdown,
    slide_plan_to_srt,
)
from dark_video_generator.stages.ingest import PackValidationError, load_pack, validate_pack

logger = get_logger(__name__)


def _project_root() -> str:
    return os.path.join(os.path.dirname(os.path.abspath(__file__)), "..", "..")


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
    result = pipeline.run(pack, args.out, dry_run=True, approve=False, style=style)
    print(f"Plano pronto (dry-run): {pack.title}")
    print(f"  Estilo: {style}")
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
    result = pipeline.run(pack, args.out, dry_run=False, approve=True, style=style)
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
    try:
        providers = load_providers_config(os.path.join(root, "config", "providers.yaml"))
    except FileNotFoundError:
        providers = {}
    env = dict(os.environ)
    env.update(load_env_file(os.path.join(root, ".env")))
    config = ElevenLabsConfig.from_env_and_yaml(env, providers)
    registry = default_registry(config, google_api_key=env.get("GOOGLE_API_KEY"))
    print("Provedores:")
    for name in ("elevenlabs", "google-tts", "image", "video"):
        provider = registry.get(name)
        status = "disponível" if provider and provider.is_available() else "indisponível (sem chave)"
        print(f"  - {name}: {status}")
    print(f"ElevenLabs — modelo: {config.model_id} · voz configurada: {'sim' if config.voice_id else 'não'}")
    print(f"ElevenLabs — taxas verificadas em: {config.verified_at or 'não registrada'} (conferir elevenlabs.io/pricing)")
    if not config.configured:
        print("Sem chave ElevenLabs configurada: o pipeline segue em dry-run (plano apenas).")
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


def build_parser() -> argparse.ArgumentParser:
    parser = argparse.ArgumentParser(
        prog="dark-video-generator",
        description="Gerador de Vídeo Dark — Documentário Longo (dry-run por padrão).",
    )
    parser.add_argument("--version", action="version", version=f"%(prog)s {__version__}")
    sub = parser.add_subparsers(dest="command", required=True)

    plan = sub.add_parser("plan", help="Plano completo em dry-run (sem chave).")
    plan.add_argument("--pack", required=True, help="prompt-pack.json v2.0/v2.1")
    plan.add_argument("--out", required=True, help="diretório de saída do plano")
    plan.add_argument("--style", default="documentary-illustrated", help="preset de estilo (ver config/styles.yaml)")
    plan.set_defaults(func=cmd_plan)

    generate = sub.add_parser("generate", help="Pipeline completo (exige --approve).")
    generate.add_argument("--pack", required=True, help="prompt-pack.json v2.0/v2.1")
    generate.add_argument("--out", required=True, help="diretório de saída")
    generate.add_argument("--approve", action="store_true", help="aprovação humana (V09; V17 se acima do orçamento)")
    generate.add_argument("--style", default="documentary-illustrated", help="preset de estilo (ver config/styles.yaml)")
    generate.set_defaults(func=cmd_generate)

    slides = sub.add_parser("slides", help="Slide-to-video: deck (.pptx, pasta de imagens ou PDF) vira plano de vídeo.")
    slides.add_argument("--deck", required=True, help="arquivo .pptx, pasta de imagens PNG/JPG ou .pdf")
    slides.add_argument("--out", required=True, help="diretório de saída do plano")
    slides.add_argument("--aspect", default="16:9", choices=["16:9", "9:16"], help="aspecto do vídeo (pad, sem corte)")
    slides.add_argument("--title", default="", help="título do vídeo (default: título do primeiro slide)")
    slides.set_defaults(func=cmd_slides)

    cost_report = sub.add_parser("cost-report", help="Quanto gastou: resume o ledger de custos.")
    cost_report.add_argument("--format", choices=["md", "json"], default="md", help="formato do relatório")
    cost_report.add_argument("--currency", choices=["USD", "BRL"], default="USD", help="moeda dos totais")
    cost_report.add_argument("--out", default=None, help="arquivo .md de saída (default: out/cost-report.md)")
    cost_report.set_defaults(func=cmd_cost_report)

    story_select = sub.add_parser("story-select", help="Etapa 0: compara uploads recentes por views/dia.")
    story_select.add_argument("--table", required=True, help="tabela JSON com vídeos recentes do canal")
    story_select.set_defaults(func=cmd_story_select)

    audit = sub.add_parser("audit", help="Audita um prompt pack (V01–V17).")
    audit.add_argument("--pack", required=True, help="prompt-pack.json v2.0/v2.1")
    audit.set_defaults(func=cmd_audit)

    check_providers = sub.add_parser("check-providers", help="Mostra disponibilidade dos provedores.")
    check_providers.set_defaults(func=cmd_check_providers)

    check_ffmpeg = sub.add_parser("check-ffmpeg", help="Verifica se o ffmpeg está instalado.")
    check_ffmpeg.set_defaults(func=cmd_check_ffmpeg)

    cost = sub.add_parser("cost-estimate", help="Estimativa de custo ElevenLabs do pack.")
    cost.add_argument("--pack", required=True, help="prompt-pack.json v2.0/v2.1")
    cost.set_defaults(func=cmd_cost_estimate)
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
