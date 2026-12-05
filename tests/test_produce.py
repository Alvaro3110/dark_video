"""Testes do estágio de produção completa ponta a ponta (v0.5.0)."""

from __future__ import annotations

import ast
import io
import json
import subprocess
from pathlib import Path

import pytest
from PIL import Image

from dark_video_generator.config import CostsConfig, ElevenLabsConfig, load_providers_config
from dark_video_generator.models import PromptPack
from dark_video_generator.providers.base import BaseProvider
from dark_video_generator.providers.registry import ProviderRegistry
from dark_video_generator.stages.brief_builder import build_brief_pack
from dark_video_generator.stages.motion_map import (
    build_motion_map,
    motion_map_to_json,
)
from dark_video_generator.stages.muse_render import probe_file
from dark_video_generator.stages.produce import run_production
from dark_video_generator.stages.storyboard import build_storyboard
from tests.conftest import make_pack_dict

ROOT = Path(__file__).resolve().parents[1]


def _make_png_bytes(width: int = 1280, height: int = 720, color: tuple[int, int, int] = (30, 64, 110)) -> bytes:
    img = Image.new("RGB", (width, height), color=color)
    buf = io.BytesIO()
    img.save(buf, format="PNG")
    return buf.getvalue()


def _make_mp3_bytes(tmp_path: Path, name: str, duration_sec: float = 1.5, freq: int = 440) -> bytes:
    out = tmp_path / f"{name}.mp3"
    subprocess.run(
        [
            "ffmpeg", "-y", "-f", "lavfi",
            "-i", f"sine=frequency={freq}:duration={duration_sec}",
            "-c:a", "libmp3lame", "-ar", "44100", "-ac", "1",
            str(out),
        ],
        capture_output=True,
        check=True,
    )
    return out.read_bytes()


def _make_music_mp3(path: Path, duration_sec: float = 2.0) -> Path:
    subprocess.run(
        [
            "ffmpeg", "-y", "-f", "lavfi",
            "-i", f"sine=frequency=220:duration={duration_sec}",
            "-c:a", "libmp3lame", "-ar", "44100", "-ac", "1",
            str(path),
        ],
        capture_output=True,
        check=True,
    )
    return path


class _StubElevenLabsProvider(BaseProvider):
    name = "elevenlabs"

    def __init__(self, audio_bytes: bytes, *, available: bool = True) -> None:
        super().__init__(api_key="stub-el-key" if available else None)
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


class _StubImageProvider(BaseProvider):
    name = "image"

    def __init__(self, png_bytes: bytes | None = None, *, available: bool = True) -> None:
        super().__init__(api_key="stub-google-key" if available else None)
        self._png_bytes = png_bytes if png_bytes is not None else _make_png_bytes()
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


class _StubVideoProvider(BaseProvider):
    name = "video"

    def __init__(self, *, available: bool = True) -> None:
        super().__init__(api_key="stub-google-key" if available else None)
        self._available = available
        self.calls: list[dict] = []

    def is_available(self) -> bool:
        return self._available

    def estimate_cost_usd(self, char_count: int) -> float:
        return 0.0

    def synthesize(self, text: str, dry_run: bool = True, **kwargs) -> dict:
        self.calls.append({"prompt": text, "dry_run": dry_run, **kwargs})
        return {"status": "dry-run", "provider": self.name, "video_produced": False}


def _el_config() -> ElevenLabsConfig:
    providers = load_providers_config(str(ROOT / "config" / "providers.yaml"))
    cfg = ElevenLabsConfig.from_env_and_yaml({}, providers)
    cfg.voice_id = "voz-teste-canal"
    return cfg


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


def _registry_with_stubs(tmp_path: Path, *, duration_sec: float = 1.5) -> tuple[ProviderRegistry, _StubElevenLabsProvider, _StubImageProvider, _StubVideoProvider]:
    audio_bytes = _make_mp3_bytes(tmp_path, "stub-narr", duration_sec=duration_sec)
    png_bytes = _make_png_bytes(1280, 720)
    el = _StubElevenLabsProvider(audio_bytes)
    img = _StubImageProvider(png_bytes)
    vid = _StubVideoProvider()
    reg = ProviderRegistry()
    reg.register(el)
    reg.register(img)
    reg.register(vid)
    return reg, el, img, vid


