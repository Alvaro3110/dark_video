"""Testes do estágio de execução de narração cena a cena (v0.4.0)."""

from __future__ import annotations

import json
import subprocess
from pathlib import Path

import pytest

from dark_video_generator.config import ElevenLabsConfig, load_providers_config
from dark_video_generator.models import PromptPack
from dark_video_generator.observability.cost_ledger import load_entries, summarize
from dark_video_generator.providers.base import BaseProvider
from dark_video_generator.providers.google_tts import GoogleTTSProvider
from dark_video_generator.providers.registry import ProviderRegistry
from dark_video_generator.stages.narrate import (
    VALID_PROVIDERS,
    NarrationExecutionPlan,
    build_narration_plan,
    narration_plan_to_dict,
    narration_plan_to_markdown,
    resolve_narration_provider,
    scene_audio_filename,
    synthesize_narration,
)
from dark_video_generator.stages.word_srt import ffprobe_duration
from tests.conftest import make_pack_dict

ROOT = Path(__file__).resolve().parents[1]


def _make_sine_audio_bytes(tmp_path: Path, name: str, *, ext: str, duration_sec: float = 1.0) -> bytes:
    out = tmp_path / f"{name}.{ext}"
    cmd = ["ffmpeg", "-y", "-f", "lavfi", "-i", f"sine=frequency=440:duration={duration_sec}"]
    if ext == "mp3":
        cmd += ["-c:a", "libmp3lame", "-ar", "44100", "-ac", "1"]
    else:
        cmd += ["-c:a", "pcm_s16le", "-ar", "22050", "-ac", "1"]
    cmd.append(str(out))
    subprocess.run(cmd, capture_output=True, check=True)
    return out.read_bytes()


class _StubProvider(BaseProvider):
    def __init__(self, name: str, *, available: bool = True, audio_bytes: bytes = b"", wav_bytes: bytes = b"") -> None:
        super().__init__(api_key="stub" if available else None)
        self.name = name
        self._available = available
        self._audio_bytes = audio_bytes
        self._wav_bytes = wav_bytes
        self.calls: list[dict] = []

    def is_available(self) -> bool:
        return self._available

    def estimate_cost_usd(self, char_count: int) -> float:
        return 0.0 if self.name == "piper-tts" else round(char_count / 1000.0 * 0.08, 2)

    def synthesize(self, text: str, **kwargs) -> dict:
        self.calls.append({"text": text, **kwargs})
        if self.name == "piper-tts":
            out_path = kwargs.get("out_path", "")
            Path(out_path).write_bytes(self._wav_bytes)
            return {"status": "ok", "provider": self.name, "file": out_path, "cost_usd": 0.0}
        if kwargs.get("dry_run", True):
            return {"status": "dry-run", "provider": self.name, "audio_produced": False}
        return {
            "status": "ok",
            "provider": self.name,
            "audio_produced": True,
            "audio_bytes": self._audio_bytes,
        }


def _config_from_yaml(*, max_chars: int = 2500) -> ElevenLabsConfig:
    providers = load_providers_config(str(ROOT / "config" / "providers.yaml"))
    cfg = ElevenLabsConfig.from_env_and_yaml({}, providers)
    cfg.voice_id = "voz-canal-teste"
    cfg.max_chars_per_chunk = max_chars
    return cfg


def test_scene_audio_filename_muse_e_legacy():
    assert scene_audio_filename(1, provider_name="elevenlabs", naming="muse") == "narracao-cena01.mp3"
    assert scene_audio_filename(10, provider_name="elevenlabs", naming="muse") == "narracao-cena10.mp3"
    assert scene_audio_filename(2, provider_name="elevenlabs", naming="legacy") == "narracao_02.mp3"
    assert scene_audio_filename(1, provider_name="google-tts", naming="muse") == "narracao-cena01.mp3"
    assert scene_audio_filename(4, provider_name="google-tts", naming="legacy") == "narracao_04.mp3"
    assert scene_audio_filename(1, provider_name="piper-tts", naming="muse") == "narracao-cena01.wav"
    assert scene_audio_filename(3, provider_name="piper-tts", naming="legacy") == "narracao_03.wav"
    assert scene_audio_filename(1, provider_name="none", naming="muse") == "narracao-cena01.mp3"


