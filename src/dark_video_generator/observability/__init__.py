"""Observabilidade: logs, custo estimado e métricas."""

from __future__ import annotations

from dark_video_generator.observability.cost import CostTracker, estimate_elevenlabs_cost
from dark_video_generator.observability.cost_ledger import (
    LedgerEntry,
    append_entry,
    check_budget,
    format_report_md,
    ledger_path,
    load_entries,
    plain_summary,
    rate_is_stale,
    summarize,
    to_brl,
    utcnow_iso,
)
from dark_video_generator.observability.logging import get_logger
from dark_video_generator.observability.metrics import MetricsCollector

__all__ = [
    "CostTracker",
    "estimate_elevenlabs_cost",
    "get_logger",
    "MetricsCollector",
    "LedgerEntry",
    "append_entry",
    "check_budget",
    "format_report_md",
    "ledger_path",
    "load_entries",
    "plain_summary",
    "rate_is_stale",
    "summarize",
    "to_brl",
    "utcnow_iso",
]
