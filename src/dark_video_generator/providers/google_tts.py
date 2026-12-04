"""Stub do provedor Google TTS — fallback de narração.

TODO: integrar a API real do Google Cloud Text-to-Speech quando a chave
estiver configurada. Enquanto for stub, ``synthesize()`` nunca afirma
que áudio foi produzido: em dry-run devolve um plano; fora do dry-run,
levanta NotImplementedError.
"""

from __future__ import annotations

from dark_video_generator.config import is_placeholder
from dark_video_generator.providers.base import BaseProvider


class GoogleTTSProvider(BaseProvider):
    name = "google-tts"

    def is_available(self) -> bool:
        return bool(self.api_key) and not is_placeholder(self.api_key)

    def estimate_cost_usd(self, char_count: int) -> float:
        # Estimativa provisória — confirmar a tabela do Google Cloud TTS
        # antes de qualquer uso real. Ver docs/COSTS.md.
        return round(char_count / 1_000_000 * 16.0, 2)

    def synthesize(self, text: str, dry_run: bool = True, **kwargs) -> dict:
        if dry_run:
            return {
                "status": "dry-run",
                "provider": self.name,
                "chunks": 1,
                "total_chars": len(text or ""),
                "estimated_cost_usd": self.estimate_cost_usd(len(text or "")),
                "audio_produced": False,
                "note": "Plano de narração (dry-run, fallback Google TTS): nenhum áudio foi produzido.",
            }
        raise NotImplementedError(
            "GoogleTTSProvider é um stub: configure GOOGLE_API_KEY e "
            "implemente a chamada real ao Google Cloud TTS antes de produzir narração."
        )