def test_scene_audio_filename_rejeita_invalido():
    with pytest.raises(ValueError, match="naming|nome"):
        scene_audio_filename(1, provider_name="elevenlabs", naming="desconhecido")
    with pytest.raises(ValueError, match="cena"):
        scene_audio_filename(0, provider_name="elevenlabs")
    with pytest.raises(ValueError, match="cena"):
        scene_audio_filename(-1, provider_name="piper-tts")


def test_resolve_narration_provider_auto_e_explicito():
    reg = ProviderRegistry()
    el_ok = _StubProvider("elevenlabs", available=True)
    piper_ok = _StubProvider("piper-tts", available=True)
    reg.register(el_ok)
    reg.register(piper_ok)

    assert resolve_narration_provider("auto", reg) == ("elevenlabs", el_ok)
    assert resolve_narration_provider("elevenlabs", reg) == ("elevenlabs", el_ok)
    assert resolve_narration_provider("piper", reg) == ("piper-tts", piper_ok)

    # Sem ElevenLabs, auto cai para Piper local
    reg_piper_only = ProviderRegistry()
    reg_piper_only.register(_StubProvider("elevenlabs", available=False))
    reg_piper_only.register(piper_ok)
    assert resolve_narration_provider("auto", reg_piper_only) == ("piper-tts", piper_ok)
    assert resolve_narration_provider("elevenlabs", reg_piper_only) == ("elevenlabs", None)

    # Sem nenhum disponível, auto devolve ("none", None)
    reg_none = ProviderRegistry()
    reg_none.register(_StubProvider("elevenlabs", available=False))
    reg_none.register(_StubProvider("piper-tts", available=False))
    assert resolve_narration_provider("auto", reg_none) == ("none", None)
    assert resolve_narration_provider("piper", reg_none) == ("piper-tts", None)

    with pytest.raises(ValueError, match="provedor"):
        resolve_narration_provider("espeak", reg)


def test_build_narration_plan_completo_e_scene_isolada(pack):
    cfg = _config_from_yaml()
    full_plan = build_narration_plan(
        pack, provider_name="elevenlabs", elevenlabs_config=cfg, budget_usd=5.0
    )
    assert isinstance(full_plan, NarrationExecutionPlan)
    assert len(full_plan.scenes) == 2
    assert full_plan.scenes[0].filename == "narracao-cena01.mp3"
    assert full_plan.scenes[1].filename == "narracao-cena02.mp3"
    assert full_plan.total_chars == sum(s.char_count for s in full_plan.scenes)
    assert full_plan.verified_at == "2026-12-04"
    assert full_plan.budget_exceeded is False

    # Apenas cena 2, naming legacy
    scene2_plan = build_narration_plan(
        pack,
        provider_name="elevenlabs",
        elevenlabs_config=cfg,
        scene_number=2,
        naming="legacy",
    )
    assert len(scene2_plan.scenes) == 1
    assert scene2_plan.scenes[0].scene_index == 1
    assert scene2_plan.scenes[0].scene_number == 2
    assert scene2_plan.scenes[0].filename == "narracao_02.mp3"
    assert scene2_plan.total_chars == len(pack.scenes[1].narration)

    with pytest.raises(ValueError, match="cena"):
        build_narration_plan(pack, provider_name="elevenlabs", elevenlabs_config=cfg, scene_number=0)
    with pytest.raises(ValueError, match="cena"):
        build_narration_plan(pack, provider_name="elevenlabs", elevenlabs_config=cfg, scene_number=3)


