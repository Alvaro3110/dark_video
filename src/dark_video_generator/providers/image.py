"""Stub do provedor de imagem (estilo Google Imagen).

TODO: integrar a API real quando a chave estiver configurada. O plano de
imagem (prompt + licença) é lógica real; a produção da imagem é stub.
"""

from __future__ import annotations

from dark_video_generator.config import is_placeholder
from dark_video_generator.providers.base import BaseProvider

LICENSE_NOTE = (
    "Domínio público (Wikimedia Commons) ou original; "
    "nunca clipe de TV ou de terceiros (Y09/V03)."
)


class ImageProvider(BaseProvider):
    name = "image"

    def is_available(self) -> bool:
        return bool(self.api_key) and not is_placeholder(self.api_key)

    def estimate_cost_usd(self, char_count: int) -> float:
        return 0.0

    def plan_image_prompt(self, scene_visual_direction: str, title: str) -> str:
        """Prompt de imagem determinístico a partir da direção visual da cena."""
        direction = (scene_visual_direction or "").strip()
        base = f"Documentário educativo em português, estilo sóbrio e cinematográfico. {title}."
        if direction:
            base += f" Direção visual: {direction}."
        base += " Sem texto inventado na imagem, sem marca d'água, sem rosto de celebridade."
        return base

    def synthesize(self, text: str, dry_run: bool = True, **kwargs) -> dict:
        if dry_run:
            return {
                "status": "dry-run",
                "provider": self.name,
                "image_prompt": self.plan_image_prompt(text, kwargs.get("title", "")),
                "license_note": LICENSE_NOTE,
                "image_produced": False,
                "note": "Plano de imagem (dry-run): nenhuma imagem foi produzida.",
            }
        raise NotImplementedError(
            "ImageProvider é um stub: configure GOOGLE_API_KEY e implemente "
            "a chamada real ao provedor de imagem antes de produzir imagens."
        )
