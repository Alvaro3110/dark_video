"""Provedor de narração ElevenLabs — provedor principal de narração.

Primeira classe, não um apêndice: chunking por cena, voz única por canal,
custo e contagem de caracteres rastreados, retry e fallback para Google
TTS (ver ``providers/google_tts.py``).

API (resumo verificado em 2026-12-04 a partir de resumos de terceiros da
documentação oficial — conferir em elevenlabs.io/pricing antes de rodar):
REST POST https://api.elevenlabs.io/v1/text-to-speech/{voice_id},
header ``xi-api-key``, corpo ``{model_id, text, voice_settings}``,
``output_format`` na query string. Limites por requisição: Multilingual
v2/v4 10.000 caracteres, Flash v2.5 40.000, v3 5.000. Este projeto usa
no máximo 2.500 caracteres por chunk (margem de segurança, com corte em
fronteira de frase). Taxas e limites vivem em ``config/providers.yaml``,
não fixos no código.

Modelo v3 (eleven_v3): só ``stability`` e ``speed`` são respeitados —
``similarity_boost``, ``style`` e ``use_speaker_boost`` são ignorados
pelo v3 e por isso NÃO são enviados (ver ``build_request_payload``).
O v3 aceita audio tags de direção (ex.: ``[whispers]``); por padrão
este projeto não as usa — testar em 1 cena antes de adotar.
"""

from __future__ import annotations

import json
import re
import time
import urllib.error
import urllib.request

from dark_video_generator.config import ElevenLabsConfig
from dark_video_generator.providers.base import BaseProvider, ProviderNotAvailableError

SENTENCE_END = re.compile(r"(?<=[.!?…])\s+")
CHARS_PER_MINUTE = 1000  # ~1.000 caracteres ≈ 1 min de fala (ver COSTS.md)


def split_into_chunks(text: str, max_chars: int = 2500) -> list[str]:
    """Divide a narração em chunks de no máximo ``max_chars`` caracteres.

    Corta em fronteira de frase sempre que possível. Uma frase maior que
    o limite é cortada em fronteira de palavra. Nunca devolve chunk vazio.
    """
    text = " ".join((text or "").split())
    if not text:
        return []
    sentences = SENTENCE_END.split(text)
    chunks: list[str] = []
    current = ""
    for sentence in sentences:
        sentence = sentence.strip()
        if not sentence:
            continue
        if len(sentence) > max_chars:
            if current:
                chunks.append(current)
                current = ""
            chunks.extend(_hard_split(sentence, max_chars))
            continue
        if current and len(current) + 1 + len(sentence) > max_chars:
            chunks.append(current)
            current = sentence
        else:
            current = f"{current} {sentence}".strip() if current else sentence
    if current:
        chunks.append(current)
    return chunks


def _hard_split(sentence: str, max_chars: int) -> list[str]:
    """Corta uma frase longa demais em fronteira de palavra."""
    parts: list[str] = []
    rest = sentence
    while len(rest) > max_chars:
        cut = rest.rfind(" ", 0, max_chars)
        if cut <= 0:
            cut = max_chars
        parts.append(rest[:cut].strip())
        rest = rest[cut:].strip()
    if rest:
        parts.append(rest)
    return parts


def estimate_seconds(char_count: int) -> float:
    """Duração estimada de fala: ~1.000 caracteres ≈ 60 s."""
    return round(char_count / CHARS_PER_MINUTE * 60.0, 1)


def is_v3_model(model_id: str | None) -> bool:
    """True para o modelo eleven_v3 (só stability + speed são respeitados)."""
    return (model_id or "") == "eleven_v3"