def test_build_narration_plan_v17_budget_exceeded_e_piper_custo_zero():
    long_text = " ".join(f"Frase número {i} de narração longa." for i in range(80))
    data = make_pack_dict(
        duration_min=1,
        chapters=[{"time": "00:00", "title": "Único", "start_sec": 0}],
        scenes=[{
            "start_sec": 0, "end_sec": 60, "narration": long_text,
            "visual_direction": "Mapa.", "broll_prompts": ["mapa"],
        }],
    )
    pack = PromptPack.from_dict(data)
    cfg = _config_from_yaml(max_chars=2500)

    # Orçamento baixo dispara V17 budget_exceeded
    el_plan = build_narration_plan(
        pack, provider_name="elevenlabs", elevenlabs_config=cfg, budget_usd=0.05
    )
    assert el_plan.estimated_cost_usd > 0.05
    assert el_plan.budget_exceeded is True

    # Piper custa US$ 0.00 e nunca excede orçamento positivo
    piper_plan = build_narration_plan(
        pack, provider_name="piper-tts", elevenlabs_config=cfg, budget_usd=0.05
    )
    assert piper_plan.estimated_cost_usd == 0.0
    assert piper_plan.budget_exceeded is False
    assert piper_plan.scenes[0].filename == "narracao-cena01.wav"


def test_dry_run_honesto_nao_chama_provider_nem_usa_gerado_e_grava_ledger(tmp_path, pack):
    cfg = _config_from_yaml()
    plan = build_narration_plan(pack, provider_name="elevenlabs", elevenlabs_config=cfg)
    stub = _StubProvider("elevenlabs", available=True, audio_bytes=b"MP3")
    out_dir = tmp_path / "narrate-dry"
    ledger = tmp_path / "cost-ledger.jsonl"

    result = synthesize_narration(
        plan, str(out_dir), provider=stub, approve=False, ledger_path=str(ledger)
    )
    assert result["ok"] is True
    assert result["dry_run"] is True
    assert result["produced"] is False
    assert result["files"] == []
    assert stub.calls == []  # nunca chama o provedor sem --approve (V09)

    plan_md = Path(result["plan_md"]).read_text(encoding="utf-8")
    plan_json = json.loads(Path(result["plan_json"]).read_text(encoding="utf-8"))
    assert "Plano de narração (dry-run): nenhum áudio foi produzido." in plan_md
    assert "gerado" not in plan_md.lower()
    assert "gerado" not in json.dumps(plan_json, ensure_ascii=False).lower()
    assert "gerado" not in json.dumps(result, ensure_ascii=False).lower()
    assert plan_json == narration_plan_to_dict(plan)
    assert not (out_dir / "narracao-cena01.mp3").exists()
    assert not (out_dir / "narrate-report.json").exists()

    entries = load_entries(str(ledger))
    assert len(entries) == 1
    assert entries[0].dry_run is True
    summary = summarize(entries)
    assert summary["total_real_usd"] == 0.0
    assert summary["total_dry_run_estimate_usd"] == plan.estimated_cost_usd


def test_approve_sem_provider_disponivel_falha_honestamente(tmp_path, pack):
    cfg = _config_from_yaml()
    plan_el = build_narration_plan(pack, provider_name="elevenlabs", elevenlabs_config=cfg)
    out_el = tmp_path / "sem-el"
    ledger = tmp_path / "cost-ledger.jsonl"

    with pytest.raises(RuntimeError, match=r"\.env|PIPER_VOICE_MODEL"):
        synthesize_narration(
            plan_el, str(out_el), provider=None, approve=True, ledger_path=str(ledger)
        )
    assert (out_el / "narrate-plan.json").exists()
    assert (out_el / "narrate-plan.md").exists()
    assert not (out_el / "narrate-report.json").exists()
    assert load_entries(str(ledger)) == []

    plan_piper = build_narration_plan(pack, provider_name="piper-tts", elevenlabs_config=cfg)
    unavailable_piper = _StubProvider("piper-tts", available=False)
    with pytest.raises(RuntimeError, match="PIPER_VOICE_MODEL"):
        synthesize_narration(
            plan_piper, str(tmp_path / "sem-piper"), provider=unavailable_piper, approve=True
        )


