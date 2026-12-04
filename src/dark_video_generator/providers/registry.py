"""Registro e seleção híbrida de provedores, com fallback.

Regra: tenta o provedor preferido; se ele não estiver disponível, usa o
fallback. Se nenhum estiver disponível, o pipeline segue em dry-run com
o nome vazio — nunca inventa uma produção. Espelha o registry do
AI Video Factory.
"""

from __future__ import annotations

from dark_video_generator.config import ElevenLabsConfig
from dark_video_generator.providers.base import BaseProvider, ProviderNotAvailableError
from dark_video_generator.providers.elevenlabs import ElevenLabsProvider
from dark_video_generator.providers.google_tts import GoogleTTSProvider
from dark_video_generator.providers.image import ImageProvider
from dark_video_generator.providers.piper_tts import PiperTTSProvider
from dark_video_generator.providers.video import VideoProvider


class ProviderRegistry:
    """Catálogo de provedores e seleção com fallback."""

    def __init__(self) -> None:
        self._providers: dict[str, BaseProvider] = {}

    def register(self, provider: BaseProvider) -> None:
        self._providers[provider.name] = provider

    def get(self, name: str) -> BaseProvider | None:
        return self._providers.get(name)

    def available(self) -> list[str]:
        return [n for n, p in self._providers.items() if p.is_available()]

    def select(self, preferred: str, fallback: str) -> BaseProvider:
        """Devolve o preferido se disponível, senão o fallback.

        Levanta ProviderNotAvailableError se nenhum dos dois estiver
        disponível — quem chama decide como lidar (dry-run, por exemplo).
        """
        for name in (preferred, fallback):
            provider = self._providers.get(name)
            if provider is not None and provider.is_available():
                return provider
        raise ProviderNotAvailableError(
            f"nenhum provedor disponível entre '{preferred}' e '{fallback}'"
        )

    def select_or_none(self, preferred: str, fallback: str) -> BaseProvider | None:
        try:
            return self.select(preferred, fallback)
        except ProviderNotAvailableError:
            return None


def default_registry(
    elevenlabs_config: ElevenLabsConfig | None = None,
    google_api_key: str | None = None,
    piper_voice_model: str | None = None,
) -> ProviderRegistry:
    """Registry padrão: ElevenLabs (narração principal) + Google TTS (fallback)
    + Piper local (opcional, sem chave — ver docs/PROVIDERS-LOCAIS.md)."""
    registry = ProviderRegistry()
    registry.register(ElevenLabsProvider(config=elevenlabs_config))
    registry.register(GoogleTTSProvider(api_key=google_api_key))
    registry.register(PiperTTSProvider(voice_model=piper_voice_model))
    registry.register(ImageProvider(api_key=google_api_key))
    registry.register(VideoProvider(api_key=google_api_key))
    return registry
