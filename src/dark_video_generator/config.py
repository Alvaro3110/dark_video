"""Configuração: providers.yaml + variáveis de ambiente.

Regra de segurança (V02): nenhuma chave real vive no código, em docs ou
em testes. Chaves chegam por variável de ambiente ou arquivo ``.env``
(nunca versionado). Valores de exemplo são placeholders e são tratados
como "ausentes" por ``is_placeholder``.
"""

from __future__ import annotations

import os
from dataclasses import dataclass, field

try:
    import yaml
except ImportError:  # pragma: no cover - PyYAML é dependência declarada
    yaml = None  # type: ignore[assignment]

PLACEHOLDER_VALUES = {
    "",
    "SUA_CHAVE_ELEVENLABS_AQUI",
    "SUA_VOICE_ID_AQUI",
    "SUA_CHAVE_GOOGLE_AQUI",
    "COLOQUE_SUA_CHAVE_AQUI",
    "placeholder",
    "xxx",
    "CHAVE_AQUI",
}


def is_placeholder(value: str | None) -> bool:
    """True quando o valor é ausência disfarçada de chave."""
    if value is None:
        return True
    return value.strip() in PLACEHOLDER_VALUES


def load_env_file(path: str) -> dict[str, str]:
    """Lê um arquivo ``.env`` (KEY=VALUE, ignora comentários e vazios)."""
    env: dict[str, str] = {}
    if not os.path.exists(path):
        return env
    with open(path, encoding="utf-8") as f:
        for line in f:
            line = line.strip()
            if not line or line.startswith("#") or "=" not in line:
                continue
            key, _, value = line.partition("=")
            env[key.strip()] = value.strip().strip('"').strip("'")
    return env


def load_providers_config(path: str) -> dict:
    """Lê ``config/providers.yaml``. Levanta erro claro se o YAML faltar."""
    if yaml is None:
        raise RuntimeError("PyYAML não instalado — instale com: pip install -r requirements.txt")
    if not os.path.exists(path):
        raise FileNotFoundError(f"config de provedores não encontrado: {path}")
    with open(path, encoding="utf-8") as f:
        return yaml.safe_load(f) or {}


def load_styles_config(path: str) -> dict:
    """Lê ``config/styles.yaml`` (presets de estilo, v0.1.2)."""
    if yaml is None:
        raise RuntimeError("PyYAML não instalado — instale com: pip install -r requirements.txt")
    if not os.path.exists(path):
        raise FileNotFoundError(f"config de estilos não encontrado: {path}")
    with open(path, encoding="utf-8") as f:
        return yaml.safe_load(f) or {}


def validate_style_name(name: str, styles: dict) -> str:
    """Valida o preset de estilo; devolve o nome ou levanta ValueError."""
    if name not in styles:
        raise ValueError(
            f"estilo desconhecido: '{name}' (válidos: {', '.join(sorted(styles))})"
        )
    return name