def _build_pack_via_brief(tmp_path: Path, *, n_insights: int = 3) -> PromptPack:
    brief_dir = tmp_path / "brief-out"
    insights = [
        f"Insight {i} sobre história econômica e decisões reais"
        for i in range(1, n_insights + 1)
    ]
    res = build_brief_pack(
        {
            "niche": "historia",
            "topic": "A crise cambial asiática de 1997",
            "thesis": "Reservas finitas não sustentam câmbio fixo sob ataque especulativo prolongado.",
            "insights": insights,
            "audience": "adultos curiosos por história econômica",
            "duration_min": 1,
            "video_type": "long",
            "structure": "tese-antitese",
            "approve": True,
        },
        str(brief_dir),
    )
    assert res["ok"] is True
    pack_data = json.loads((brief_dir / "prompt-pack.json").read_text(encoding="utf-8"))
    return PromptPack.from_dict(pack_data)


def test_todas_as_funcoes_tem_no_maximo_150_linhas():
    produce_src = (ROOT / "src" / "dark_video_generator" / "stages" / "produce.py").read_text(
        encoding="utf-8"
    )
    tree = ast.parse(produce_src)
    for node in ast.walk(tree):
        if isinstance(node, (ast.FunctionDef, ast.AsyncFunctionDef)):
            span = (node.end_lineno or node.lineno) - node.lineno + 1
            assert span <= 150, f"Função {node.name} tem {span} linhas (máximo 150)"


def test_dry_run_sem_approve_zero_chamadas_e_sem_gerado(tmp_path, monkeypatch, pack):
    _isolate_ledger(monkeypatch, tmp_path)
    reg, el, img, vid = _registry_with_stubs(tmp_path)
    out_dir = tmp_path / "prod-dry"

    result = run_production(
        pack,
        str(out_dir),
        project_root=str(ROOT),
        approve=False,
        registry=reg,
        elevenlabs_config=_el_config(),
    )

    assert result["ok"] is True
    assert result["dry_run"] is True
    assert result["produced"] is False
    assert result["rendered"] is False
    assert result["video_file"] is None
    assert "readiness" in result
    assert result["estimated_cost_usd"] >= 0.0
    assert result["budget_usd"] > 0.0
    assert el.calls == []
    assert img.calls == []
    assert vid.calls == []

    plan_json_path = Path(result["plan_json"])
    plan_md_path = Path(result["plan_md"])
    assert plan_json_path.is_file()
    assert plan_md_path.is_file()
    plan_md = plan_md_path.read_text(encoding="utf-8")
    plan_json_text = plan_json_path.read_text(encoding="utf-8")
    assert "gerado" not in plan_md.lower()
    assert "gerado" not in plan_json_text.lower()
    assert "gerado" not in json.dumps(result, ensure_ascii=False).lower()
    assert not (out_dir / "assets").exists()
    assert not (out_dir / "final").exists()


def test_bloqueio_sem_motion_map_aprovado_nao_chama_provedores(tmp_path, monkeypatch, pack):
    _isolate_ledger(monkeypatch, tmp_path)
    reg, el, img, vid = _registry_with_stubs(tmp_path)
    out_dir = tmp_path / "prod-blocked"

    result = run_production(
        pack,
        str(out_dir),
        project_root=str(ROOT),
        approve=True,
        approve_motion_map=False,
        registry=reg,
        elevenlabs_config=_el_config(),
    )

    assert result["ok"] is False
    assert result["blocked"] is True
    assert result["rendered"] is False
    assert "V09" in result["error"]
    assert el.calls == []
    assert img.calls == []
    assert vid.calls == []
    assert not (out_dir / "assets").exists()

    # Também bloqueia quando motion_map_path existe mas ainda não está aprovado
    mm = build_motion_map(pack, build_storyboard(pack))
    mm_path = tmp_path / "motion-map-unapproved.json"
    mm_path.write_text(motion_map_to_json(mm), encoding="utf-8")

    result2 = run_production(
        pack,
        str(out_dir),
        project_root=str(ROOT),
        approve=True,
        approve_motion_map=False,
        motion_map_path=str(mm_path),
        registry=reg,
        elevenlabs_config=_el_config(),
    )
    assert result2["ok"] is False
    assert result2["blocked"] is True
    assert result2["rendered"] is False
    assert el.calls == []
    assert img.calls == []


