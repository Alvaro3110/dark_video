"""Stub do provedor de vídeo/B-roll (estilo Google Veo / Flow).

TODO: integrar a API real quando a chave estiver configurada. B-roll de
terceiros nunca é reutilizado: só clipe original produzido pelo canal
ou imagem licenciada animada (Ken Burns). Ver specs/VISUALS.md.
"""

from __future__ import annotations

from dark_video_generator.config import is_placeholder
from dark_video_generator.providers.base import BaseProvider


class VideoProvider(BaseProvider):
    name = "video"

    def is_available(self) -> bool:
        return bool(self.api_key) and not is_placeholder(self.api_key)

    def estimate_cost_usd(self, char_count: int) -> float:
        return 0.0

    def plan_broll(self, broll_prompts: list[str]) -> list[dict]:
        """Manifesto de B-roll planejado: cada prompt vira um item com licença."""
        return [
            {
                "prompt": prompt,
                "license": "original (produzido pelo canal) ou domínio público",
                "status": "dry-run",
            }
            for prompt in (broll_prompts or [])
        ]

    def synthesize(self, text: str, dry_run: bool = True, **kwargs) -> dict:
        if dry_run:
            return {
                "status": "dry-run",
                "provider": self.name,
                "broll": self.plan_broll(kwargs.get("broll_prompts", [])),
                "video_produced": False,
                "note": "Plano de B-roll (dry-run): nenhum vídeo foi produzido.",
            }
        raise NotImplementedError(
            "VideoProvider é um stub: configure GOOGLE_API_KEY e implemente "
            "a chamada real ao provedor de vídeo (Veo/Flow) antes de produzir B-roll."
        )
