"""Métricas: contadores de estágios, fallbacks e erros."""

from __future__ import annotations


class MetricsCollector:
    """Contadores simples, em memória, por execução do pipeline."""

    def __init__(self) -> None:
        self._counters: dict[str, int] = {}

    def increment(self, key: str, amount: int = 1) -> None:
        self._counters[key] = self._counters.get(key, 0) + amount

    def get(self, key: str) -> int:
        return self._counters.get(key, 0)

    def snapshot(self) -> dict[str, int]:
        return dict(self._counters)