class ElevenLabsProvider(BaseProvider):
    """Narração ElevenLabs (pt-BR)."""

    name = "elevenlabs"

    def __init__(
        self,
        api_key: str | None = None,
        voice_id: str | None = None,
        model_id: str = "eleven_multilingual_v2",
        config: ElevenLabsConfig | None = None,
        **kwargs,
    ) -> None:
        if config is not None:
            self.config = config
        else:
            self.config = ElevenLabsConfig(
                api_key=api_key,
                voice_id=voice_id,
                model_id=model_id,
                max_chars_per_chunk=int(kwargs.get("max_chars_per_chunk", 2500)),
                rates_per_1000_chars_usd=dict(
                    kwargs.get("rates_per_1000_chars_usd", {"eleven_multilingual_v2": 0.08})
                ),
            )
            for key in ("stability", "similarity_boost", "style", "use_speaker_boost", "speed"):
                if key in kwargs:
                    setattr(self.config, key, kwargs[key])
        super().__init__(api_key=self.config.api_key)
        self.voice_id = self.config.voice_id
        self.model_id = self.config.model_id

    def is_available(self) -> bool:
        return self.config.configured

    def estimate_cost_usd(self, char_count: int) -> float:
        rate = self.config.rate_for_model(self.model_id)
        return round(char_count / 1000.0 * rate, 2)

    def endpoint_url(self, voice_id: str | None = None) -> str:
        voice = voice_id or self.voice_id or "{voice_id}"
        return self.config.endpoint.format(voice_id=voice)

    def build_request_payload(self, text: str) -> dict:
        """Corpo da requisição POST /v1/text-to-speech/{voice_id}.

        v3: só stability + speed (similarity_boost, style e
        use_speaker_boost são ignorados pelo modelo e não são enviados).
        v2/v4/Flash: os quatro campos clássicos de voice_settings.
        """
        if is_v3_model(self.model_id):
            voice_settings = {
                "stability": self.config.stability,
                "speed": self.config.speed,
            }
        else:
            voice_settings = {
                "stability": self.config.stability,
                "similarity_boost": self.config.similarity_boost,
                "style": self.config.style,
                "use_speaker_boost": self.config.use_speaker_boost,
            }
        return {
            "model_id": self.model_id,
            "text": text,
            "voice_settings": voice_settings,
        }

    def chunk_text(self, text: str) -> list[str]:
        return split_into_chunks(text, self.config.max_chars_per_chunk)

    def synthesize(self, text: str, dry_run: bool = True, **kwargs) -> dict:
        """Sintetiza um trecho de narração.

        Em dry-run (padrão) devolve apenas o plano — nunca afirma que
        áudio foi produzido e nunca cria arquivo. Com ``dry_run=False``
        e chave configurada, faz a chamada real à API (com retry).
        """
        chunks = self.chunk_text(text)
        total_chars = sum(len(c) for c in chunks)
        if dry_run:
            return {
                "status": "dry-run",
                "provider": self.name,
                "voice_id": self.voice_id,
                "model_id": self.model_id,
                "chunks": len(chunks),
                "total_chars": total_chars,
                "estimated_sec": estimate_seconds(total_chars),
                "estimated_cost_usd": self.estimate_cost_usd(total_chars),
                "audio_produced": False,
                "note": "Plano de narração (dry-run): nenhum áudio foi produzido.",
            }
        if not self.is_available():
            raise ProviderNotAvailableError(
                "ElevenLabs indisponível: configure ELEVENLABS_API_KEY e "
                "ELEVENLABS_VOICE_ID no .env (nunca no código)."
            )
        return self._synthesize_real(text, **kwargs)

    def _synthesize_real(self, text: str, output_format: str = "mp3_44100_128",
                         retries: int = 3, timeout: int = 60) -> dict:
        """Chamada real à API ElevenLabs (só com chave configurada)."""
        payload = json.dumps(self.build_request_payload(text)).encode("utf-8")
        url = f"{self.endpoint_url()}?output_format={output_format}"
        last_error: Exception | None = None
        for attempt in range(1, retries + 1):
            request = urllib.request.Request(
                url,
                data=payload,
                headers={
                    "xi-api-key": self.config.api_key or "",
                    "Content-Type": "application/json",
                    "Accept": "audio/mpeg",
                },
                method="POST",
            )
            try:
                with urllib.request.urlopen(request, timeout=timeout) as response:
                    audio = response.read()
                return {
                    "status": "ok",
                    "provider": self.name,
                    "voice_id": self.voice_id,
                    "model_id": self.model_id,
                    "bytes": len(audio),
                    "audio_produced": True,
                    "audio_bytes": audio,
                }
            except urllib.error.HTTPError as exc:
                last_error = exc
                if exc.code in (400, 401, 422):
                    break
                time.sleep(2 ** attempt)
            except urllib.error.URLError as exc:
                last_error = exc
                time.sleep(2 ** attempt)
        raise ProviderNotAvailableError(f"ElevenLabs falhou após {retries} tentativas: {last_error}")