def test_approve_elevenlabs_stub_um_chunk_e_measure_falha_retorna_none(tmp_path, pack):
    cfg = _config_from_yaml()
    plan = build_narration_plan(
        pack, provider_name="elevenlabs", elevenlabs_config=cfg, scene_number=1
    )
    stub = _StubProvider("elevenlabs", available=True, audio_bytes=b"NOT-A-REAL-MP3")
    out_dir = tmp_path / "el-1chunk"
    ledger = tmp_path / "cost-ledger.jsonl"

    # ffprobe_duration real levantará RuntimeError nos bytes inválidos -> measured_sec: None
    report = synthesize_narration(
        plan,
        str(out_dir),
        provider=stub,
        approve=True,
        ledger_path=str(ledger),
        measure_fn=ffprobe_duration,
    )
    assert report["ok"] is True
    assert report["dry_run"] is False
    assert report["produced"] is True
    assert len(stub.calls) == 1
    assert stub.calls[0]["dry_run"] is False
    assert len(report["files"]) == 1
    file_info = report["files"][0]
    assert file_info["filename"] == "narracao-cena01.mp3"
    assert file_info["measured_sec"] is None
    assert Path(file_info["path"]).read_bytes() == b"NOT-A-REAL-MP3"
    assert (out_dir / "narrate-report.json").exists()

    entries = load_entries(str(ledger))
    assert len(entries) == 1
    assert entries[0].dry_run is False
    assert entries[0].total_usd == plan.estimated_cost_usd


def test_approve_elevenlabs_stub_multichunk_concatena_com_ffmpeg_real(tmp_path):
    chunk_a = "Primeira frase longa para garantir separação de chunk nesta cena."
    chunk_b = "Segunda frase longa para forçar dois chunks na mesma cena."
    data = make_pack_dict(
        duration_min=1,
        chapters=[{"time": "00:00", "title": "Único", "start_sec": 0}],
        scenes=[{
            "start_sec": 0, "end_sec": 60, "narration": f"{chunk_a} {chunk_b}",
            "visual_direction": "Mapa.", "broll_prompts": ["mapa"],
        }],
    )
    pack = PromptPack.from_dict(data)
    cfg = _config_from_yaml(max_chars=80)
    plan = build_narration_plan(pack, provider_name="elevenlabs", elevenlabs_config=cfg)
    assert len(plan.scenes[0].chunks) == 2

    mp3_bytes = _make_sine_audio_bytes(tmp_path, "chunk", ext="mp3", duration_sec=1.0)
    stub = _StubProvider("elevenlabs", available=True, audio_bytes=mp3_bytes)
    out_dir = tmp_path / "el-multi"

    report = synthesize_narration(plan, str(out_dir), provider=stub, approve=True)
    assert report["ok"] is True
    assert report["produced"] is True
    assert len(stub.calls) == 2
    out_mp3 = out_dir / "narracao-cena01.mp3"
    assert out_mp3.exists()
    assert report["files"][0]["chunks"] == 2
    assert report["files"][0]["measured_sec"] == pytest.approx(2.0, abs=0.3)


