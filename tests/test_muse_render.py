"""Testes do provedor Muse: render manifest + muse-render (v0.2.0)."""

from __future__ import annotations

import json
import subprocess
from pathlib import Path

import pytest

from dark_video_generator.stages.motion_map import build_motion_map
from dark_video_generator.stages.muse_render import (
    build_render_manifest,
    load_manifest,
    manifest_to_json,
    run_muse_render,
    validate_assets,
)
from dark_video_generator.stages.sfx import build_sfx_plan
from dark_video_generator.stages.storyboard import build_storyboard

ROOT = Path(__file__).resolve().parents[1]


def _ffmpeg(*args: str) -> None:
    subprocess.run(["ffmpeg", "-y", *args], capture_output=True, check=True)


def _make_assets(assets_dir: Path, scenes: int = 2, narr_sec: float = 2.0,
                 image_size: str = "1280x720", clip_sec: float | None = None) -> None:
    assets_dir.mkdir(parents=True, exist_ok=True)
    for i in range(1, scenes + 1):
        _ffmpeg("-f", "lavfi", "-i", f"color=c=0x3E6B2F:s={image_size}:d=1",
                "-frames:v", "1", str(assets_dir / f"cena{i:02d}.png"))
        _ffmpeg("-f", "lavfi", "-i", f"sine=frequency=440:duration={narr_sec}",
                "-c:a", "libmp3lame", str(assets_dir / f"narracao-cena{i:02d}.mp3"))
    if clip_sec is not None:
        _ffmpeg("-f", "lavfi", "-i",
                f"testsrc=duration={clip_sec}:size={image_size}:rate=30",
                "-c:v", "libx264", "-pix_fmt", "yuv420p",
                str(assets_dir / "cena01.mp4"))


def _manifest(pack, approve_map: bool = True, **overrides):
    board = build_storyboard(pack)
    motion_map = build_motion_map(pack, board)
    motion_map.approved = approve_map
    sfx_plan = build_sfx_plan(pack, motion_map=motion_map, sfx_dir="/tmp/inexistente-sfx")
    return build_render_manifest(pack, board, motion_map=motion_map, sfx_plan=sfx_plan, **overrides)


def test_manifest_traz_nomes_esperados_e_prompts_exatos(pack):
    manifest = _manifest(pack)
    assert manifest["manifest_version"] == "1.0"
    assert manifest["scenes"][0]["narration_audio"] == "narracao-cena01.mp3"
    assert manifest["scenes"][0]["image_file"] == "cena01.png"
    assert manifest["scenes"][0]["narration_text"] == pack.scenes[0].narration
    assert "cena01.png" in manifest["expected_assets"]
    assert manifest["motion_map"]["approved"] is True
    assert manifest["output"]["loudness_lufs"] == -14


def test_manifest_so_permite_video_em_2_cenas(pack):
    manifest = _manifest(pack)
    allowed = [s for s in manifest["scenes"] if s["video_allowed"]]
    assert len(allowed) <= 2
    assert manifest["scenes"][0]["video_allowed"] is True


def test_validacao_ok_com_assets_completos(tmp_path, pack):
    manifest = _manifest(pack)
    assets = tmp_path / "assets"
    _make_assets(assets)
    report = validate_assets(manifest, str(assets))
    assert report.valid, report.errors
    assert report.scenes[0].narration_duration_sec == pytest.approx(2.0, abs=0.2)
    assert report.scenes[0].visual_kind == "image"


def test_validacao_reprova_narracao_ausente(tmp_path, pack):
    manifest = _manifest(pack)
    assets = tmp_path / "assets"
    _make_assets(assets)
    (assets / "narracao-cena02.mp3").unlink()
    report = validate_assets(manifest, str(assets))
    assert not report.valid
    assert any("narração ausente" in e for e in report.errors)


def test_validacao_reprova_imagem_abaixo_do_minimo(tmp_path, pack):
    manifest = _manifest(pack)
    assets = tmp_path / "assets"
    _make_assets(assets, image_size="640x360")
    report = validate_assets(manifest, str(assets))
    assert not report.valid
    assert any("abaixo do mínimo" in e for e in report.errors)


