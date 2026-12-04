"""Ledger de custos — "quanto gastou" (v0.1.3).

Mesmo formato JSONL do dark-script-engine (`cost_ledger.py`): uma linha
por execução, com `dry_run` separando estimativa de gasto real. Taxas
vivem SÓ em `config/costs.yaml` — nunca no código.
"""

from __future__ import annotations

import json
import os
from dataclasses import asdict, dataclass
from datetime import date, datetime


@dataclass
class LedgerEntry:
    ts: str
    video: str
    project: str
    provider: str
    item: str
    quantity: float
    unit: str
    unit_price_usd: float | None
    total_usd: float
    price_unverified: bool = False
    dry_run: bool = False
    source: str = ""
    verified_at: str = ""
    schema_version: int = 1


def ledger_path(project_root: str, costs_config: dict | None = None) -> str:
    rel = (costs_config or {}).get("ledger_path", "out/cost-ledger.jsonl")
    return os.path.join(project_root, rel)


def append_entry(path: str, entry: LedgerEntry) -> None:
    os.makedirs(os.path.dirname(path) or ".", exist_ok=True)
    with open(path, "a", encoding="utf-8") as f:
        f.write(json.dumps(asdict(entry), ensure_ascii=False) + "\n")


def load_entries(path: str) -> list[LedgerEntry]:
    if not os.path.exists(path):
        return []
    entries: list[LedgerEntry] = []
    with open(path, encoding="utf-8") as f:
        for line in f:
            line = line.strip()
            if not line:
                continue
            data = json.loads(line)
            data.setdefault("schema_version", 1)
            entries.append(LedgerEntry(**data))
    return entries


def summarize(entries: list[LedgerEntry]) -> dict:
    real = [e for e in entries if not e.dry_run]
    dry = [e for e in entries if e.dry_run]
    total_real = round(sum(e.total_usd for e in real), 2)
    total_dry = round(sum(e.total_usd for e in dry), 2)
    by_video: dict[str, float] = {}
    by_provider: dict[str, float] = {}
    for e in real:
        by_video[e.video] = round(by_video.get(e.video, 0.0) + e.total_usd, 2)
        by_provider[e.provider] = round(by_provider.get(e.provider, 0.0) + e.total_usd, 2)
    return {
        "total_real_usd": total_real,
        "total_dry_run_estimate_usd": total_dry,
        "runs": len(entries),
        "real_runs": len(real),
        "dry_runs": len(dry),
        "by_video_usd": by_video,
        "by_provider_usd": by_provider,
        "unverified_count": sum(1 for e in entries if e.price_unverified),
    }


def to_brl(amount_usd: float, rate_usd_brl: float) -> float:
    return round(amount_usd * rate_usd_brl, 2)


def rate_is_stale(verified_at: str, stale_after_days: int = 90, today: str | None = None) -> bool:
    """True quando a taxa verificada tem mais de `stale_after_days` dias."""
    if not verified_at:
        return True
    try:
        verified = date.fromisoformat(verified_at)
    except ValueError:
        return True
    ref = date.fromisoformat(today) if today else date.today()
    return (ref - verified).days > stale_after_days


def check_budget(estimated_cost_usd: float, budget_usd: float, approved: bool) -> tuple[bool, str]:
    """Guardrail V17: custo acima do orçamento exige --approve.

    Devolve (bloqueado, mensagem). Dry-run nunca é bloqueado por aqui:
    quem decide é o chamador — o dry-run sempre imprime a estimativa.
    """
    if estimated_cost_usd <= budget_usd:
        return False, ""
    if approved:
        return False, (
            f"V17: custo estimado US$ {estimated_cost_usd:.2f} acima do orçamento "
            f"US$ {budget_usd:.2f} — aprovado por --approve, prosseguindo."
        )
    return True, (
        f"V17: custo estimado US$ {estimated_cost_usd:.2f} acima do orçamento "
        f"US$ {budget_usd:.2f} — rode com --approve após revisar a estimativa."
    )


def format_report_md(summary: dict, rate_usd_brl: float, rate_date: str) -> str:
    lines = [
        "# Relatório de custos — Gerador de Vídeo Dark",
        "",
        f"**Total gasto (real): US$ {summary['total_real_usd']:.2f}**",
    ]
    if rate_usd_brl:
        lines.append(
            f"**Total gasto (real): R$ {to_brl(summary['total_real_usd'], rate_usd_brl):.2f}** "
            f"(taxa US$ 1 = R$ {rate_usd_brl:.2f}, {rate_date} — conferir antes de gastar)."
        )
    lines += [
        f"Estimado em dry-run (não gasto): US$ {summary['total_dry_run_estimate_usd']:.2f}",
        f"Execuções: {summary['runs']} ({summary['real_runs']} reais, {summary['dry_runs']} dry-run)",
        f"Itens com preço não verificado: {summary['unverified_count']} (total 0 — nunca inventado)",
        "",
        "## Por vídeo (gasto real)",
        "",
    ]
    for video, total in sorted(summary["by_video_usd"].items(), key=lambda kv: -kv[1]):
        lines.append(f"- {video}: US$ {total:.2f}")
    lines += ["", "## Por provedor (gasto real)", ""]
    for provider, total in sorted(summary["by_provider_usd"].items(), key=lambda kv: -kv[1]):
        lines.append(f"- {provider}: US$ {total:.2f}")
    lines.append("")
    return "\n".join(lines)


def plain_summary(summary: dict) -> str:
    """Resumo em linguagem simples para o CLI."""
    return (
        f"Este projeto gastou ~US$ {summary['total_real_usd']:.2f} em "
        f"{summary['real_runs']} execução(ões) real(is) "
        f"(+ US$ {summary['total_dry_run_estimate_usd']:.2f} estimados em "
        f"dry-run, não gastos)."
    )


def utcnow_iso() -> str:
    return datetime.now().astimezone().isoformat(timespec="seconds")