def test_approve_piper_stub_custo_zero_e_multichunk_wav(tmp_path):
    chunk_a = "Primeira frase da cena um para o Piper sintetizar."
    chunk_b = "Segunda frase da cena um para testar concatenação WAV."
    data = make_pack_dict(
        duration_min=1,
        chapters=[{"time": "00:00", "title": "Único", "start_sec": 0}],
        scenes=[
            {
                "start_sec": 0, "end_sec": 30, "narration": f"{chunk_a} {chunk_b}",
                "visual_direction": "Mapa.", "broll_prompts": ["mapa"],
            },
            {
                "start_sec": 30, "end_sec": 60, "narration": "Cena dois curta.",
                "visual_direction": "Gráfico.", "broll_prompts": ["gráfico"],
            },
        ],
    )
    pack = PromptPack.from_dict(data)
    cfg = _config_from_yaml(max_chars=65)
    plan = build_narration_plan(
        pack, provider_name="piper-tts", elevenlabs_config=cfg, naming="legacy"
    )
    assert len(plan.scenes[0].chunks) == 2
    assert len(plan.scenes[1].chunks) == 1
    assert plan.estimated_cost_usd == 0.0

    wav_bytes = _make_sine_audio_bytes(tmp_path, "chunk", ext="wav", duration_sec=0.8)
    stub = _StubProvider("piper-tts", available=True, wav_bytes=wav_bytes)
    out_dir = tmp_path / "piper-out"
    ledger = tmp_path / "cost-ledger.jsonl"

    report = synthesize_narration(
        plan, str(out_dir), provider=stub, approve=True, ledger_path=str(ledger)
    )
    assert report["ok"] is True
    assert report["produced"] is True
    assert len(stub.calls) == 3
    assert "out_path" in stub.calls[0]
    assert report["files"][0]["filename"] == "narracao_01.wav"
    assert report["files"][0]["measured_sec"] == pytest.approx(1.6, abs=0.2)
    assert report["files"][1]["filename"] == "narracao_02.wav"
    assert report["files"][1]["measured_sec"] == pytest.approx(0.8, abs=0.2)

    entries = load_entries(str(ledger))
    assert len(entries) == 1
    assert entries[0].provider == "piper-tts"
    assert entries[0].dry_run is False
    assert entries[0].total_usd == 0.0
    assert summarize(entries)["total_real_usd"] == 0.0


def test_narration_plan_to_markdown_dry_run_vs_aprovado(pack):
    cfg = _config_from_yaml()
    plan = build_narration_plan(pack, provider_name="elevenlabs", elevenlabs_config=cfg)
    md_dry = narration_plan_to_markdown(plan, dry_run=True)
    assert "Plano de narração (dry-run): nenhum áudio foi produzido." in md_dry
    assert "gerado" not in md_dry.lower()

    md_ok = narration_plan_to_markdown(plan, dry_run=False)
    assert "Plano de narração (dry-run): nenhum áudio foi produzido." not in md_ok
    assert "gerado" not in md_ok.lower()


def test_resolve_narration_provider_fallback_google_tts():
    assert VALID_PROVIDERS == ("auto", "elevenlabs", "google-tts", "piper")

    el_ok = _StubProvider("elevenlabs", available=True)
    el_off = _StubProvider("elevenlabs", available=False)
    google_ok = _StubProvider("google-tts", available=True)
    google_off = _StubProvider("google-tts", available=False)
    piper_ok = _StubProvider("piper-tts", available=True)

    # Todos disponíveis: auto prefere elevenlabs, mas aceita --provider google-tts explícito
    reg_all = ProviderRegistry()
    reg_all.register(el_ok)
    reg_all.register(google_ok)
    reg_all.register(piper_ok)
    assert resolve_narration_provider("auto", reg_all) == ("elevenlabs", el_ok)
    assert resolve_narration_provider("google-tts", reg_all) == ("google-tts", google_ok)
    assert resolve_narration_provider("piper", reg_all) == ("piper-tts", piper_ok)

    # ElevenLabs ausente -> fallback automático escolhe google-tts antes do piper-tts
    reg_no_el = ProviderRegistry()
    reg_no_el.register(el_off)
    reg_no_el.register(google_ok)
    reg_no_el.register(piper_ok)
    assert resolve_narration_provider("auto", reg_no_el) == ("google-tts", google_ok)
    assert resolve_narration_provider("elevenlabs", reg_no_el) == ("elevenlabs", None)
    assert resolve_narration_provider("google-tts", reg_no_el) == ("google-tts", google_ok)

    # ElevenLabs e Google TTS ausentes -> cai para piper-tts; google-tts explícito retorna None
    reg_piper_only = ProviderRegistry()
    reg_piper_only.register(el_off)
    reg_piper_only.register(google_off)
    reg_piper_only.register(piper_ok)
    assert resolve_narration_provider("auto", reg_piper_only) == ("piper-tts", piper_ok)
    assert resolve_narration_provider("google-tts", reg_piper_only) == ("google-tts", None)

    # Registry sem google-tts registrado
    reg_empty = ProviderRegistry()
    assert resolve_narration_provider("google-tts", reg_empty) == ("google-tts", None)


