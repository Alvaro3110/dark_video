"""Testes dos CLIs e re-exports da v0.5.0: doctor, generate-visuals, produce e AST."""

from __future__ import annotations

import ast
import io
import json
import re
import subprocess
from pathlib import Path

import pytest
from PIL import Image

import dark_video_generator
import dark_video_generator.cli as cli_mod
import dark_video_generator.stages as stages_pkg
from dark_video_generator.config import CostsConfig
from dark_video_generator.observability.cost_ledger import load_entries
from dark_video_generator.providers.base import BaseProvider
from dark_video_generator.providers.registry import ProviderRegistry
from dark_video_generator.stages.muse_render import probe_file
from tests.conftest import make_pack_dict

ROOT = Path(__file__).resolve().parents[1]


def _make_png_bytes(width: int = 1280, height: int = 720, color: tuple[int, int, int] = (25, 55, 95)) -> bytes:
    img = Image.new("RGB", (width, height), color=color)
    buf = io.BytesIO()
    img.save(buf, format="PNG")
    return buf.getvalue()


def _make_mp3_bytes(tmp_path: Path, name: str = "stub-narr", duration_sec: float = 1.0) -> bytes:
    out = tmp_path / f"{name}.mp3"
    subprocess.run(
        [
            "ffmpeg", "-y", "-f", "lavfi",
            "-i", f"sine=frequency=440:duration={duration_sec}",
            "-c:a", "libmp3lame", "-ar", "44100", "-ac", "1",
            str(out),
        ],
        capture_output=True,
        check=True,
    )
    return out.read_bytes()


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
        super().__init__(api_key="stub-el" if available else None)
        self._audio_bytes = audio_bytes
        self._available = available
        self.calls: list[dict] = []

    def is_available(self) -> bool:
        return self._available

    def estimate_cost_usd(self, char_count: int) -> float:
        return round(char_count / 1000.0 * 0.08, 2)

    def synthesize(self, text: str, dry_run: bool = True, **kwargs) -> dict:
        self.calls.append({"text": text, "dry_run": dry_run, **kwargs})
        if dry_run:
            return {"status": "dry-run", "provider": self.name, "audio_produced": False}
        return {
            "status": "ok",
            "provider": self.name,
            "audio_produced": True,
            "audio_bytes": self._audio_bytes,
        }


class _StubGoogleTTS(BaseProvider):
    name = "google-tts"

    def __init__(self, audio_bytes: bytes, *, available: bool = True) -> None:
        super().__init__(api_key="stub-google" if available else None)
        self._audio_bytes = audio_bytes
        self._available = available
        self.calls: list[dict] = []

    def is_available(self) -> bool:
        return self._available

    def estimate_cost_usd(self, char_count: int) -> float:
        return round(char_count / 1_000_000 * 16.0, 2)

    def synthesize(self, text: str, dry_run: bool = True, **kwargs) -> dict:
        self.calls.append({"text": text, "dry_run": dry_run, **kwargs})
        if dry_run:
            return {"status": "dry-run", "provider": self.name, "audio_produced": False}
        return {
            "status": "ok",
            "provider": self.name,
            "audio_produced": True,
            "audio_bytes": self._audio_bytes,
        }


class _StubImage(BaseProvider):
    name = "image"

    def __init__(self, png_bytes: bytes, *, available: bool = True) -> None:
        super().__init__(api_key="stub-google" if available else None)
        self._png_bytes = png_bytes
        self._available = available
        self.calls: list[dict] = []

    def is_available(self) -> bool:
        return self._available

    def estimate_cost_usd(self, char_count: int) -> float:
        return 0.0

    def synthesize(self, text: str, dry_run: bool = True, **kwargs) -> dict:
        self.calls.append({"prompt": text, "dry_run": dry_run, **kwargs})
        if dry_run:
            return {"status": "dry-run", "provider": self.name, "image_produced": False}
        return {
            "status": "ok",
            "provider": self.name,
            "image_produced": True,
            "image_bytes": self._png_bytes,
        }


