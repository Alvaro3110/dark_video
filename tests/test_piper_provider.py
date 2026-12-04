"""Testes do provedor Piper (TTS local — docs/PROVIDERS-LOCAIS.md §2)."""

from __future__ import annotations

from dark_video_generator.providers.piper_tts import PiperTTSProvider


def test_piper_indisponivel_sem_modelo(monkeypatch):
    monkeypatch.delenv("PIPER_VOICE_MODEL", raising=False)
    assert PiperTTSProvider().is_available() is False


def test_piper_indisponivel_com_modelo_inexistente(tmp_path):
    provider = PiperTTSProvider(voice_model=str(tmp_path / "nao-existe.onnx"))
    assert provider.is_available() is False


def test_piper_custo_zero():
    assert PiperTTSProvider().estimate_cost_usd(10_000) == 0.0


def test_piper_synthesize_sem_modelo_da_erro_honesto(tmp_path):
    provider = PiperTTSProvider(voice_model=str(tmp_path / "nao-existe.onnx"))
    try:
        provider.synthesize("Olá", out_path=str(tmp_path / "out.wav"))
    except RuntimeError as exc:
        assert "Piper indisponível" in str(exc)
        assert "PIPER_VOICE_MODEL" in str(exc)
    else:
        raise AssertionError("deveria levantar RuntimeError")
