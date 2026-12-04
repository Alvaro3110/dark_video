"""Testes da configuração ElevenLabs (sem chave real no repo)."""

from __future__ import annotations

import re
from pathlib import Path

from dark_video_generator.config import (
    PLACEHOLDER_VALUES,
    ElevenLabsConfig,
    load_providers_config,
)
from dark_video_generator.providers.elevenlabs import ElevenLabsProvider

ROOT = Path(__file__).resolve().parents[1]
KEY_VALUE = re.compile(r"(?i)^(ELEVENLABS_API_KEY|ELEVENLABS_VOICE_ID|GOOGLE_API_KEY)\s*=\s*(.+)$")


def test_taxas_vem_do_yaml_e_nao_do_codigo():
    providers = load_providers_config(str(ROOT / "config" / "providers.yaml"))
    config = ElevenLabsConfig.from_env_and_yaml({}, providers)
    assert config.rate_for_model("eleven_multilingual_v2") == 0.08
    assert config.rate_for_model("eleven_flash_v2_5") == 0.04
    assert config.max_chars_per_chunk == 2500
    assert config.verified_at == "2026-12-04"
    assert config.char_limit_for_model("eleven_multilingual_v2") == 10000


def test_estimativa_usa_a_taxa_do_yaml():
    providers = load_providers_config(str(ROOT / "config" / "providers.yaml"))
    config = ElevenLabsConfig.from_env_and_yaml({}, providers)
    provider = ElevenLabsProvider(config=config)
    assert provider.estimate_cost_usd(10000) == 0.80
    assert provider.estimate_cost_usd(2500) == 0.20


def test_sem_chave_provedor_indisponivel():
    config = ElevenLabsConfig(api_key=None, voice_id=None)
    assert ElevenLabsProvider(config=config).is_available() is False


def test_placeholder_e_tratado_como_ausente():
    config = ElevenLabsConfig(api_key="SUA_CHAVE_ELEVENLABS_AQUI", voice_id="SUA_CHAVE_ELEVENLABS_AQUI")
    assert config.configured is False


def test_payload_da_requisicao_tem_a_forma_correta():
    config = ElevenLabsConfig(voice_id="voz-teste", model_id="eleven_multilingual_v2")
    payload = ElevenLabsProvider(config=config).build_request_payload("Olá, mundo.")
    assert payload["model_id"] == "eleven_multilingual_v2"
    assert payload["text"] == "Olá, mundo."
    assert set(payload["voice_settings"]) == {"stability", "similarity_boost", "style", "use_speaker_boost"}


def test_payload_v3_envia_so_stability_e_speed():
    # v3 ignora similarity_boost, style e use_speaker_boost — não enviá-los.
    config = ElevenLabsConfig(voice_id="voz-teste", model_id="eleven_v3", speed=1.0)
    payload = ElevenLabsProvider(config=config).build_request_payload("Olá, mundo.")
    assert payload["model_id"] == "eleven_v3"
    assert set(payload["voice_settings"]) == {"stability", "speed"}
    assert payload["voice_settings"]["speed"] == 1.0


def test_dry_run_nunca_afirma_audio():
    config = ElevenLabsConfig(voice_id="voz-teste")
    result = ElevenLabsProvider(config=config).synthesize("Texto de teste.", dry_run=True)
    assert result["status"] == "dry-run"
    assert result["audio_produced"] is False


def test_env_example_tem_so_placeholders():
    env_example = ROOT / ".env.example"
    assert env_example.exists()
    for line in env_example.read_text(encoding="utf-8").splitlines():
        match = KEY_VALUE.match(line.strip())
        if match:
            assert match.group(2).strip() in PLACEHOLDER_VALUES, f"valor não-placeholder em .env.example: {line}"


def test_nenhuma_chave_real_no_repo():
    skip_dirs = {"out", ".venv", "__pycache__", ".git", ".pytest_cache"}
    suspicious = re.compile(r"sk-proj-[A-Za-z0-9]{10,}|sk-[A-Za-z0-9]{20,}")
    for path in ROOT.rglob("*"):
        if not path.is_file() or any(part in skip_dirs for part in path.parts):
            continue
        if path.suffix not in {".py", ".md", ".yaml", ".yml", ".json", ".toml", ".txt", ".sh"}:
            continue
        text = path.read_text(encoding="utf-8", errors="ignore")
        assert not suspicious.search(text), f"possível chave real em {path}"
        for line in text.splitlines():
            match = KEY_VALUE.match(line.strip())
            if match:
                assert match.group(2).strip() in PLACEHOLDER_VALUES, f"valor não-placeholder em {path}: {line}"
