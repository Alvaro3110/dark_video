"""Provedor real de imagem via Google Imagen (API Gemini ``:predict``).

O plano de imagem (prompt + licença) é determinístico em ``dry_run=True``;
em ``dry_run=False`` exige ``GOOGLE_API_KEY`` no ``.env`` (V02) e gera a
imagem via ``generativelanguage.googleapis.com`` usando apenas stdlib.
"""

from __future__ import annotations

import base64
import json
import os
import time
import urllib.error
import urllib.request

from dark_video_generator.config import is_placeholder
from dark_video_generator.providers.base import BaseProvider, ProviderNotAvailableError

LICENSE_NOTE = (
    "Domínio público (Wikimedia Commons) ou original; "
    "nunca clipe de TV ou de terceiros (Y09/V03)."
)
DEFAULT_IMAGEN_MODEL = "imagen-3.0-generate-002"
IMAGEN_ENDPOINT_TEMPLATE = (
    "https://generativelanguage.googleapis.com/v1beta/models/{model_id}:predict"
)
VALID_ASPECT_RATIOS = ("16:9", "9:16")
NO_RETRY_HTTP_CODES = (400, 401, 403)


def _post_imagen_json(
    url: str,
    payload: dict,
    *,
    headers: dict[str, str],
    retries: int,
    timeout: float,
    sleep_fn,
) -> dict:
    """Executa POST JSON no endpoint Imagen com retry exponencial."""
    if retries < 1:
        raise ValueError("retries deve ser >= 1")
    body = json.dumps(payload).encode("utf-8")
    last_error: Exception | None = None
    for attempt in range(1, retries + 1):
        request = urllib.request.Request(
            url,
            data=body,
            headers=headers,
            method="POST",
        )
        try:
            with urllib.request.urlopen(request, timeout=timeout) as response:
                raw = response.read()
        except urllib.error.HTTPError as exc:
            last_error = exc
            if exc.code in NO_RETRY_HTTP_CODES:
                break
            if attempt < retries:
                sleep_fn(2 ** attempt)
            continue
        except (urllib.error.URLError, TimeoutError) as exc:
            last_error = exc
            if attempt < retries:
                sleep_fn(2 ** attempt)
            continue
        try:
            data = json.loads(raw.decode("utf-8"))
        except (UnicodeDecodeError, json.JSONDecodeError) as exc:
            raise ProviderNotAvailableError(
                f"Google Imagen retornou resposta JSON inválida: {exc}"
            ) from exc
        if not isinstance(data, dict):
            raise ProviderNotAvailableError("Google Imagen retornou payload JSON inesperado.")
        return data
    raise ProviderNotAvailableError(
        f"Google Imagen falhou após {retries} tentativa(s): {last_error}"
    )


def _decode_imagen_prediction(data: dict) -> tuple[bytes, str]:
    """Extrai bytes decodificados e mimeType de predictions[0]."""
    predictions = data.get("predictions")
    if not isinstance(predictions, list) or not predictions or not isinstance(predictions[0], dict):
        raise ProviderNotAvailableError(
            "Google Imagen não retornou predictions válidas na resposta."
        )
    first = predictions[0]
    b64 = first.get("bytesBase64Encoded")
    if not isinstance(b64, str) or not b64.strip():
        raise ProviderNotAvailableError(
            "Google Imagen não retornou bytesBase64Encoded na resposta."
        )
    try:
        img = base64.b64decode("".join(b64.split()), validate=True)
    except (ValueError, TypeError) as exc:
        raise ProviderNotAvailableError(
            f"Google Imagen retornou bytesBase64Encoded inválido: {exc}"
        ) from exc
    if not img:
        raise ProviderNotAvailableError("Google Imagen retornou imagem vazia.")
    mime = str(first.get("mimeType") or "image/png")
    return img, mime


class ImageProvider(BaseProvider):
    """Provedor de imagens estáticas via Google Imagen."""

    name = "image"

    def __init__(self, api_key: str | None = None, model_id: str | None = None) -> None:
        super().__init__(api_key=api_key)
        self.model_id = (
            model_id or os.environ.get("GOOGLE_IMAGEN_MODEL") or DEFAULT_IMAGEN_MODEL
        )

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
        """Planeja (dry_run=True) ou produz imagem real via Google Imagen."""
        if dry_run:
            return {
                "status": "dry-run",
                "provider": self.name,
                "image_prompt": self.plan_image_prompt(text, kwargs.get("title", "")),
                "license_note": LICENSE_NOTE,
                "image_produced": False,
                "note": "Plano de imagem (dry-run): nenhuma imagem foi produzida.",
            }
        if not self.is_available():
            raise ProviderNotAvailableError(
                "ImageProvider indisponível: configure GOOGLE_API_KEY no .env (nunca no código)."
            )
        aspect_ratio = kwargs.get("aspect_ratio", "16:9")
        if aspect_ratio is None:
            aspect_ratio = "16:9"
        aspect_ratio = str(aspect_ratio)
        if aspect_ratio not in VALID_ASPECT_RATIOS:
            raise ValueError(
                f"aspect_ratio inválido: '{aspect_ratio}' (válidos: {', '.join(VALID_ASPECT_RATIOS)})"
            )
        retries = int(kwargs.get("retries", 3))
        timeout = float(kwargs.get("timeout", 60))
        sleep_fn = kwargs.get("sleep_fn", time.sleep)
        url = IMAGEN_ENDPOINT_TEMPLATE.format(model_id=self.model_id)
        headers = {
            "x-goog-api-key": self.api_key or "",
            "Content-Type": "application/json",
        }
        payload = {
            "instances": [{"prompt": text}],
            "parameters": {"sampleCount": 1, "aspectRatio": aspect_ratio},
        }
        data = _post_imagen_json(
            url,
            payload,
            headers=headers,
            retries=retries,
            timeout=timeout,
            sleep_fn=sleep_fn,
        )
        img, mime = _decode_imagen_prediction(data)
        return {
            "status": "ok",
            "provider": self.name,
            "model_id": self.model_id,
            "aspect_ratio": aspect_ratio,
            "mime_type": mime,
            "bytes": len(img),
            "image_produced": True,
            "image_bytes": img,
            "license_note": LICENSE_NOTE,
        }