@dataclass
class ElevenLabsConfig:
    """Tudo que a narração ElevenLabs precisa — sem chave real embutida."""

    api_key: str | None = None
    voice_id: str | None = None
    model_id: str = "eleven_multilingual_v2"
    stability: float = 0.5
    similarity_boost: float = 0.75
    style: float = 0.0
    use_speaker_boost: bool = True
    speed: float = 1.0  # v3: só stability + speed são respeitados; ver elevenlabs.py
    max_chars_per_chunk: int = 2500
    rates_per_1000_chars_usd: dict[str, float] = field(default_factory=dict)
    char_limits: dict[str, int] = field(default_factory=dict)
    verified_at: str = ""
    endpoint: str = "https://api.elevenlabs.io/v1/text-to-speech/{voice_id}"

    @property
    def configured(self) -> bool:
        """True somente com chave real (não placeholder) e voz definida."""
        return not is_placeholder(self.api_key) and not is_placeholder(self.voice_id)

    def rate_for_model(self, model_id: str | None = None) -> float:
        model = model_id or self.model_id
        return float(self.rates_per_1000_chars_usd.get(model, 0.08))

    def char_limit_for_model(self, model_id: str | None = None) -> int:
        model = model_id or self.model_id
        return int(self.char_limits.get(model, 10000))

    @classmethod
    def from_env_and_yaml(cls, env: dict[str, str], providers: dict) -> "ElevenLabsConfig":
        el = (providers or {}).get("elevenlabs", {}) or {}
        defaults = el.get("defaults", {}) or {}
        voice_settings = defaults.get("voice_settings", {}) or {}
        return cls(
            api_key=env.get("ELEVENLABS_API_KEY"),
            voice_id=env.get("ELEVENLABS_VOICE_ID"),
            model_id=env.get("ELEVENLABS_MODEL_ID", defaults.get("model_id", "eleven_multilingual_v2")),
            stability=float(env.get("ELEVENLABS_STABILITY", voice_settings.get("stability", 0.5))),
            similarity_boost=float(
                env.get("ELEVENLABS_SIMILARITY_BOOST", voice_settings.get("similarity_boost", 0.75))
            ),
            style=float(env.get("ELEVENLABS_STYLE", voice_settings.get("style", 0.0))),
            use_speaker_boost=str(
                env.get("ELEVENLABS_USE_SPEAKER_BOOST", voice_settings.get("use_speaker_boost", True))
            ).lower() in ("1", "true", "yes", "sim"),
            speed=float(env.get("ELEVENLABS_SPEED", voice_settings.get("speed", 1.0))),
            max_chars_per_chunk=int(el.get("max_chars_per_chunk", 2500)),
            rates_per_1000_chars_usd=dict(el.get("rates_per_1000_chars_usd", {}) or {}),
            char_limits=dict(el.get("char_limits_per_request", {}) or {}),
            verified_at=str(el.get("verified_at", "")),
            endpoint=str(el.get("endpoint", cls.endpoint)),
        )


@dataclass
class GoogleConfig:
    """Configuração para provedores Google (TTS, Imagen e Veo) — sem chave real embutida."""

    api_key: str | None = None
    tts_voice: str = "pt-BR-Neural2-B"
    imagen_model: str = "imagen-3.0-generate-002"
    veo_model: str = "veo-2.0-generate-001"

    @property
    def configured(self) -> bool:
        """True somente com chave Google real (não placeholder)."""
        return not is_placeholder(self.api_key)

    @classmethod
    def from_env(cls, env: dict[str, str]) -> "GoogleConfig":
        data = env or {}
        return cls(
            api_key=data.get("GOOGLE_API_KEY"),
            tts_voice=(data.get("GOOGLE_TTS_VOICE") or "").strip() or cls.tts_voice,
            imagen_model=(data.get("GOOGLE_IMAGEN_MODEL") or "").strip() or cls.imagen_model,
            veo_model=(data.get("GOOGLE_VEO_MODEL") or "").strip() or cls.veo_model,
        )


def load_costs_config(path: str) -> dict:
    """Lê ``config/costs.yaml`` (orçamento, câmbio, ledger)."""
    if yaml is None:
        raise RuntimeError("PyYAML não instalado — instale com: pip install -r requirements.txt")
    if not os.path.exists(path):
        raise FileNotFoundError(f"config de custos não encontrado: {path}")
    with open(path, encoding="utf-8") as f:
        return yaml.safe_load(f) or {}


@dataclass
class CostsConfig:
    """Orçamento + câmbio + ledger, lidos de config/costs.yaml (v0.1.3)."""

    budget_usd: float = 5.0
    fx_usd_brl: float = 5.40
    fx_rate_date: str = "2026-12-04"
    ledger_rel_path: str = "out/cost-ledger.jsonl"
    stale_after_days: int = 90
    elevenlabs_verified_at: str = "2026-12-04"

    @classmethod
    def from_yaml(cls, data: dict) -> "CostsConfig":
        el = (data or {}).get("elevenlabs", {}) or {}
        return cls(
            budget_usd=float(data.get("budget_usd", 5.0)),
            fx_usd_brl=float(data.get("fx_usd_brl", 5.40)),
            fx_rate_date=str(data.get("fx_rate_date", "2026-12-04")),
            ledger_rel_path=str(data.get("ledger_path", "out/cost-ledger.jsonl")),
            stale_after_days=int(el.get("stale_after_days", 90)),
            elevenlabs_verified_at=str(el.get("verified_at", "2026-12-04")),
        )


def default_costs_path() -> str:
    here = os.path.dirname(os.path.abspath(__file__))
    return os.path.join(here, "..", "..", "config", "costs.yaml")


def default_providers_path() -> str:
    here = os.path.dirname(os.path.abspath(__file__))
    return os.path.join(here, "..", "..", "config", "providers.yaml")
