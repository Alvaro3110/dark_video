"""Testes da mixagem de música com ducking e do guardrail V20 no muse-render."""

from __future__ import annotations

import re
import subprocess
from pathlib import Path

import pytest

from dark_video_generator.models import PromptPack
from dark_video_generator.stages.motion_map import build_motion_map
from dark_video_generator.stages.muse_render import (
    _resolve_music_path,
    build_render_manifest,
    probe_file,
    run_muse_render,
)
from dark_video_generator.stages.sfx import build_sfx_plan
from dark_video_generator.stages.storyboard import build_storyboard

ROOT = Path(__file__).resolve().parents[1]


def _ffmpeg(*args: str) -> subprocess.CompletedProcess[str]:
    return subprocess.run(["ffmpeg", "-y", *args], capture_output=True, text=True, check=True)


def _short_pack(pack_dict: dict, scene_sec: int = 2) -> PromptPack:
    data = dict(pack_dict)
    data["scenes"] = [
        {
            "start_sec": 0,
            "end_sec": scene_sec,
            "narration": "Primeira cena de teste.",
            "visual_direction": "Mapa de teste.",
            "broll_prompts": ["mapa de teste"],
        },
        {
            "start_sec": scene_sec,
            "end_sec": scene_sec * 2,
            "narration": "Segunda cena de teste.",
            "visual_direction": "Gráfico de teste.",
            "broll_prompts": ["gráfico de teste"],
        },
    ]
    data["chapters"] = [
        {"time": "00:00", "title": "Introdução", "start_sec": 0},
        {"time": f"00:0{scene_sec}", "title": "Desenvolvimento", "start_sec": scene_sec},
    ]
    data["duration_min"] = 1
    return PromptPack.from_dict(data)


def _manifest(pack: PromptPack) -> dict:
    board = build_storyboard(pack)
    motion_map = build_motion_map(pack, board)
    motion_map.approved = True
    sfx_plan = build_sfx_plan(pack, motion_map=motion_map, sfx_dir="/tmp/inexistente-sfx")
    return build_render_manifest(pack, board, motion_map=motion_map, sfx_plan=sfx_plan)


def _make_base_assets(assets_dir: Path, scenes: int = 2, narr_sec: float = 1.5) -> None:
    assets_dir.mkdir(parents=True, exist_ok=True)
    for i in range(1, scenes + 1):
        _ffmpeg(
            "-f", "lavfi", "-i", "color=c=0x2B4C7E:s=1280x720:d=1",
            "-frames:v", "1", str(assets_dir / f"cena{i:02d}.png"),
        )
        _ffmpeg(
            "-f", "lavfi", "-i", f"sine=frequency=440:duration={narr_sec}",
            "-c:a", "libmp3lame", str(assets_dir / f"narracao-cena{i:02d}.mp3"),
        )


def _measure_max_volume_db(media_path: Path, start_sec: float, duration_sec: float) -> float:
    proc = subprocess.run(
        [
            "ffmpeg", "-ss", f"{start_sec:.2f}", "-t", f"{duration_sec:.2f}",
            "-i", str(media_path), "-vn", "-af", "volumedetect", "-f", "null", "-",
        ],
        capture_output=True, text=True, check=True,
    )
    match = re.search(r"max_volume:\s*(-?[\d.]+|-inf)\s*dB", proc.stderr or "")
    assert match, f"volumedetect não retornou max_volume:\n{proc.stderr}"
    val = match.group(1)
    return -120.0 if val == "-inf" else float(val)


def test_resolve_music_path_prioridades_e_fallback(tmp_path):
    assets = tmp_path / "assets"
    assets.mkdir()
    assert _resolve_music_path({}, str(assets)) is None

    wav = assets / "musica.wav"
    wav.write_bytes(b"wav")
    assert _resolve_music_path({"music": {"file": None}}, str(assets)) == str(wav)

    mp3 = assets / "musica.mp3"
    mp3.write_bytes(b"mp3")
    assert _resolve_music_path({"music": {"file": None}}, str(assets)) == str(mp3)

    rel = assets / "trilhas" / "tema.mp3"
    rel.parent.mkdir()
    rel.write_bytes(b"rel")
    assert _resolve_music_path({"music": {"file": "trilhas/tema.mp3"}}, str(assets)) == str(rel)

    ext = tmp_path / "externa.mp3"
    ext.write_bytes(b"ext")
    assert _resolve_music_path({"music": {"file": str(ext)}}, str(assets)) == str(ext)

    # Referência ausente no disco cai para musica.mp3 na raiz de assets_dir
    assert _resolve_music_path({"music": {"file": "inexistente.mp3"}}, str(assets)) == str(mp3)


