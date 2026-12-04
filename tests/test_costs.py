"""Testes do ledger de custos e do guardrail V17 (v0.1.3)."""

import json
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "src"))

from dark_video_generator.observability.cost_ledger import (  # noqa: E402
    LedgerEntry,
    append_entry,
    check_budget,
    format_report_md,
    load_entries,
    rate_is_stale,
    summarize,
    to_brl,
)


def _entry(**overrides):
    data = dict(
        ts="2026-12-04T10:00:00-03:00",
        video="video-teste",
        project="dark-video-generator",
        provider="elevenlabs",
        item="narracao",
        quantity=4528,
        unit="caracteres",
        unit_price_usd=0.08,
        total_usd=0.36,
        price_unverified=False,
        dry_run=False,
        source="elevenlabs.io/pricing",
        verified_at="2026-12-04",
    )
    data.update(overrides)
    return LedgerEntry(**data)


def test_ledger_append_and_load_roundtrip(tmp_path):
    path = tmp_path / "cost-ledger.jsonl"
    append_entry(str(path), _entry())
    append_entry(str(path), _entry(video="outro-video", total_usd=0.80))
    entries = load_entries(str(path))
    assert len(entries) == 2
    assert entries[1].video == "outro-video"
    assert json.loads(path.read_text(encoding="utf-8").splitlines()[0])["schema_version"] == 1


def test_load_missing_ledger_is_empty(tmp_path):
    assert load_entries(str(tmp_path / "inexistente.jsonl")) == []


def test_dry_run_never_counts_as_spent():
    entries = [_entry(dry_run=True, total_usd=5.0), _entry(total_usd=0.36)]
    summary = summarize(entries)
    assert summary["total_real_usd"] == 0.36
    assert summary["total_dry_run_estimate_usd"] == 5.0
    assert summary["dry_runs"] == 1


def test_unverified_price_never_produces_fake_total():
    entries = [_entry(price_unverified=True, unit_price_usd=None, total_usd=0.0),
               _entry(total_usd=0.36)]
    summary = summarize(entries)
    assert summary["total_real_usd"] == 0.36
    assert summary["unverified_count"] == 1
    assert summary["by_provider_usd"] == {"elevenlabs": 0.36}


def test_brl_conversion_uses_configured_rate():
    assert to_brl(0.36, 5.40) == 1.94
    assert to_brl(10.0, 5.0) == 50.0


def test_format_report_md_plain_language():
    summary = summarize([_entry(total_usd=0.36), _entry(total_usd=0.80)])
    report = format_report_md(summary, 5.40, "2026-12-04")
    assert "US$ 1.16" in report
    assert "R$ 6.26" in report
    assert "video-teste" in report


def test_budget_allows_under_budget():
    blocked, _ = check_budget(0.36, 5.0, approved=False)
    assert blocked is False


def test_budget_blocks_above_without_approve():
    blocked, message = check_budget(10.0, 5.0, approved=False)
    assert blocked is True
    assert "V17" in message
    assert "--approve" in message


def test_budget_allows_above_with_approve():
    blocked, message = check_budget(10.0, 5.0, approved=True)
    assert blocked is False
    assert "V17" in message


def test_rate_stale_after_90_days():
    assert rate_is_stale("2026-12-04", 90, today="2026-12-04") is False
    assert rate_is_stale("2026-12-04", 90, today="2027-03-05") is True
    assert rate_is_stale("", 90, today="2026-12-04") is True
