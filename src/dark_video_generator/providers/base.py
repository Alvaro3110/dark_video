"""Interface abstrata dos provedores.

Espelha o padrão do AI Video Factory (``providers/base.py``): nenhum
estágio depende de um provedor específico. Um provedor sem chave
configurada responde ``is_available() == False`` e o registry faz
fallback — nunca inventa uma saída.
"""

from __future__ import annotations

from abc import ABC, abstractmethod


class ProviderNotAvailableError(RuntimeError):
    """Provedor indisponível (ex.: chave não configurada)."""


class BaseProvider(ABC):
    """Contrato que todo provedor precisa cumprir."""

    name: str = "base"

    def __init__(self, api_key: str | None = None) -> None:
        self.api_key = api_key

    @abstractmethod
    def is_available(self) -> bool:
        """True somente quando o provedor está configurado e pode ser usado."""
        raise NotImplementedError

    @abstractmethod
    def estimate_cost_usd(self, char_count: int) -> float:
        """Custo estimado (USD) para o volume informado. Estimativa, não fatura."""
        raise NotImplementedError

    @abstractmethod
    def synthesize(self, text: str, **kwargs) -> dict:
        """Produz áudio/imagem/vídeo ou levanta NotImplementedError (stub).

        Em dry-run, nenhum provedor chama API real. O retorno em dry-run é
        sempre um plano (``{"status": "dry-run", ...}``), nunca um arquivo.
        """
        raise NotImplementedError