def test_build_narration_plan_google_tts_custo_voz_e_ledger_dry_run(tmp_path, monkeypatch):
    long_text = " ".join(f"Frase {i} de teste para estimativa do Google Cloud TTS." for i in range(40))
    data = make_pack_dict(
        duration_min=1,
        chapters=[{"time": "00:00", "title": "Único", "start_sec": 0}],
        scenes=[{
            "start_sec": 0, "end_sec": 60, "narration": long_text,
            "visual_direction": "Mapa.", "broll_prompts": ["mapa"],
        }],
    )
    pack = PromptPack.from_dict(data)
    cfg = _config_from_yaml()

    monkeypatch.delenv("GOOGLE_TTS_VOICE", raising=False)
    plan = build_narration_plan(pack, provider_name="google-tts", elevenlabs_config=cfg)
    expected_cost = GoogleTTSProvider().estimate_cost_usd(plan.total_chars)
    assert expected_cost > 0.0
    assert plan.provider_name == "google-tts"
    assert plan.model_id == "google-cloud-tts"
    assert plan.voice_id == "pt-BR-Neural2-B"
    assert plan.verified_at == ""
    assert plan.estimated_cost_usd == expected_cost
    assert plan.scenes[0].filename == "narracao-cena01.mp3"

    monkeypatch.setenv("GOOGLE_TTS_VOICE", "pt-BR-Wavenet-B")
    plan_custom = build_narration_plan(pack, provider_name="google-tts", elevenlabs_config=cfg)
    assert plan_custom.voice_id == "pt-BR-Wavenet-B"

    stub = _StubProvider("google-tts", available=True, audio_bytes=b"MP3")
    out_dir = tmp_path / "google-dry"
    ledger = tmp_path / "cost-ledger.jsonl"
    result = synthesize_narration(
        plan, str(out_dir), provider=stub, approve=False, ledger_path=str(ledger)
    )
    assert result["ok"] is True
    assert result["dry_run"] is True
    assert result["produced"] is False
    assert result["provider"] == "google-tts"
    assert stub.calls == []

    plan_md = Path(result["plan_md"]).read_text(encoding="utf-8")
    assert "Plano de narração (dry-run): nenhum áudio foi produzido." in plan_md
    assert "gerado" not in plan_md.lower()
    assert "google-cloud-tts" in plan_md

    entries = load_entries(str(ledger))
    assert len(entries) == 1
    assert entries[0].provider == "google-tts"
    assert entries[0].source == "cloud.google.com/text-to-speech/pricing"
    assert entries[0].total_usd == expected_cost
    assert entries[0].unit_price_usd == round(expected_cost / plan.total_chars, 6)
    assert entries[0].dry_run is True
    assert entries[0].verified_at == ""
    assert summarize(entries)["total_real_usd"] == 0.0

    empty_plan = NarrationExecutionPlan(
        title="Vazio",
        provider_name="google-tts",
        model_id="google-cloud-tts",
        voice_id="pt-BR-Neural2-B",
        scenes=[],
        total_chars=0,
        total_chunks=0,
        estimated_sec=0.0,
        estimated_cost_usd=0.0,
        budget_usd=5.0,
        budget_exceeded=False,
        verified_at="",
    )
    ledger_zero = tmp_path / "zero-ledger.jsonl"
    synthesize_narration(
        empty_plan, str(tmp_path / "zero-dry"), provider=None, approve=False, ledger_path=str(ledger_zero)
    )
    zero_entries = load_entries(str(ledger_zero))
    assert len(zero_entries) == 1
    assert zero_entries[0].provider == "google-tts"
    assert zero_entries[0].source == "cloud.google.com/text-to-speech/pricing"
    assert zero_entries[0].unit_price_usd == 0.0
    assert zero_entries[0].total_usd == 0.0