class _StubVideo(BaseProvider):
    name = "video"

    def __init__(self, *, available: bool = False) -> None:
        super().__init__(api_key="stub-google" if available else None)
        self._available = available

    def is_available(self) -> bool:
        return self._available

    def estimate_cost_usd(self, char_count: int) -> float:
        return 0.0

    def synthesize(self, text: str, dry_run: bool = True, **kwargs) -> dict:
        return {"status": "dry-run", "provider": self.name, "video_produced": False}


def test_version_050_e_reexports_stages(capsys):
    assert dark_video_generator.__version__ == "0.5.0"
    pyproject_text = (ROOT / "pyproject.toml").read_text(encoding="utf-8")
    assert 'version = "0.5.0"' in pyproject_text

    with pytest.raises(SystemExit) as exc:
        cli_mod.main(["--version"])
    assert exc.value.code == 0
    assert "0.5.0" in capsys.readouterr().out

    expected = [
        "check_environment",
        "format_doctor_report",
        "SENSITIVE_NICHES",
        "VALID_NICHES",
        "VALID_STRUCTURES",
        "VALID_VIDEO_TYPES",
        "evaluate_brief_compliance",
        "build_brief_pack",
        "SceneVisualTask",
        "VisualsExecutionPlan",
        "build_visuals_plan",
        "visuals_plan_to_dict",
        "visuals_plan_to_markdown",
        "generate_visuals",
        "run_production",
    ]
    for name in expected:
        assert hasattr(stages_pkg, name), f"falta re-export {name} em stages"
        assert name in stages_pkg.__all__, f"falta {name} em stages.__all__"


def test_cli_todas_funcoes_tem_no_maximo_150_linhas():
    cli_src = (ROOT / "src" / "dark_video_generator" / "cli.py").read_text(encoding="utf-8")
    tree = ast.parse(cli_src)
    for node in ast.walk(tree):
        if isinstance(node, (ast.FunctionDef, ast.AsyncFunctionDef)):
            span = (node.end_lineno or node.lineno) - node.lineno + 1
            assert span <= 150, f"Função {node.name} em cli.py tem {span} linhas (máx 150)"


def test_cli_doctor_texto_json_strict_e_sem_vazamento_de_chave(tmp_path, monkeypatch, capsys):
    for var in ("ELEVENLABS_API_KEY", "ELEVENLABS_VOICE_ID", "GOOGLE_API_KEY", "PIPER_VOICE_MODEL"):
        monkeypatch.delenv(var, raising=False)
    monkeypatch.setattr(cli_mod, "_project_root", lambda: str(tmp_path))

    # Sem chaves: texto retorna 0, --strict retorna 1
    assert cli_mod.main(["doctor"]) == 0
    text_out = capsys.readouterr().out
    assert "Diagnóstico de ambiente" in text_out
    assert "INCOMPLETO" in text_out
    assert re.search(r"\bgerad[oa]s?\b", text_out.lower()) is None

    assert cli_mod.main(["doctor", "--strict"]) == 1
    capsys.readouterr()

    # --json com segredos simulados nunca vaza os valores das chaves
    secret_el = "segredo-simulado-el-555"
    secret_voice = "voz-simulada-666"
    secret_google = "segredo-simulado-google-777"
    monkeypatch.setenv("ELEVENLABS_API_KEY", secret_el)
    monkeypatch.setenv("ELEVENLABS_VOICE_ID", secret_voice)
    monkeypatch.setenv("GOOGLE_API_KEY", secret_google)

    code_json = cli_mod.main(["doctor", "--json", "--strict"])
    assert code_json == 0
    raw_json = capsys.readouterr().out
    payload = json.loads(raw_json)
    assert payload["ready_for_full_production"] is True
    for secret in (secret_el, secret_voice, secret_google):
        assert secret not in raw_json