def test_render_com_musica_mp3_no_assets_dir(tmp_path, pack_dict):
    pack = _short_pack(pack_dict, scene_sec=2)
    manifest = _manifest(pack)
    assets = tmp_path / "assets"
    _make_base_assets(assets, narr_sec=1.5)
    # Trilha mais curta (1s) para validar também o -stream_loop -1
    _ffmpeg(
        "-f", "lavfi", "-i", "sine=frequency=220:duration=1.0",
        "-c:a", "libmp3lame", str(assets / "musica.mp3"),
    )

    out_dir = tmp_path / "final"
    report = run_muse_render(manifest, str(assets), str(out_dir), approve=True, project_root=str(ROOT))
    assert report["validation"]["valid"] is True, report["validation"]["errors"]
    assert report["rendered"] is True
    assert report["render"]["music_mixed"] is True
    assert report["render"]["music_file"] == "musica.mp3"
    probe = probe_file(report["output_file"])
    assert probe["duration_sec"] > 0
    assert probe["duration_sec"] == pytest.approx(4.0, abs=0.5)


def test_render_com_musica_externa_via_manifest(tmp_path, pack_dict):
    pack = _short_pack(pack_dict, scene_sec=2)
    manifest = _manifest(pack)
    assets = tmp_path / "assets"
    _make_base_assets(assets, narr_sec=1.5)

    ext_dir = tmp_path / "trilhas_externas"
    ext_dir.mkdir()
    ext_music = ext_dir / "trilha_externa.wav"
    _ffmpeg("-f", "lavfi", "-i", "sine=frequency=196:duration=1.5", str(ext_music))
    manifest["music"] = {"file": str(ext_music)}

    out_dir = tmp_path / "final"
    report = run_muse_render(manifest, str(assets), str(out_dir), approve=True, project_root=str(ROOT))
    assert report["validation"]["valid"] is True, report["validation"]["errors"]
    assert report["rendered"] is True
    assert report["render"]["music_mixed"] is True
    assert report["render"]["music_file"] == "trilha_externa.wav"
    probe = probe_file(report["output_file"])
    assert probe["duration_sec"] > 0
    assert probe["duration_sec"] == pytest.approx(4.0, abs=0.5)


def test_v20_descarta_audio_nativo_do_clipe_de_video(tmp_path, pack_dict):
    """V20: clipe cena01.mp4 com áudio nativo (440Hz/880Hz) é mutado; só narração entra."""
    pack = _short_pack(pack_dict, scene_sec=3)
    manifest = _manifest(pack)
    assets = tmp_path / "assets"
    _make_base_assets(assets, narr_sec=2.0)

    # Cena 1 com áudio nativo contínuo (440Hz + 880Hz) ao longo de todos os 3.0s
    _ffmpeg(
        "-f", "lavfi", "-i", "testsrc=duration=3.0:size=1280x720:rate=30",
        "-f", "lavfi", "-i", "aevalsrc=0.5*sin(2*PI*440*t)+0.5*sin(2*PI*880*t):d=3.0",
        "-c:v", "libx264", "-pix_fmt", "yuv420p", "-c:a", "aac",
        str(assets / "cena01.mp4"),
    )
    # Narração da cena 1: 1.5s de tom (440Hz) seguido de 1.5s de silêncio
    _ffmpeg(
        "-f", "lavfi", "-i", "sine=frequency=440:duration=1.5",
        "-f", "lavfi", "-i", "anullsrc=r=44100:cl=mono:d=1.5",
        "-filter_complex", "[0:a][1:a]concat=n=2:v=0:a=1[a]",
        "-map", "[a]", "-c:a", "libmp3lame",
        str(assets / "narracao-cena01.mp3"),
    )

    out_dir = tmp_path / "final"
    report = run_muse_render(manifest, str(assets), str(out_dir), approve=True, project_root=str(ROOT))
    assert report["validation"]["valid"] is True, report["validation"]["errors"]
    assert report["rendered"] is True
    assert report["validation"]["scenes"][0]["visual_kind"] == "video"
    assert report["render"]["music_mixed"] is False
    assert report["render"]["music_file"] is None

    final_mp4 = Path(report["output_file"])
    assert probe_file(str(final_mp4))["duration_sec"] == pytest.approx(6.0, abs=0.5)

    # Trecho com narração ativa (0.2s–1.2s) tem sinal audível;
    # trecho sem narração (2.0s–2.8s), onde o clipe ainda tocava 440Hz/880Hz, fica mudo.
    narr_db = _measure_max_volume_db(final_mp4, 0.2, 1.0)
    clip_only_window_db = _measure_max_volume_db(final_mp4, 2.0, 0.8)
    assert narr_db > -25.0
    assert clip_only_window_db < -50.0
