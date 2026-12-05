"""Provedor real de vídeo/B-roll via Google Veo (``:predictLongRunning``).

Respeita o guardrail **V13** (stills-first: clipe limitado a 1–8 s) e
o guardrail **V19** (referência visual do personagem via ``image_bytes``).
B-roll de terceiros nunca é reutilizado; ver ``specs/VISUALS.md``.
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

DEFAULT_VEO_MODEL = "veo-2.0-generate-001"
VEO_API_BASE = "https://generativelanguage.googleapis.com/v1beta"
VALID_ASPECT_RATIOS = ("16:9", "9:16")
NO_RETRY_HTTP_CODES = (400, 401, 403)


def _http_bytes_with_retry(
    url: str,
    *,
    method: str = "GET",
    payload: dict | None = None,
    headers: dict[str, str] | None = None,
    retries: int = 3,
    timeout: float = 60,
    sleep_fn=time.sleep,
) -> bytes:
    """Executa requisição HTTP com retry exponencial (sem retry em 400/401/403)."""
    if retries < 1:
        raise ValueError("retries deve ser >= 1")
    body = json.dumps(payload).encode("utf-8") if payload is not None else None
    last_error: Exception | None = None
    for attempt in range(1, retries + 1):
        request = urllib.request.Request(
            url,
            data=body,
            headers=headers or {},
            method=method,
        )
        try:
            with urllib.request.urlopen(request, timeout=timeout) as response:
                return response.read()
        except urllib.error.HTTPError as exc:
            last_error = exc
            if exc.code in NO_RETRY_HTTP_CODES:
                break
            if attempt < retries:
                sleep_fn(2 ** attempt)
        except (urllib.error.URLError, TimeoutError) as exc:
            last_error = exc
            if attempt < retries:
                sleep_fn(2 ** attempt)
    raise ProviderNotAvailableError(
        f"Google Veo falhou após {retries} tentativa(s): {last_error}"
    )


def _http_json_with_retry(
    url: str,
    *,
    method: str = "GET",
    payload: dict | None = None,
    headers: dict[str, str] | None = None,
    retries: int = 3,
    timeout: float = 60,
    sleep_fn=time.sleep,
) -> dict:
    """Executa requisição HTTP e decodifica JSON como dict."""
    raw = _http_bytes_with_retry(
        url,
        method=method,
        payload=payload,
        headers=headers,
        retries=retries,
        timeout=timeout,
        sleep_fn=sleep_fn,
    )
    try:
        data = json.loads(raw.decode("utf-8"))
    except (UnicodeDecodeError, json.JSONDecodeError) as exc:
        raise ProviderNotAvailableError(
            f"Google Veo retornou resposta JSON inválida: {exc}"
        ) from exc
    if not isinstance(data, dict):
        raise ProviderNotAvailableError("Google Veo retornou payload JSON inesperado.")
    return data


def _poll_veo_operation(
    initial_op: dict,
    *,
    api_key: str,
    poll_interval: float,
    max_polls: int,
    retries: int,
    timeout: float,
    sleep_fn,
) -> dict:
    """Faz polling na operação assíncrona até ``done: true`` ou erro/timeout."""
    if initial_op.get("error"):
        raise ProviderNotAvailableError(
            f"Google Veo retornou erro na operação: {initial_op['error']}"
        )
    if initial_op.get("done") is True:
        return initial_op
    op_name = initial_op.get("name")
    if not isinstance(op_name, str) or not op_name.strip():
        raise ProviderNotAvailableError(
            "Google Veo não retornou o nome da operação assíncrona."
        )
    op_ref = op_name.strip()
    poll_url = (
        op_ref
        if op_ref.startswith(("http://", "https://"))
        else f"{VEO_API_BASE}/{op_ref.lstrip('/')}"
    )
    poll_headers = {"x-goog-api-key": api_key}
    for poll_idx in range(max_polls):
        current = _http_json_with_retry(
            poll_url,
            method="GET",
            headers=poll_headers,
            retries=retries,
            timeout=timeout,
            sleep_fn=sleep_fn,
        )
        if current.get("error"):
            raise ProviderNotAvailableError(
                f"Google Veo retornou erro na operação: {current['error']}"
            )
        if current.get("done") is True:
            return current
        if poll_idx < max_polls - 1:
            sleep_fn(poll_interval)
    raise ProviderNotAvailableError(
        f"Google Veo expirou após {max_polls} verificações de polling."
    )


def _iter_video_candidates(response: dict) -> list[dict]:
    """Coleta dicionários candidatos que podem conter ``uri`` ou ``bytesBase64Encoded``."""
    candidates: list[dict] = []
    gvr = response.get("generateVideoResponse")
    if isinstance(gvr, dict):
        samples = gvr.get("generatedSamples")
        if isinstance(samples, list) and samples and isinstance(samples[0], dict):
            if isinstance(samples[0].get("video"), dict):
                candidates.append(samples[0]["video"])
            candidates.append(samples[0])
    for key in ("generatedSamples", "generatedVideos", "predictions", "videos"):
        items = response.get(key)
        if isinstance(items, list) and items and isinstance(items[0], dict):
            if isinstance(items[0].get("video"), dict):
                candidates.append(items[0]["video"])
            candidates.append(items[0])
    candidates.append(response)
    return candidates


def _extract_video_bytes(
    op_data: dict,
    *,
    api_key: str,
    retries: int,
    timeout: float,
    sleep_fn,
) -> bytes:
    """Extrai vídeo da resposta (base64 inline ou download via URI)."""
    response = op_data.get("response")
    if not isinstance(response, dict):
        raise ProviderNotAvailableError(
            "Google Veo não retornou campo response na operação concluída."
        )
    for item in _iter_video_candidates(response):
        b64 = item.get("bytesBase64Encoded")
        if isinstance(b64, str) and b64.strip():
            try:
                video = base64.b64decode("".join(b64.split()), validate=True)
            except (ValueError, TypeError) as exc:
                raise ProviderNotAvailableError(
                    f"Google Veo retornou vídeo base64 inválido: {exc}"
                ) from exc
            if not video:
                raise ProviderNotAvailableError("Google Veo retornou vídeo vazio.")
            return video
        uri = item.get("uri")
        if isinstance(uri, str) and uri.strip():
            video = _http_bytes_with_retry(
                uri.strip(),
                method="GET",
                headers={"x-goog-api-key": api_key},
                retries=retries,
                timeout=timeout,
                sleep_fn=sleep_fn,
            )
            if not video:
                raise ProviderNotAvailableError("Google Veo retornou vídeo vazio via URI.")
            return video
    raise ProviderNotAvailableError(
        "Google Veo não retornou URI nem vídeo inline (bytesBase64Encoded)."
    )


class VideoProvider(BaseProvider):
    """Provedor de clipes de B-roll via Google Veo (V13 <= 8s, V19 imagem de referência)."""

    name = "video"

    def __init__(self, api_key: str | None = None, model_id: str | None = None) -> None:
        super().__init__(api_key=api_key)
        self.model_id = (
            model_id or os.environ.get("GOOGLE_VEO_MODEL") or DEFAULT_VEO_MODEL
        )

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
        """Planeja (dry_run=True) ou gera clipe via Google Veo (V13 + V19)."""
        if dry_run:
            return {
                "status": "dry-run",
                "provider": self.name,
                "broll": self.plan_broll(kwargs.get("broll_prompts", [])),
                "video_produced": False,
                "note": "Plano de B-roll (dry-run): nenhum vídeo foi produzido.",
            }
        raw_duration = kwargs.get("duration_sec", 6)
        if raw_duration is None:
            raw_duration = 6
        if isinstance(raw_duration, bool):
            raise ValueError("V13: clipe Veo limitado a no máximo 8 s")
        duration_sec = int(raw_duration)
        if duration_sec < 1 or duration_sec > 8:
            raise ValueError("V13: clipe Veo limitado a no máximo 8 s")
        if not self.is_available():
            raise ProviderNotAvailableError(
                "VideoProvider indisponível: configure GOOGLE_API_KEY no .env (nunca no código)."
            )
        aspect_ratio = kwargs.get("aspect_ratio", "16:9")
        if aspect_ratio is None:
            aspect_ratio = "16:9"
        aspect_ratio = str(aspect_ratio)
        if aspect_ratio not in VALID_ASPECT_RATIOS:
            raise ValueError(
                f"aspect_ratio inválido: '{aspect_ratio}' (válidos: {', '.join(VALID_ASPECT_RATIOS)})"
            )
        max_polls = int(kwargs.get("max_polls", 60))
        if max_polls < 1:
            raise ValueError("max_polls deve ser >= 1")
        retries = int(kwargs.get("retries", 3))
        timeout = float(kwargs.get("timeout", 60))
        poll_interval = float(kwargs.get("poll_interval", 5.0))
        sleep_fn = kwargs.get("sleep_fn", time.sleep)

        instance: dict[str, object] = {"prompt": text}
        image_bytes = kwargs.get("image_bytes")
        if image_bytes:
            instance["image"] = {
                "bytesBase64Encoded": base64.b64encode(bytes(image_bytes)).decode("ascii"),
                "mimeType": str(kwargs.get("image_mime_type", "image/png")),
            }

        start_url = f"{VEO_API_BASE}/models/{self.model_id}:predictLongRunning"
        headers = {
            "x-goog-api-key": self.api_key or "",
            "Content-Type": "application/json",
        }
        payload = {
            "instances": [instance],
            "parameters": {
                "aspectRatio": aspect_ratio,
                "durationSeconds": duration_sec,
            },
        }
        initial_op = _http_json_with_retry(
            start_url,
            method="POST",
            payload=payload,
            headers=headers,
            retries=retries,
            timeout=timeout,
            sleep_fn=sleep_fn,
        )
        completed_op = _poll_veo_operation(
            initial_op,
            api_key=self.api_key or "",
            poll_interval=poll_interval,
            max_polls=max_polls,
            retries=retries,
            timeout=timeout,
            sleep_fn=sleep_fn,
        )
        video = _extract_video_bytes(
            completed_op,
            api_key=self.api_key or "",
            retries=retries,
            timeout=timeout,
            sleep_fn=sleep_fn,
        )
        return {
            "status": "ok",
            "provider": self.name,
            "model_id": self.model_id,
            "duration_sec": duration_sec,
            "bytes": len(video),
            "video_produced": True,
            "video_bytes": video,
        }