def test_approve_google_tts_indisponivel_falha_honestamente(tmp_path, pack):
    cfg = _config_from_yaml()
    plan = build_narration_plan(pack, provider_name="google-tts", elevenlabs_config=cfg)

    with pytest.raises(RuntimeError, match="GOOGLE_API_KEY") as exc_none:
        synthesize_narration(plan, str(tmp_path / "sem-google-none"), provider=None, approve=True)
    msg_none = str(exc_none.value)
    assert ".env" in msg_none
    assert "nenhum áudio foi produzido" in msg_none
    assert "gerado" not in msg_none.lower()

    unavailable = _StubProvider("google-tts", available=False)
    with pytest.raises(RuntimeError, match="GOOGLE_API_KEY"):
        synthesize_narration(
            plan, str(tmp_path / "sem-google-stub"), provider=unavailable, approve=True
        )


def test_approve_google_tts_stub_multichunk_e_ledger(tmp_path, monkeypatch):
    monkeypatch.delenv("GOOGLE_TTS_VOICE", raising=False)
    chunk_a = "Primeira frase suficientemente longa da cena um para forçar o corte em múltiplos chunks de narração no Google Cloud TTS."
    chunk_b = "Segunda frase suficientemente longa da cena um para garantir que o segundo chunk também contribua no cálculo de custo."
    chunk_c = "Terceira frase longa para fechar mais de trezentos e cinquenta caracteres e confirmar o custo diferente de zero."
    data = make_pack_dict(
        duration_min=1,
        chapters=[{"time": "00:00", "title": "Único", "start_sec": 0}],
        scenes=[
            {
                "start_sec": 0,
                "end_sec": 40,
                "narration": f"{chunk_a} {chunk_b} {chunk_c}",
                "visual_direction": "Mapa.",
                "broll_prompts": ["mapa"],
            },
            {
                "start_sec": 40,
                "end_sec": 60,
                "narration": "Cena dois curta em único chunk.",
                "visual_direction": "Gráfico.",
                "broll_prompts": ["gráfico"],
            },
        ],
    )
    pack = PromptPack.from_dict(data)
    cfg = _config_from_yaml(max_chars=180)
    plan = build_narration_plan(pack, provider_name="google-tts", elevenlabs_config=cfg)
    assert len(plan.scenes[0].chunks) >= 2
    assert len(plan.scenes[1].chunks) == 1
    assert plan.estimated_cost_usd > 0.0

    mp3_bytes = _make_sine_audio_bytes(tmp_path, "google-chunk", ext="mp3", duration_sec=0.8)
    stub = _StubProvider("google-tts", available=True, audio_bytes=mp3_bytes)
    out_dir = tmp_path / "google-multi"
    ledger = tmp_path / "cost-ledger.jsonl"

    report = synthesize_narration(
        plan, str(out_dir), provider=stub, approve=True, ledger_path=str(ledger)
    )
    assert report["ok"] is True
    assert report["dry_run"] is False
    assert report["produced"] is True
    assert report["provider"] == "google-tts"
    assert len(stub.calls) == plan.total_chunks
    assert all(call["dry_run"] is False for call in stub.calls)

    cena1_mp3 = out_dir / "narracao-cena01.mp3"
    cena2_mp3 = out_dir / "narracao-cena02.mp3"
    assert cena1_mp3.is_file()
    assert cena2_mp3.is_file()
    assert cena2_mp3.read_bytes() == mp3_bytes
    assert report["files"][0]["chunks"] == len(plan.scenes[0].chunks)
    assert report["files"][0]["measured_sec"] == pytest.approx(
        0.8 * len(plan.scenes[0].chunks), abs=0.3
    )
    assert report["files"][1]["chunks"] == 1
    assert report["files"][1]["measured_sec"] == pytest.approx(0.8, abs=0.25)

    entries = load_entries(str(ledger))
    assert len(entries) == 1
    assert entries[0].provider == "google-tts"
    assert entries[0].source == "cloud.google.com/text-to-speech/pricing"
    assert entries[0].dry_run is False
    assert entries[0].total_usd == plan.estimated_cost_usd
    assert entries[0].unit_price_usd == round(plan.estimated_cost_usd / plan.total_chars, 6)
    assert summarize(entries)["total_real_usd"] == plan.estimated_cost_usd
