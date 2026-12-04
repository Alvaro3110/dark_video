"""Controle de custo estimado (nada é cobrado de verdade no dry-run).

As taxas vêm de ``config/providers.yaml`` (com ``verified_at``) — nunca
fixas no código. Toda estimativa carrega o aviso de conferir a fonte
antes de rodar (ver docs/COSTS.md).
"""

from __future__ import annotations

from dark_video_generator.config import ElevenLabsConfig
from dark_video_generator.models import CostEstimate


class CostTracker:
    """Soma custos estimados por estágio/provedor."""

    def __init__(self) -> None:
        self._entries: list[tuple[str, float]] = []

    def add(self, label: str, amount_usd: float) -> None:
        if amount_usd < 0:
            raise ValueError("custo estimado não pode ser negativo")
        self._entries.append((label, amount_usd))

    @property
    def total_usd(self) -> float:
        return round(sum(amount for _, amount in self._entries), 2)

    @property
    def entries(self) -> list[tuple[str, float]]:
        return list(self._entries)


def estimate_elevenlabs_cost(
    total_chars: int,
    config: ElevenLabsConfig,
    model_id: str | None = None,
) -> CostEstimate:
    """Estimativa de custo ElevenLabs a partir dos caracteres e da taxa do YAML."""
    model = model_id or config.model_id
    rate = config.rate_for_model(model)
    cost = round(total_chars / 1000.0 * rate, 2)
    minutes = round(total_chars / 1000.0, 2)
    return CostEstimate(
        provider="elevenlabs",
        model_id=model,
        total_chars=total_chars,
        estimated_minutes=minutes,
        rate_per_1000_chars_usd=rate,
        cost_usd=cost,
        verified_at=config.verified_at,
        note=(
            "Estimativa apenas. Taxas verificadas em "
            f"{config.verified_at or 'data não registrada'} — conferir em "
            "elevenlabs.io/pricing antes de rodar."
        ),
    )
