"""Provedor de narração local Piper (TTS gratuito, sem chave).

Verificado em 2026-12-04 (ver ``docs/PROVIDERS-LOCAIS.md`` §2):
``pip install piper-tts`` + voz pt-BR ``pt_BR-faber-medium`` sintetizam
narração real. Disponível somente quando o binário ``piper`` (ou o
módulo Python) existe **e** um modelo de voz está configurado
(``PIPER_VOICE_MODEL``, caminho do ``.onnx``). Sem modelo configurado,
o provedor é indisponível — nunca sintetiza com voz padrão inventada.
Custo: US$ 0,00 (local). ElevenLabs continua sendo a primeira opção.
"""

from __future__ import annotations

import os
import shutil
import subprocess

from dark_video_generator.providers.base import BaseProvider

DEFAULT_VOICE_ENV = "PIPER_VOICE_MODEL"


class PiperTTSProvider(BaseProvider):
    name = "piper-tts"

    def __init__(self, voice_model: str | None = None) -> None:
        super().__init__(api_key=None)
        self.voice_model = voice_model or os.environ.get(DEFAULT_VOICE_ENV)

    def _piper_cmd(self) -> list[str] | None:
        binary = shutil.which("piper")
        if binary:
            return [binary]
        try:
            import piper  # noqa: F401
        except ImportError:
            try:
                import piper_tts  # noqa: F401
            except ImportError:
                return None
            return ["python", "-m", "piper_tts"]
        return ["python", "-m", "piper"]

    def is_available(self) -> bool:
        """True somente com piper instalado E modelo de voz configurado e existente."""
        if not self.voice_model or not os.path.isfile(self.voice_model):
            return False
        return self._piper_cmd() is not None

    def estimate_cost_usd(self, char_count: int) -> float:
        return 0.0

    def synthesize(self, text: str, out_path: str = "", **kwargs) -> dict:
        """Sintetiza o texto para WAV com o modelo configurado.

        Levanta RuntimeError quando indisponível (sem piper ou sem modelo).
        """
        if not self.is_available():
            raise RuntimeError(
                "Piper indisponível: instale com `pip install piper-tts` e configure "
                "PIPER_VOICE_MODEL com o caminho do modelo .onnx "
                "(ver docs/PROVIDERS-LOCAIS.md §2)."
            )
        if not text.strip():
            raise ValueError("texto vazio — nada a sintetizar")
        if not out_path:
            raise ValueError("out_path é obrigatório (arquivo WAV de saída)")
        cmd = self._piper_cmd() or []
        result = subprocess.run(
            cmd + ["--model", str(self.voice_model), "--output_file", out_path],
            input=text,
            capture_output=True,
            text=True,
            timeout=300,
        )
        if result.returncode != 0 or not os.path.isfile(out_path):
            raise RuntimeError(
                f"Piper falhou: {(result.stderr or '').strip()[:300]}"
            )
        return {"status": "ok", "provider": self.name, "file": out_path, "cost_usd": 0.0}
