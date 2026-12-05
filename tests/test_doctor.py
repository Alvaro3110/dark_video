"""Testes do estágio doctor e de GoogleConfig (V02: sem chaves reais)."""

from __future__ import annotations

import json
import re
import shutil
from pathlib import Path

from dark_video_generator.config import GoogleConfig
from dark_video_generator.stages.doctor import check_environment, format_doctor_report

ROOT = Path(__file__).resolve().parents[1]


def test_google_config_defaults_and_placeholders():
    cfg_empty = GoogleConfig.from_env({})
    assert cfg_empty.configured is False
    assert cfg_empty.tts_voice == "pt-BR-Neural2-B"
    assert cfg_empty.imagen_model == "imagen-3.0-generate-002"
    assert cfg_empty.veo_model == "veo-2.0-generate-001"

    cfg_blank = GoogleConfig.from_env({
        "GOOGLE_API_KEY": "",
        "GOOGLE_TTS_VOICE": "   ",
        "GOOGLE_IMAGEN_MODEL": "",
        "GOOGLE_VEO_MODEL": "  ",
    })
    assert cfg_blank.configured is False
    assert cfg_blank.tts_voice == "pt-BR-Neural2-B"
    assert cfg_blank.imagen_model == "imagen-3.0-generate-002"
    assert cfg_blank.veo_model == "veo-2.0-generate-001"

    for placeholder in ("SUA_CHAVE_GOOGLE_AQUI", "placeholder", "xxx", "CHAVE_AQUI"):
        assert GoogleConfig.from_env({"GOOGLE_API_KEY": placeholder}).configured is False

    cfg_real = GoogleConfig.from_env({
        "GOOGLE_API_KEY": "chave-google-simulada-teste",
        "GOOGLE_TTS_VOICE": "pt-BR-Wavenet-A",
        "GOOGLE_IMAGEN_MODEL": "imagen-3.0-fast-generate-001",
        "GOOGLE_VEO_MODEL": "veo-2.0-custom",
    })
    assert cfg_real.configured is True
    assert cfg_real.tts_voice == "pt-BR-Wavenet-A"
    assert cfg_real.imagen_model == "imagen-3.0-fast-generate-001"
    assert cfg_real.veo_model == "veo-2.0-custom"


def test_check_environment_without_keys(tmp_path, monkeypatch):
    for var in (
        "ELEVENLABS_API_KEY",
        "ELEVENLABS_VOICE_ID",
        "GOOGLE_API_KEY",
        "PIPER_VOICE_MODEL",
        "DARK_ENGINE_ROOT",
    ):
        monkeypatch.delenv(var, raising=False)

    report = check_environment(str(tmp_path))

    assert report["env_file_present"] is False
    assert report["brief_fallback_available"] is True
    assert report["ready_for_narration"] is False
    assert report["ready_for_visuals"] is False
    assert report["ready_for_full_production"] is False
    assert report["providers"]["elevenlabs"]["configured"] is False
    assert report["providers"]["elevenlabs"]["voice_configured"] is False
    assert report["providers"]["google_tts"]["configured"] is False
    assert report["providers"]["google_imagen"]["configured"] is False
    assert report["providers"]["google_veo"]["configured"] is False
    assert report["providers"]["piper_tts"]["configured"] is False
    assert set(report["tools"]) == {
        "ffmpeg",
        "ffprobe",
        "pdftoppm",
        "node",
        "playwright_core",
        "chromium",
        "faster_whisper",
    }
    assert set(report["python_packages"]) == {"pyyaml", "python_pptx", "pillow"}
    for key in ("GOOGLE_API_KEY", "ELEVENLABS_API_KEY", "ELEVENLABS_VOICE_ID"):
        assert key in report["missing_for_full_production"]
        assert key in report["recommended_env_vars"]

    text = format_doctor_report(report)
    assert "cp .env.example .env" in text
    assert "INCOMPLETO" in text
    assert re.search(r"\bgerad[oa]s?\b", text.lower()) is None


def test_check_environment_with_env_override_and_no_secret_leak(monkeypatch):
    monkeypatch.delenv("PIPER_VOICE_MODEL", raising=False)
    monkeypatch.delenv("DARK_ENGINE_ROOT", raising=False)

    sim_el_key = "segredo-simulado-elevenlabs-991"
    sim_el_voice = "voz-simulada-canal-882"
    sim_google_key = "segredo-simulado-google-773"

    report = check_environment(
        str(ROOT),
        env_override={
            "ELEVENLABS_API_KEY": sim_el_key,
            "ELEVENLABS_VOICE_ID": sim_el_voice,
            "GOOGLE_API_KEY": sim_google_key,
        },
    )

    assert report["providers"]["elevenlabs"]["configured"] is True
    assert report["providers"]["elevenlabs"]["voice_configured"] is True
    assert report["providers"]["google_tts"]["configured"] is True
    assert report["providers"]["google_imagen"]["configured"] is True
    assert report["providers"]["google_veo"]["configured"] is True
    assert report["ready_for_narration"] is True
    assert report["ready_for_visuals"] is True
    assert report["ready_for_render"] is True
    assert report["ready_for_full_production"] is True
    assert report["missing_for_full_production"] == []
    assert report["recommended_env_vars"] == []

    serialized = json.dumps(report, ensure_ascii=False)
    formatted = format_doctor_report(report)
    for secret in (sim_el_key, sim_el_voice, sim_google_key):
        assert secret not in serialized
        assert secret not in formatted
    assert "PRONTO" in formatted


