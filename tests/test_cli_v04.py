"""Testes dos CLIs novos da v0.4.0: narrate, retime, __version__ e stages/__init__."""

from __future__ import annotations

import json
import re
import subprocess
from pathlib import Path

import pytest

import dark_video_generator
import dark_video_generator.cli as cli_mod
import dark_video_generator.stages as stages_pkg
from dark_video_generator.config import CostsConfig
from dark_video_generator.observability.cost_ledger import load_entries
from dark_video_generator.providers.base import BaseProvider
from dark_video_generator.providers.registry import ProviderRegistry
from dark_video_generator.stages.ingest import load_pack, validate_pack
from tests.conftest import make_pack_dict


def _make_audio_file(path: Path, *, duration_sec: float = 1.2) -> None:
    cmd = ["ffmpeg", "-y", "-f", "lavfi", "-i", f"sine=frequency=440:duration={duration_sec}"]
    if path.suffix == ".mp3":
        cmd += ["-c:a", "libmp3lame", "-ar", "44100", "-ac", "1"]
    elif path.suffix == ".wav":
        cmd += ["-c:a", "pcm_s16le", "-ar", "22050", "-ac", "1"]
    cmd.append(str(path))
    subprocess.run(cmd, capture_output=True, check=True)


def _isolate_ledger(monkeypatch, tmp_path: Path, *, budget_usd: float | None = None) -> Path:
    ledger = tmp_path / "cost-ledger.jsonl"
    orig_from_yaml = CostsConfig.from_yaml

    def _from_yaml(data: dict) -> CostsConfig:
        cfg = orig_from_yaml(data)
        cfg.ledger_rel_path = str(ledger)
        if budget_usd is not None:
            cfg.budget_usd = budget_usd
        return cfg

    monkeypatch.setattr(CostsConfig, "from_yaml", staticmethod(_from_yaml))
    return ledger


class _StubElevenLabs(BaseProvider):
    name = "elevenlabs"

    def __init__(self, audio_bytes: bytes, *, available: bool = True) -> None:
        super().__init__(api_key="stub" if available else None)
        self._audio_bytes = audio_bytes
        self._available = available
        self.calls: list[dict] = []

    def is_available(self) -> bool:
        return self._available

    def estimate_cost_usd(self, char_count: int) -> float:
        return round(char_count / 1000.0 * 0.08, 2)

    def synthesize(self, text: str, **kwargs) -> dict:
        self.calls.append({"text": text, **kwargs})
        if kwargs.get("dry_run", True):
            return {"status": "dry-run", "provider": self.name, "audio_produced": False}
        return {
            "status": "ok",
            "provider": self.name,
            "audio_produced": True,
            "audio_bytes": self._audio_bytes,
        }


def test_version_040(capsys):
    pyproject = (Path(__file__).resolve().parents[1] / "pyproject.toml").read_text(encoding="utf-8")
    match = re.search(r'^version\s*=\s*"([^"]+)"', pyproject, re.MULTILINE)
    assert match is not None
    assert dark_video_generator.__version__ == match.group(1)
    with pytest.raises(SystemExit) as exc:
        cli_mod.main(["--version"])
    assert exc.value.code == 0
    assert dark_video_generator.__version__ in capsys.readouterr().out


def test_stages_reexporta_narrate_e_retime():
    expected = [
        "SceneNarrationPlan",
        "NarrationExecutionPlan",
        "scene_audio_filename",
        "resolve_narration_provider",
        "build_narration_plan",
        "narration_plan_to_dict",
        "narration_plan_to_markdown",
        "synthesize_narration",
        "AUDIO_EXTENSIONS",
        "SceneTiming",
        "RetimeReport",
        "format_chapter_time",
        "discover_scene_audio",
        "measure_scene_audios",
        "retime_pack",
        "generate_retimed_srt",
        "retime_report_to_dict",
        "retime_report_to_markdown",
        "write_retime_artifacts",
    ]
    for name in expected:
        assert hasattr(stages_pkg, name), f"falta re-export {name} em stages"
        assert name in stages_pkg.__all__, f"falta {name} em stages.__all__"


