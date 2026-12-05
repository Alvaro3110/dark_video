"""Provedor Google Cloud Text-to-Speech — fallback real de narração.

Integra a API REST ``text:synthesize`` do Google Cloud TTS usando apenas
stdlib (``urllib.request``). Em ``dry_run=True`` devolve apenas o plano
honesto sem chamar rede nem afirmar produção de áudio (V09). Com
``dry_run=False``, exige ``GOOGLE_API_KEY`` válida no ``.env`` (V02).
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

DEFAULT_GOOGLE_TTS_VOICE = "pt-BR-Neural2-B"
GOOGLE_TTS_ENDPOINT = "https://texttospeech.googleapis.com/v1/text:synthesize"
NO_RETRY_HTTP_CODES = (400, 401, 403)


def _safe_error_text(exc: Exception | None, api_key: str | None) -> str:
    """Formata erro HTTP/URL sem nunca vazar a chave da API (V02)."""
    text = str(exc) if exc is not None else "erro desconhecido"
    if api_key:
        text = text.replace(api_key, "***")
    return text


def _post_tts_json(
    url: str,
    payload: dict,
    *,
    retries: int,
    timeout: float,
    sleep_fn,
    api_key: str | None,
) -> dict:
    """Executa POST JSON com retry exponencial (sem retry em 400/401/403)."""
    if retries < 1:
        raise ValueError("retries deve ser >= 1")
    body = json.dumps(payload).encode("utf-8")
    last_error: Exception | None = None
    for attempt in range(1, retries + 1):
        request = urllib.request.Request(
            url,
            data=body,
            headers={"Content-Type": "application/json"},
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
                f"Google TTS retornou resposta JSON inválida: {exc}"
            ) from exc
        if not isinstance(data, dict):
            raise ProviderNotAvailableError("Google TTS retornou payload JSON inesperado.")
        return data
    raise ProviderNotAvailableError(
        f"Google TTS falhou após {retries} tentativa(s): {_safe_error_text(last_error, api_key)}"
    )


class GoogleTTSProvider(BaseProvider):
    """Fallback de narração via Google Cloud Text-to-Speech (MP3)."""

    name = "google-tts"

    def __init__(
        self,
        api_key: str | None = None,
        voice_name: str | None = None,
        language_code: str = "pt-BR",
    ) -> None:
        super().__init__(api_key=api_key)
        self.voice_name = (
            voice_name or os.environ.get("GOOGLE_TTS_VOICE") or DEFAULT_GOOGLE_TTS_VOICE
        )
        self.language_code = language_code

    def is_available(self) -> bool:
        return bool(self.api_key) and not is_placeholder(self.api_key)

    def estimate_cost_usd(self, char_count: int) -> float:
        # Estimativa provisória — confirmar a tabela do Google Cloud TTS
        # antes de qualquer uso real. Ver docs/COSTS.md.
        return round(char_count / 1_000_000 * 16.0, 2)

    def synthesize(self, text: str, dry_run: bool = True, **kwargs) -> dict:
        """Planeja (dry_run=True) ou sintetiza áudio MP3 via Google Cloud TTS."""
        voice = str(kwargs.get("voice_name") or self.voice_name)
        language_code = str(kwargs.get("language_code") or self.language_code)
        if dry_run:
            return {
                "status": "dry-run",
                "provider": self.name,
                "voice_name": voice,
                "language_code": language_code,
                "chunks": 1,
                "total_chars": len(text or ""),
                "estimated_cost_usd": self.estimate_cost_usd(len(text or "")),
                "audio_produced": False,
                "note": "Plano de narração (dry-run, fallback Google TTS): nenhum áudio foi produzido.",
            }
        if not self.is_available():
            raise ProviderNotAvailableError(
                "Google TTS indisponível: configure GOOGLE_API_KEY no .env (nunca no código)."
            )
        retries = int(kwargs.get("retries", 3))
        timeout = float(kwargs.get("timeout", 60))
        sleep_fn = kwargs.get("sleep_fn", time.sleep)
        url = f"{GOOGLE_TTS_ENDPOINT}?key={self.api_key}"
        payload = {
            "input": {"text": text},
            "voice": {"languageCode": language_code, "name": voice},
            "audioConfig": {"audioEncoding": "MP3"},
        }
        data = _post_tts_json(
            url,
            payload,
            retries=retries,
            timeout=timeout,
            sleep_fn=sleep_fn,
            api_key=self.api_key,
        )
        audio_b64 = data.get("audioContent")
        if not isinstance(audio_b64, str) or not audio_b64.strip():
            raise ProviderNotAvailableError(
                "Google TTS não retornou audioContent válido na resposta."
            )
        try:
            audio = base64.b64decode("".join(audio_b64.split()), validate=True)
        except (ValueError, TypeError) as exc:
            raise ProviderNotAvailableError(
                f"Google TTS retornou audioContent em base64 inválido: {exc}"
            ) from exc
        if not audio:
            raise ProviderNotAvailableError("Google TTS retornou áudio vazio.")
        return {
            "status": "ok",
            "provider": self.name,
            "voice_name": voice,
            "bytes": len(audio),
            "audio_produced": True,
            "audio_bytes": audio,
        }