def test_validacao_reprova_clipe_maior_que_8s(tmp_path, pack):
    manifest = _manifest(pack)
    assets = tmp_path / "assets"
    _make_assets(assets, clip_sec=9.0)
    report = validate_assets(manifest, str(assets))
    assert not report.valid
    assert any("V13" in e for e in report.errors)


def test_validacao_reprova_mapa_nao_aprovado(tmp_path, pack):
    manifest = _manifest(pack, approve_map=False)
    assets = tmp_path / "assets"
    _make_assets(assets)
    report = validate_assets(manifest, str(assets))
    assert not report.valid
    assert any("motion map não aprovado" in e for e in report.errors)


def test_validacao_avisa_narracao_curta_demais(tmp_path, pack):
    manifest = _manifest(pack)
    assets = tmp_path / "assets"
    _make_assets(assets, narr_sec=2.0)
    report = validate_assets(manifest, str(assets))
    assert report.valid
    assert any("menos de 50%" in w for w in report.warnings)


def test_manifest_com_versao_errada_e_rejeitado(tmp_path):
    bad = tmp_path / "manifest.json"
    bad.write_text(json.dumps({"manifest_version": "9.9", "scenes": []}), encoding="utf-8")
    with pytest.raises(ValueError, match="incompatível"):
        load_manifest(str(bad))


def test_dry_run_sem_approve_nao_monta(tmp_path, pack):
    manifest = _manifest(pack)
    assets = tmp_path / "assets"
    _make_assets(assets)
    out_dir = tmp_path / "final"
    report = run_muse_render(manifest, str(assets), str(out_dir), approve=False, project_root=str(ROOT))
    assert report["validation"]["valid"] is True
    assert report["rendered"] is False
    assert not (out_dir / "video_final.mp4").exists()


def test_render_aprovado_monta_mp4_real(tmp_path, pack_dict):
    """Prova de ponta a ponta com assets de teste: 2 cenas de 3 s."""
    pack_dict["scenes"] = [
        {"start_sec": 0, "end_sec": 3, "narration": "Primeira cena de teste.",
         "visual_direction": "Mapa de teste.", "broll_prompts": ["mapa de teste"]},
        {"start_sec": 3, "end_sec": 6, "narration": "Segunda cena de teste.",
         "visual_direction": "Gráfico de teste.", "broll_prompts": ["gráfico de teste"]},
    ]
    pack_dict["chapters"] = [
        {"time": "00:00", "title": "Introdução", "start_sec": 0},
        {"time": "00:03", "title": "Desenvolvimento", "start_sec": 3},
    ]
    pack_dict["duration_min"] = 1
    from dark_video_generator.models import PromptPack

    pack = PromptPack.from_dict(pack_dict)
    manifest = _manifest(pack)
    assets = tmp_path / "assets"
    _make_assets(assets, narr_sec=2.0)
    out_dir = tmp_path / "final"
    report = run_muse_render(manifest, str(assets), str(out_dir), approve=True, project_root=str(ROOT))
    assert report["validation"]["valid"] is True, report["validation"]["errors"]
    assert report["rendered"] is True
    final = out_dir / "video_final.mp4"
    assert final.exists()
    assert final.stat().st_size > 10_000
    assert report["render"]["duration_sec"] == pytest.approx(6.0, abs=0.5)
    assert report["render"]["resolution"] == [1920, 1080]
    assert (out_dir / "render-report.json").exists()
    assert (out_dir / "publish-pack.json").exists()
    audit = {c["id"]: c["passed"] for c in report["audit"]}
    assert audit["V01"] is True
    assert audit["V06"] is True
    assert audit["V13"] is True


def test_render_recusa_validacao_reprovada(tmp_path, pack):
    manifest = _manifest(pack, approve_map=False)
    assets = tmp_path / "assets"
    _make_assets(assets)
    out_dir = tmp_path / "final"
    report = run_muse_render(manifest, str(assets), str(out_dir), approve=True, project_root=str(ROOT))
    assert report["rendered"] is False
    assert not (out_dir / "video_final.mp4").exists()