def test_cli_narrate_dry_run_honesto(tmp_path, pack_path, monkeypatch, capsys):
    ledger = _isolate_ledger(monkeypatch, tmp_path, budget_usd=0.0001)
    for var in ("ELEVENLABS_API_KEY", "ELEVENLABS_VOICE_ID", "PIPER_VOICE_MODEL"):
        monkeypatch.delenv(var, raising=False)
    out = tmp_path / "narr-dry"

    code = cli_mod.main(["narrate", "--pack", str(pack_path), "--out", str(out)])
    assert code == 0
    captured = capsys.readouterr()
    assert "gerado" not in captured.out.lower()
    assert "gerado" not in captured.err.lower()
    assert "nenhum áudio foi produzido" in captured.out.lower()
    assert "V17" in captured.out
    assert (out / "narrate-plan.json").is_file()
    assert (out / "narrate-plan.md").is_file()
    assert "gerado" not in (out / "narrate-plan.md").read_text(encoding="utf-8").lower()
    assert not list(out.glob("*.mp3"))
    assert not list(out.glob("*.wav"))
    assert not (out / "narrate-report.json").exists()

    entries = load_entries(str(ledger))
    assert len(entries) == 1
    assert entries[0].dry_run is True


def test_cli_narrate_scene_1_e_scene_99(tmp_path, pack_path, monkeypatch, capsys):
    _isolate_ledger(monkeypatch, tmp_path)
    for var in ("ELEVENLABS_API_KEY", "ELEVENLABS_VOICE_ID", "PIPER_VOICE_MODEL"):
        monkeypatch.delenv(var, raising=False)

    out1 = tmp_path / "scene1"
    code = cli_mod.main(["narrate", "--pack", str(pack_path), "--out", str(out1), "--scene", "1"])
    assert code == 0
    plan = json.loads((out1 / "narrate-plan.json").read_text(encoding="utf-8"))
    assert len(plan["scenes"]) == 1
    assert plan["scenes"][0]["scene_number"] == 1
    assert plan["scenes"][0]["filename"] == "narracao-cena01.mp3"

    out_err = tmp_path / "scene99"
    code_bad = cli_mod.main(["narrate", "--pack", str(pack_path), "--out", str(out_err), "--scene", "99"])
    assert code_bad == 2
    assert "cena inválida" in capsys.readouterr().err.lower()


def test_cli_narrate_pack_reprovado_erro_1(tmp_path, monkeypatch, capsys):
    _isolate_ledger(monkeypatch, tmp_path)
    bad = tmp_path / "bad-pack.json"
    bad.write_text(
        json.dumps(make_pack_dict(compliance={"overall_passed": False, "variation_score": 0.2})),
        encoding="utf-8",
    )
    code = cli_mod.main(["narrate", "--pack", str(bad), "--out", str(tmp_path / "out")])
    assert code == 1
    assert "reprovado" in capsys.readouterr().out.lower()


def test_cli_narrate_approve_sem_chave_erro_1(tmp_path, pack_path, monkeypatch, capsys):
    ledger = _isolate_ledger(monkeypatch, tmp_path)
    for var in ("ELEVENLABS_API_KEY", "ELEVENLABS_VOICE_ID", "PIPER_VOICE_MODEL"):
        monkeypatch.delenv(var, raising=False)
    out = tmp_path / "no-key"

    code = cli_mod.main(["narrate", "--pack", str(pack_path), "--out", str(out), "--approve"])
    assert code == 1
    err = capsys.readouterr().err
    assert "ELEVENLABS_API_KEY" in err or "PIPER_VOICE_MODEL" in err
    assert not list(out.glob("*.mp3"))
    assert not (out / "narrate-report.json").exists()
    assert load_entries(str(ledger)) == []


