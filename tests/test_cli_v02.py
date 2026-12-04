"""Testes dos novos comandos do CLI (v0.2.0)."""

from __future__ import annotations

import json
import subprocess
from pathlib import Path

from dark_video_generator.cli import main

ROOT = Path(__file__).resolve().parents[1]


def _ffmpeg(*args: str) -> None:
    subprocess.run(["ffmpeg", "-y", *args], capture_output=True, check=True)


def test_render_manifest_emite_contrato(tmp_path, pack_path):
    out = tmp_path / "prova"
    assert main(["render-manifest", "--pack", str(pack_path), "--out", str(out)]) == 0
    manifest = json.loads((out / "render-manifest.json").read_text(encoding="utf-8"))
    assert manifest["manifest_version"] == "1.0"
    assert len(manifest["scenes"]) == 2
    assert (out / "motion-map.json").exists()
    assert (out / "sfx-plan.json").exists()
    assert manifest["motion_map"]["approved"] is False


def test_motion_map_approve_carimba_aprovacao(tmp_path, pack_path):
    out = tmp_path / "mapa"
    assert main(["motion-map", "--pack", str(pack_path), "--out", str(out)]) == 0
    map_path = out / "motion-map.json"
    assert main(["motion-map", "--approve", "--map", str(map_path)]) == 0
    data = json.loads(map_path.read_text(encoding="utf-8"))
    assert data["approved"] is True
    assert data["approved_at"]


def test_motion_map_approve_sem_map_e_erro_de_uso():
    assert main(["motion-map", "--approve"]) == 2


def test_aprendizado_fluxo_completo(tmp_path):
    notebook = tmp_path / "aprendizado.md"
    assert main(["aprendizado", "--notebook", str(notebook), "--list"]) == 0
    assert main(["aprendizado", "--notebook", str(notebook), "--add",
                 "--scene", "4", "--wrong", "legenda errada",
                 "--changed", "narração re-gravada"]) == 0
    assert main(["aprendizado", "--notebook", str(notebook), "--promote", "C1",
                 "--rule", "Legenda sempre sincronizada com a cena."]) == 0
    text = notebook.read_text(encoding="utf-8")
    assert "[R1] Legenda sempre sincronizada com a cena." in text
    assert "promovida (R1)" in text


def test_word_srt_estimado_quando_sem_faster_whisper(tmp_path):
    audio = tmp_path / "narr.mp3"
    _ffmpeg("-f", "lavfi", "-i", "sine=frequency=440:duration=2",
            "-c:a", "libmp3lame", str(audio))
    out = tmp_path / "legenda-palavras.srt"
    assert main(["word-srt", "--audio", str(audio), "--text", "O cavalo galopa pelo campo.",
                 "--out", str(out)]) == 0
    assert out.exists()
    note = (tmp_path / "legenda-palavras.srt.NOTA.md").read_text(encoding="utf-8")
    assert "ESTIMADO" in note


def test_muse_render_dry_run_valida_e_nao_monta(tmp_path, pack_path):
    out = tmp_path / "prova"
    assert main(["render-manifest", "--pack", str(pack_path), "--out", str(out)]) == 0
    assets = tmp_path / "assets"
    assets.mkdir()
    for i in (1, 2):
        _ffmpeg("-f", "lavfi", "-i", "color=c=0x3E6B2F:s=1280x720:d=1",
                "-frames:v", "1", str(assets / f"cena{i:02d}.png"))
        _ffmpeg("-f", "lavfi", "-i", "sine=frequency=440:duration=2",
                "-c:a", "libmp3lame", str(assets / f"narracao-cena{i:02d}.mp3"))
    # Sem aprovar o mapa, a validação reprova.
    assert main(["muse-render", "--manifest", str(out / "render-manifest.json"),
                 "--assets-dir", str(assets)]) == 1
    assert main(["motion-map", "--approve", "--map", str(out / "motion-map.json")]) == 0
    # O manifest embute o mapa — re-emitir não é preciso aqui: aprovar o
    # mapa no manifest é feito pelo agente; para o teste, aprovar no JSON:
    manifest = json.loads((out / "render-manifest.json").read_text(encoding="utf-8"))
    manifest["motion_map"]["approved"] = True
    manifest["motion_map"]["approved_at"] = "2026-12-04T00:00:00Z"
    (out / "render-manifest.json").write_text(json.dumps(manifest, ensure_ascii=False), encoding="utf-8")
    assert main(["muse-render", "--manifest", str(out / "render-manifest.json"),
                 "--assets-dir", str(assets)]) == 0


def test_plan_emite_novos_artefatos_v02(tmp_path, pack_path):
    out = tmp_path / "plano"
    assert main(["plan", "--pack", str(pack_path), "--out", str(out)]) == 0
    for name in ("motion-map.md", "motion-map.json", "sfx-plan.json",
                 "render-manifest.json", "narracao-palavras.srt",
                 "narracao-palavras.NOTA.md"):
        assert (out / name).exists(), f"falta {name}"
    note = (out / "narracao-palavras.NOTA.md").read_text(encoding="utf-8")
    assert "ESTIMADO" in note


def test_plan_com_design_isabela(tmp_path, pack_path):
    out = tmp_path / "plano"
    assert main(["plan", "--pack", str(pack_path), "--out", str(out),
                 "--design", str(ROOT / "templates" / "design-exemplo.md")]) == 0
    manifest = json.loads((out / "render-manifest.json").read_text(encoding="utf-8"))
    assert manifest["channel"]["design_channel"] == "canal Isabela (exemplo)"
    assert "sítio brasileiro" in manifest["scenes"][0]["image_prompt"]