def test_cli_check_providers_e_narrate_google_tts(tmp_path, pack_path, monkeypatch, capsys):
    _isolate_ledger(monkeypatch, tmp_path)
    secret_google = "chave-simulada-google-check-providers"
    monkeypatch.delenv("ELEVENLABS_API_KEY", raising=False)
    monkeypatch.delenv("ELEVENLABS_VOICE_ID", raising=False)
    monkeypatch.delenv("PIPER_VOICE_MODEL", raising=False)
    monkeypatch.setenv("GOOGLE_API_KEY", secret_google)

    assert cli_mod.main(["check-providers"]) == 0
    out_cp = capsys.readouterr().out
    assert "GOOGLE_API_KEY configurada: sim" in out_cp
    assert "faster-whisper" in out_cp
    assert "Piper (TTS local)" in out_cp
    assert secret_google not in out_cp

    # narrate aceita --provider google-tts em dry-run sem produzir áudio
    narr_out = tmp_path / "narr-google-dry"
    code = cli_mod.main(
        ["narrate", "--pack", str(pack_path), "--out", str(narr_out), "--provider", "google-tts"]
    )
    assert code == 0
    out_narr = capsys.readouterr().out
    assert "google-tts" in out_narr
    assert "nenhum áudio foi produzido" in out_narr.lower()
    assert "gerado" not in out_narr.lower()
    assert not list(narr_out.glob("*.mp3"))


def test_cli_generate_visuals_dry_run_preview_v13_e_approve(tmp_path, monkeypatch, capsys):
    ledger = _isolate_ledger(monkeypatch, tmp_path)
    for var in ("ELEVENLABS_API_KEY", "ELEVENLABS_VOICE_ID", "GOOGLE_API_KEY", "PIPER_VOICE_MODEL"):
        monkeypatch.delenv(var, raising=False)

    # Pack com 4 cenas para testar --preview-only (V14)
    scenes = [
        {
            "start_sec": idx * 15,
            "end_sec": (idx + 1) * 15,
            "narration": f"Cena {idx + 1} do teste visual.",
            "visual_direction": f"Mapa {idx + 1}.",
            "broll_prompts": [f"mapa {idx + 1}"],
        }
        for idx in range(4)
    ]
    pack_file = tmp_path / "pack4.json"
    pack_file.write_text(
        json.dumps(make_pack_dict(duration_min=1, scenes=scenes), ensure_ascii=False),
        encoding="utf-8",
    )

    # 1. Dry-run + --preview-only (V14): só 3 tarefas planejadas, nenhum arquivo de imagem
    dry_dir = tmp_path / "vis-dry"
    assert (
        cli_mod.main(
            ["generate-visuals", "--pack", str(pack_file), "--out", str(dry_dir), "--preview-only"]
        )
        == 0
    )
    captured = capsys.readouterr()
    assert "Nenhuma imagem ou vídeo foi produzido (dry-run)." in captured.out
    assert "gerado" not in captured.out.lower()
    assert "gerado" not in captured.err.lower()
    plan_data = json.loads((dry_dir / "visuals-gen-plan.json").read_text(encoding="utf-8"))
    assert len(plan_data["tasks"]) == 3
    assert not list(dry_dir.glob("*.png"))
    assert not (dry_dir / "visuals-report.json").exists()

    # 2. V13: --max-video-clips 3 sai com código 2
    assert (
        cli_mod.main(
            [
                "generate-visuals",
                "--pack",
                str(pack_file),
                "--out",
                str(tmp_path / "vis-v13"),
                "--max-video-clips",
                "3",
            ]
        )
        == 2
    )
    assert "V13" in capsys.readouterr().err

    # 3. --approve sem GOOGLE_API_KEY sai com código 1
    assert (
        cli_mod.main(
            ["generate-visuals", "--pack", str(pack_file), "--out", str(tmp_path / "vis-nokey"), "--approve"]
        )
        == 1
    )
    assert "GOOGLE_API_KEY" in capsys.readouterr().err

    # 4. --approve com stub salvando PNGs reais e retomada idempotente
    png_bytes = _make_png_bytes(640, 360)
    img_stub = _StubImage(png_bytes, available=True)
    reg = ProviderRegistry()
    reg.register(img_stub)
    reg.register(_StubVideo(available=False))
    monkeypatch.setattr(cli_mod, "default_registry", lambda *_a, **_kw: reg)

    ok_dir = tmp_path / "vis-ok"
    assert (
        cli_mod.main(
            ["generate-visuals", "--pack", str(pack_file), "--out", str(ok_dir), "--preview-only", "--approve"]
        )
        == 0
    )
    out_ok = capsys.readouterr().out
    assert "visuals-report.json" in out_ok
    assert len(img_stub.calls) == 3
    for idx in range(1, 4):
        assert (ok_dir / f"cena0{idx}.png").read_bytes() == png_bytes
    assert not (ok_dir / "cena04.png").exists()
    assert len(load_entries(str(ledger))) >= 2

    # 5. Segunda execução sem --force reutiliza as 3 imagens (0 novas chamadas)
    assert (
        cli_mod.main(
            ["generate-visuals", "--pack", str(pack_file), "--out", str(ok_dir), "--preview-only", "--approve"]
        )
        == 0
    )
    capsys.readouterr()
    assert len(img_stub.calls) == 3