def test_check_environment_reads_dotenv_and_dark_engine_dir(tmp_path, monkeypatch):
    monkeypatch.delenv("ELEVENLABS_API_KEY", raising=False)
    monkeypatch.delenv("ELEVENLABS_VOICE_ID", raising=False)
    monkeypatch.delenv("GOOGLE_API_KEY", raising=False)

    dotenv_secret_el = "dotenv-el-secreto-111"
    dotenv_secret_voice = "dotenv-voice-secreto-222"
    dotenv_secret_google = "dotenv-google-secreto-333"
    engine_dir = tmp_path / "dark-script-engine-fake"
    engine_dir.mkdir()

    env_lines = [
        "ELEVENLABS_API_KEY" + f"={dotenv_secret_el}",
        "ELEVENLABS_VOICE_ID" + f"={dotenv_secret_voice}",
        "GOOGLE_API_KEY" + f"={dotenv_secret_google}",
        f"DARK_ENGINE_ROOT={engine_dir}",
    ]
    (tmp_path / ".env").write_text("\n".join(env_lines) + "\n", encoding="utf-8")

    report = check_environment(str(tmp_path))
    assert report["env_file_present"] is True
    assert report["dark_script_engine_found"] is True
    assert report["ready_for_full_production"] is True
    assert report["missing_for_full_production"] == []

    serialized = json.dumps(report, ensure_ascii=False)
    formatted = format_doctor_report(report)
    for secret in (dotenv_secret_el, dotenv_secret_voice, dotenv_secret_google):
        assert secret not in serialized
        assert secret not in formatted


def test_check_environment_google_only_narration_fallback_and_missing_ffmpeg(tmp_path, monkeypatch):
    monkeypatch.delenv("ELEVENLABS_API_KEY", raising=False)
    monkeypatch.delenv("ELEVENLABS_VOICE_ID", raising=False)
    monkeypatch.delenv("GOOGLE_API_KEY", raising=False)
    monkeypatch.delenv("PIPER_VOICE_MODEL", raising=False)

    report_google_only = check_environment(
        str(tmp_path),
        env_override={"GOOGLE_API_KEY": "chave-google-simulada-only"},
    )
    assert report_google_only["ready_for_narration"] is True
    assert report_google_only["ready_for_visuals"] is True
    assert report_google_only["missing_for_full_production"] == []
    assert report_google_only["recommended_env_vars"] == [
        "ELEVENLABS_API_KEY",
        "ELEVENLABS_VOICE_ID",
    ]

    orig_which = shutil.which
    monkeypatch.setattr(
        shutil,
        "which",
        lambda name: None if name in ("ffmpeg", "ffprobe") else orig_which(name),
    )
    report_no_ffmpeg = check_environment(
        str(tmp_path),
        env_override={
            "ELEVENLABS_API_KEY": "chave-el-simulada",
            "ELEVENLABS_VOICE_ID": "voz-simulada",
            "GOOGLE_API_KEY": "chave-google-simulada",
        },
    )
    assert report_no_ffmpeg["ready_for_render"] is False
    assert report_no_ffmpeg["ready_for_full_production"] is False
    assert "ffmpeg" in report_no_ffmpeg["missing_for_full_production"]
    assert "ffprobe" in report_no_ffmpeg["missing_for_full_production"]


def test_check_environment_piper_fallback_and_partial_elevenlabs(tmp_path, monkeypatch):
    for var in (
        "ELEVENLABS_API_KEY",
        "ELEVENLABS_VOICE_ID",
        "GOOGLE_API_KEY",
        "PIPER_VOICE_MODEL",
    ):
        monkeypatch.delenv(var, raising=False)

    # Apenas ELEVENLABS_API_KEY preenchida, faltando ELEVENLABS_VOICE_ID e GOOGLE_API_KEY.
    partial = check_environment(
        str(tmp_path),
        env_override={"ELEVENLABS_API_KEY": "chave-el-parcial"},
    )
    assert partial["ready_for_narration"] is False
    assert partial["missing_for_full_production"] == ["ELEVENLABS_VOICE_ID", "GOOGLE_API_KEY"]

    # Piper configurado supre narração, mas ElevenLabs/Google seguem recomendados.
    fake_onnx = tmp_path / "pt_BR-faber-medium.onnx"
    fake_onnx.write_bytes(b"onnx-stub")
    from dark_video_generator.providers.piper_tts import PiperTTSProvider

    monkeypatch.setattr(PiperTTSProvider, "is_available", lambda self: bool(self.voice_model))
    with_piper = check_environment(
        str(tmp_path),
        env_override={
            "PIPER_VOICE_MODEL": str(fake_onnx),
            "GOOGLE_TTS_VOICE": "pt-BR-Standard-A",
            "GOOGLE_IMAGEN_MODEL": "imagen-custom-test",
            "GOOGLE_VEO_MODEL": "veo-custom-test",
        },
    )
    assert with_piper["providers"]["piper_tts"]["configured"] is True
    assert with_piper["providers"]["google_tts"]["voice"] == "pt-BR-Standard-A"
    assert with_piper["providers"]["google_imagen"]["model"] == "imagen-custom-test"
    assert with_piper["providers"]["google_veo"]["model"] == "veo-custom-test"
    assert with_piper["ready_for_narration"] is True
    assert with_piper["missing_for_full_production"] == ["GOOGLE_API_KEY"]
    assert with_piper["recommended_env_vars"] == [
        "ELEVENLABS_API_KEY",
        "ELEVENLABS_VOICE_ID",
        "GOOGLE_API_KEY",
    ]