def test_cli_narrate_approve_com_provedor_monkeypatched(tmp_path, pack_path, monkeypatch, capsys):
    ledger = _isolate_ledger(monkeypatch, tmp_path)
    sample_mp3 = tmp_path / "sample.mp3"
    _make_audio_file(sample_mp3, duration_sec=1.2)
    mp3_bytes = sample_mp3.read_bytes()

    stub = _StubElevenLabs(mp3_bytes, available=True)
    reg = ProviderRegistry()
    reg.register(stub)
    monkeypatch.setattr(cli_mod, "default_registry", lambda *_a, **_kw: reg)

    out = tmp_path / "narr-ok"
    code = cli_mod.main(["narrate", "--pack", str(pack_path), "--out", str(out), "--approve"])
    assert code == 0
    stdout = capsys.readouterr().out
    assert "narrate-report.json" in stdout
    assert len(stub.calls) == 2
    assert (out / "narracao-cena01.mp3").is_file()
    assert (out / "narracao-cena02.mp3").is_file()
    assert (out / "narrate-report.json").is_file()

    report = json.loads((out / "narrate-report.json").read_text(encoding="utf-8"))
    assert report["ok"] is True
    assert report["produced"] is True
    assert len(report["files"]) == 2
    assert report["files"][0]["measured_sec"] == pytest.approx(1.2, abs=0.25)

    entries = load_entries(str(ledger))
    assert len(entries) == 1
    assert entries[0].dry_run is False


def test_cli_retime_emite_6_artefatos(tmp_path, pack_path, capsys):
    audio_dir = tmp_path / "audios"
    audio_dir.mkdir()
    _make_audio_file(audio_dir / "narracao-cena01.mp3", duration_sec=1.5)
    _make_audio_file(audio_dir / "narracao-cena02.mp3", duration_sec=2.5)

    out = tmp_path / "retime-out"
    code = cli_mod.main(
        [
            "retime",
            "--pack",
            str(pack_path),
            "--audio-dir",
            str(audio_dir),
            "--out",
            str(out),
            "--pad-sec",
            "0.5",
            "--style",
            "news-explainer",
        ]
    )
    assert code == 0
    stdout = capsys.readouterr().out
    assert "gerado" not in stdout.lower()
    assert "ffmpeg-plano-retimado.sh" in stdout

    expected_files = (
        "prompt-pack-retimado.json",
        "narracao-retimada.srt",
        "capitulos-retimados.ffmetadata",
        "ffmpeg-plano-retimado.sh",
        "retime-report.json",
        "retime-report.md",
    )
    for name in expected_files:
        assert (out / name).is_file(), f"artefato ausente: {name}"

    retimed = load_pack(str(out / "prompt-pack-retimado.json"))
    assert validate_pack(retimed) == []
    assert retimed.total_seconds == pytest.approx(5.0, abs=0.25)


def test_cli_retime_falta_audio_erro_1(tmp_path, pack_path, capsys):
    audio_dir = tmp_path / "audios-incompleto"
    audio_dir.mkdir()
    _make_audio_file(audio_dir / "narracao-cena01.mp3", duration_sec=1.0)

    code = cli_mod.main(
        ["retime", "--pack", str(pack_path), "--audio-dir", str(audio_dir), "--out", str(tmp_path / "out")]
    )
    assert code == 1
    assert "cena 2" in capsys.readouterr().err.lower()


def test_cli_retime_audio_dir_inexistente_erro_2(tmp_path, pack_path, capsys):
    code = cli_mod.main(
        [
            "retime",
            "--pack",
            str(pack_path),
            "--audio-dir",
            str(tmp_path / "nao-existe"),
            "--out",
            str(tmp_path / "out"),
        ]
    )
    assert code == 2
    assert "não encontrado" in capsys.readouterr().err.lower()


def test_cli_retime_pad_sec_invalido_erro_2(tmp_path, pack_path, capsys):
    audio_dir = tmp_path / "audios"
    audio_dir.mkdir()
    code = cli_mod.main(
        [
            "retime",
            "--pack",
            str(pack_path),
            "--audio-dir",
            str(audio_dir),
            "--out",
            str(tmp_path / "out"),
            "--pad-sec",
            "6.0",
        ]
    )
    assert code == 2
    assert "--pad-sec inválido" in capsys.readouterr().err