def test_preview_only_v14_gera_ate_3_imagens_e_para_antes_do_render(tmp_path, monkeypatch):
    _isolate_ledger(monkeypatch, tmp_path)
    reg, el, img, vid = _registry_with_stubs(tmp_path, duration_sec=1.2)
    pack = _build_pack_via_brief(tmp_path, n_insights=3)  # 5 cenas no total
    assert len(pack.scenes) == 5
    out_dir = tmp_path / "prod-preview"

    result = run_production(
        pack,
        str(out_dir),
        project_root=str(ROOT),
        approve=True,
        preview_only=True,
        registry=reg,
        elevenlabs_config=_el_config(),
    )

    assert result["ok"] is True
    assert result["dry_run"] is False
    assert result["produced"] is True
    assert result["preview_only"] is True
    assert result["rendered"] is False
    assert result["video_file"] is None
    assert "V14" in result["note"]
    assert len(img.calls) == 3
    assert len(result["visuals"]["files"]) == 3
    assets_dir = Path(result["assets_dir"])
    assert (assets_dir / "cena01.png").is_file()
    assert (assets_dir / "cena02.png").is_file()
    assert (assets_dir / "cena03.png").is_file()
    assert not (assets_dir / "cena04.png").exists()
    assert not (assets_dir / "cena05.png").exists()
    assert not (out_dir / "final" / "video_final.mp4").exists()
    assert not (out_dir / "produce-report.json").exists()


def test_validacoes_v01_v13_e_music_inexistente(tmp_path, monkeypatch, pack_dict):
    _isolate_ledger(monkeypatch, tmp_path)
    reg, el, img, _ = _registry_with_stubs(tmp_path)

    bad_pack = PromptPack.from_dict({**pack_dict, "compliance": {"overall_passed": False}})
    with pytest.raises(ValueError, match="overall_passed"):
        run_production(bad_pack, str(tmp_path / "bad"), project_root=str(ROOT), registry=reg)

    pack = PromptPack.from_dict(pack_dict)
    with pytest.raises(ValueError, match="V13"):
        run_production(
            pack,
            str(tmp_path / "v13"),
            project_root=str(ROOT),
            max_video_clips=3,
            registry=reg,
        )

    with pytest.raises(FileNotFoundError):
        run_production(
            pack,
            str(tmp_path / "no-music"),
            project_root=str(ROOT),
            approve=True,
            approve_motion_map=True,
            music_path=str(tmp_path / "ausente.mp3"),
            registry=reg,
            elevenlabs_config=_el_config(),
        )
    assert el.calls == []
    assert img.calls == []


def test_producao_completa_end_to_end_com_shorts_e_idempotencia(tmp_path, monkeypatch):
    _isolate_ledger(monkeypatch, tmp_path)
    reg, el, img, vid = _registry_with_stubs(tmp_path, duration_sec=1.0)
    pack = _build_pack_via_brief(tmp_path, n_insights=3)
    music_file = _make_music_mp3(tmp_path / "musica.mp3", duration_sec=2.0)
    char_ref = tmp_path / "personagem-ref.png"
    char_ref.write_bytes(_make_png_bytes(512, 512, color=(90, 40, 40)))

    design_file = tmp_path / "design.md"
    design_file.write_text(
        "# Design — Canal Teste\n\n"
        "## Fontes\n\n- titulo: DejaVu Sans\n\n"
        "## Cores\n\n- primaria: #1E3A5F\n\n"
        "## Prompt de imagem\n\n- prefixo: Gravura editorial histórica em 16:9.\n",
        encoding="utf-8",
    )

    out_dir = tmp_path / "prod-e2e"
    result = run_production(
        pack,
        str(out_dir),
        project_root=str(ROOT),
        design_path=str(design_file),
        approve=True,
        approve_motion_map=True,
        music_path=str(music_file),
        character_ref=str(char_ref),
        with_shorts=True,
        registry=reg,
        elevenlabs_config=_el_config(),
    )

    assert result["ok"] is True
    assert result["dry_run"] is False
    assert result["produced"] is True
    assert result["rendered"] is True
    assert len(el.calls) == len(pack.scenes)
    assert len(img.calls) == len(pack.scenes)
    assert vid.calls == []

    # Artefatos principais
    final_mp4 = Path(result["video_file"])
    assert final_mp4.is_file()
    assert final_mp4.name == "video_final.mp4"
    assert result["render_report"]["render"]["music_mixed"] is True
    assert Path(result["publish_pack_file"]).is_file()
    assert (out_dir / "final" / "render-report.json").is_file()
    assert (out_dir / "render-manifest.json").is_file()
    assert (out_dir / "retime" / "retime-report.json").is_file()
    assert (out_dir / "produce-report.json").is_file()

    # Probe real do vídeo final (vídeo + áudio)
    video_probe = probe_file(str(final_mp4))
    assert video_probe["width"] == 1920
    assert video_probe["height"] == 1080
    assert video_probe["duration_sec"] > 0

    ffprobe_streams = subprocess.run(
        [
            "ffprobe", "-v", "error", "-show_entries", "stream=codec_type",
            "-of", "json", str(final_mp4),
        ],
        capture_output=True, text=True, check=True,
    )
    stream_types = {s["codec_type"] for s in json.loads(ffprobe_streams.stdout)["streams"]}
    assert {"video", "audio"} <= stream_types

    # Verifica V19 e V08 no render-manifest.json
    manifest_data = json.loads((out_dir / "render-manifest.json").read_text(encoding="utf-8"))
    assert manifest_data["channel"]["character_ref"] == str(char_ref)
    assert manifest_data["music"]["file"] == str(music_file.resolve())
    assert manifest_data["motion_map"]["approved"] is True
    assert "Gravura editorial histórica em 16:9." in manifest_data["scenes"][0]["image_prompt"]

    # Shorts 9:16 reais gerados em shorts/
    assert result["shorts"] is not None
    shorts_list = result["shorts"]["shorts"]
    assert len(shorts_list) >= 1
    for short_item in shorts_list:
        sp = Path(short_item["file"])
        assert sp.is_file()
        s_probe = probe_file(str(sp))
        assert s_probe["width"] == 1080
        assert s_probe["height"] == 1920
        assert s_probe["duration_sec"] > 0

    # Idempotência: segunda chamada com force=False reutiliza narração e visuais (0 chamadas novas)
    el_calls_before = len(el.calls)
    img_calls_before = len(img.calls)
    result2 = run_production(
        pack,
        str(out_dir),
        project_root=str(ROOT),
        design_path=str(design_file),
        approve=True,
        approve_motion_map=True,
        music_path=str(music_file),
        character_ref=str(char_ref),
        with_shorts=False,
        force=False,
        registry=reg,
        elevenlabs_config=_el_config(),
    )
    assert result2["rendered"] is True
    assert len(el.calls) == el_calls_before
    assert len(img.calls) == img_calls_before
    assert result2["visuals"]["reused_count"] == len(pack.scenes)
    assert result2["visuals"]["produced_count"] == 0
    assert result2["narration"]["synthesized_scenes"] == []
    assert result2["narration"]["reused_scenes"] == list(range(1, len(pack.scenes) + 1))


