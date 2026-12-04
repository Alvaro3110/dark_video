"""Provedores de narração, imagem e vídeo (interfaces + stubs honestos)."""

from __future__ import annotations

from dark_video_generator.providers.base import BaseProvider, ProviderNotAvailableError
from dark_video_generator.providers.elevenlabs import ElevenLabsProvider
from dark_video_generator.providers.google_tts import GoogleTTSProvider
from dark_video_generator.providers.image import ImageProvider
from dark_video_generator.providers.video import VideoProvider

__all__ = [
    "BaseProvider",
    "ProviderNotAvailableError",
    "ElevenLabsProvider",
    "GoogleTTSProvider",
    "ImageProvider",
    "VideoProvider",
]