def test_cli_produce_dry_run_bloqueio_v09_e_ponta_a_ponta(tmp_path, pack_path, monkeypatch, capsys):
    _isolate_ledger(monkeypatch, tmp_path)
    for var in ("ELEVENLABS_API_KEY", "ELEVENLABS_VOICE_ID", "GOOGLE_API_KEY", "PIPER_VOICE_MODEL"):
        monkeypatch.delenv(var, raising=False)

    # 1. Dry-run sem --approve
    dry_dir = tmp_path / "prod-dry"
    assert cli_mod.main(["produce", "--pack", str(pack_path), "--out", str(dry_dir)]) == 0
    captured = capsys.readouterr()
    assert "Nenhum áudio, imagem ou vídeo foi produzido (dry-run)." in captured.out
    assert "Prontidão (.env)" in captured.out
    assert "gerado" not in captured.out.lower()
    assert "gerado" not in captured.err.lower()
    assert (dry_dir / "produce-plan.json").is_file()
    assert (dry_dir / "produce-plan.md").is_file()
    assert not (dry_dir / "final" / "video_final.mp4").exists()

    # 2. --approve sem --approve-motion-map bloqueia com código 1 (V09)
    blocked_dir = tmp_path / "prod-blocked"
    assert cli_mod.main(["produce", "--pack", str(pack_path), "--out", str(blocked_dir), "--approve"]) == 1
    assert "V09" in capsys.readouterr().err
    assert not (blocked_dir / "assets").exists()

    # 3. --approve --preview-only (V14) conclui prévia sem renderizar
    mp3_bytes = _make_mp3_bytes(tmp_path, "prod-narr", duration_sec=1.0)
    png_bytes = _make_png_bytes(1280, 720)
    el_stub = _StubElevenLabs(mp3_bytes, available=True)
    gtts_stub = _StubGoogleTTS(mp3_bytes, available=True)
    img_stub = _StubImage(png_bytes, available=True)
    vid_stub = _StubVideo(available=False)

    reg = ProviderRegistry()
    reg.register(el_stub)
    reg.register(gtts_stub)
    reg.register(img_stub)
    reg.register(vid_stub)
    monkeypatch.setattr(cli_mod, "default_registry", lambda *_a, **_kw: reg)

    prev_dir = tmp_path / "prod-preview"
    assert (
        cli_mod.main(
            ["produce", "--pack", str(pack_path), "--out", str(prev_dir), "--approve", "--preview-only"]
        )
        == 0
    )
    out_prev = capsys.readouterr().out
    assert "V14" in out_prev
    assert not (prev_dir / "final" / "video_final.mp4").exists()

    # 4. --approve --approve-motion-map ponta a ponta via registry monkeypatched
    e2e_dir = tmp_path / "prod-e2e"
    code = cli_mod.main(
        [
            "produce",
            "--pack",
            str(pack_path),
            "--out",
            str(e2e_dir),
            "--approve",
            "--approve-motion-map",
        ]
    )
    assert code == 0
    out_e2e = capsys.readouterr().out
    assert "video_final.mp4" in out_e2e
    assert "publish-pack.json" in out_e2e
    assert "produce-report.json" in out_e2e

    final_mp4 = e2e_dir / "final" / "video_final.mp4"
    assert final_mp4.is_file()
    assert (e2e_dir / "final" / "publish-pack.json").is_file()
    assert (e2e_dir / "produce-report.json").is_file()

    info = probe_file(str(final_mp4))
    assert info["width"] == 1920
    assert info["height"] == 1080
    assert info["duration_sec"] > 0