def test_motion_map_aprovado_externo_retomada_parcial_e_force(tmp_path, monkeypatch, pack):
    _isolate_ledger(monkeypatch, tmp_path)
    reg, el, img, _ = _registry_with_stubs(tmp_path, duration_sec=0.8)

    # Motion map aprovado externamente sobre os tempos originais (0-60s, 60-120s)
    mm = build_motion_map(pack, build_storyboard(pack))
    mm.approved = True
    mm.approved_at = "2026-12-05T03:00:00Z"
    mm_path = tmp_path / "motion-map-approved.json"
    mm_path.write_text(motion_map_to_json(mm), encoding="utf-8")

    # Pré-popula cena 1 em assets/ para validar retomada parcial
    out_dir = tmp_path / "prod-partial"
    assets_dir = out_dir / "assets"
    assets_dir.mkdir(parents=True)
    (assets_dir / "narracao-cena01.mp3").write_bytes(_make_mp3_bytes(tmp_path, "pre-cena1", duration_sec=0.8))
    (assets_dir / "cena01.png").write_bytes(_make_png_bytes(1280, 720, color=(10, 20, 30)))

    result = run_production(
        pack,
        str(out_dir),
        project_root=str(ROOT),
        approve=True,
        approve_motion_map=False,
        motion_map_path=str(mm_path),
        registry=reg,
        elevenlabs_config=_el_config(),
    )

    assert result["rendered"] is True
    assert len(el.calls) == 1  # só cena 2
    assert len(img.calls) == 1  # só cena 2
    assert result["narration"]["reused_scenes"] == [1]
    assert result["narration"]["synthesized_scenes"] == [2]
    assert result["visuals"]["reused_count"] == 1
    assert result["visuals"]["produced_count"] == 1

    # force=True resintetiza todas as cenas
    result_force = run_production(
        pack,
        str(out_dir),
        project_root=str(ROOT),
        approve=True,
        approve_motion_map=False,
        motion_map_path=str(mm_path),
        force=True,
        registry=reg,
        elevenlabs_config=_el_config(),
    )
    assert result_force["rendered"] is True
    assert len(el.calls) == 3  # 1 anterior + 2 forçadas
    assert len(img.calls) == 3  # 1 anterior + 2 forçadas
    assert result_force["narration"]["synthesized_scenes"] == [1, 2]
    assert result_force["visuals"]["produced_count"] == 2

