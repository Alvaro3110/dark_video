"""Estágio — HyperFrames: HTML autocontido vira MP4.

Conceito 1 do estudo @hollyfield.ia. O Chromium headless captura um
frame por instante (a ``fps`` quadros por segundo) e o ffmpeg monta
os frames em vídeo. Nada é baixado em runtime: o navegador é o
``chromium_headless_shell`` de ``~/.cache/ms-playwright/`` e o driver
é o ``playwright-core`` (Node) da validação do Museu Isabela.
Sem navegador ou driver, erro claro — nunca finge renderizar.
Ver ``specs/HYPERFRAMES.md``.
"""

from __future__ import annotations

import glob
import json
import os
import shutil
import subprocess
import tempfile
from pathlib import Path

from dark_video_generator.stages.code_visuals import is_self_contained
from dark_video_generator.stages.word_srt import ffprobe_duration

NL = chr(10)
MAX_DURATION_SEC = 120
MAX_FPS = 30
MAX_WIDTH = 1920
MAX_HEIGHT = 1080

_MUSEUM_PLAYWRIGHT = Path.home() / "workspace" / "museu-isabela" / "validacao" / "node_modules" / "playwright-core"
_CAPTURE_SCRIPT = Path(__file__).resolve().parent.parent / "scripts" / "hyperframes_capture.mjs"


def find_node() -> str | None:
    """Caminho do binário `node`, ou None."""
    return shutil.which("node")


def find_playwright_core() -> str | None:
    """Diretório do playwright-core (Node).

    Ordem: variável ``HYPERFRAMES_PLAYWRIGHT_CORE``; o node_modules da
    validação do Museu Isabela; ``require.resolve`` a partir do cwd.
    """
    env = os.environ.get("HYPERFRAMES_PLAYWRIGHT_CORE", "")
    candidates = [Path(env)] if env else []
    candidates.append(_MUSEUM_PLAYWRIGHT)
    for candidate in candidates:
        if candidate and (candidate / "package.json").exists():
            return str(candidate)
    node = find_node()
    if node:
        result = subprocess.run(
            [node, "-e", "console.log(require.resolve('playwright-core'))"],
            capture_output=True, text=True, timeout=15,
        )
        resolved = (result.stdout or "").strip()
        if result.returncode == 0 and resolved:
            return str(Path(resolved).parent)
    return None


def find_chromium() -> str | None:
    """Executável do chromium headless shell (cache do Playwright)."""
    env = os.environ.get("HYPERFRAMES_CHROMIUM", "")
    if env and os.path.exists(env):
        return env
    pattern = str(Path.home() / ".cache" / "ms-playwright"
                  / "chromium_headless_shell-*" / "chrome-headless-shell-linux64"
                  / "chrome-headless-shell")
    for candidate in sorted(glob.glob(pattern)):
        if os.path.exists(candidate) and os.access(candidate, os.X_OK):
            return candidate
    return None


def hyperframes_plan(html_path: str, duration_sec: float = 5.0, fps: int = 10,
                     width: int = 1280, height: int = 720) -> dict:
    """Plano de captura (dry-run): o que seria capturado, sem capturar nada."""
    _validate_params(duration_sec, fps, width, height)
    return {
        "html": html_path,
        "duration_sec": duration_sec,
        "fps": fps,
        "frames": max(1, round(duration_sec * fps)),
        "width": width,
        "height": height,
        "cost_usd": 0.0,
        "engine": "chromium-headless + ffmpeg (local)",
    }


def _validate_params(duration_sec: float, fps: int, width: int, height: int) -> None:
    if not 0 < duration_sec <= MAX_DURATION_SEC:
        raise ValueError(f"duração inválida: {duration_sec}s (válido: 0–{MAX_DURATION_SEC}s)")
    if not 1 <= fps <= MAX_FPS:
        raise ValueError(f"fps inválido: {fps} (válido: 1–{MAX_FPS})")
    if width <= 0 or width > MAX_WIDTH or height <= 0 or height > MAX_HEIGHT:
        raise ValueError(f"resolução inválida: {width}x{height} (máx. {MAX_WIDTH}x{MAX_HEIGHT})")


def render_html_to_mp4(
    html_path: str,
    out_path: str,
    duration_sec: float = 5.0,
    fps: int = 10,
    width: int = 1280,
    height: int = 720,
    frames_dir: str | None = None,
) -> dict:
    """Renderiza o HTML em MP4 (captura real). Levanta RuntimeError claro se faltar algo.

    Sem ``frames_dir``, os frames vão para um diretório temporário que é
    apagado após a montagem; com ``frames_dir``, os PNGs ficam lá (úteis
    para auditar um instante).
    """
    if not os.path.exists(html_path):
        raise FileNotFoundError(f"HTML não encontrado: {html_path}")
    with open(html_path, encoding="utf-8") as f:
        html = f.read()
    if not is_self_contained(html):
        raise ValueError(
            "HTML não autocontido (V16) — referencia asset externo "
            "(URL, <script src>, <link>, <img>, url( ou @import). "
            "Só HTML offline é renderizado."
        )
    _validate_params(duration_sec, fps, width, height)
    node = find_node()
    if not node:
        raise RuntimeError("node não encontrado — instale o Node.js para capturar os frames (HyperFrames)")
    pw_core = find_playwright_core()
    if not pw_core:
        raise RuntimeError(
            "playwright-core (Node) não encontrado — instale com: "
            "npm install playwright-core (e o Chromium com npx playwright install chromium --with-deps)"
        )
    chromium = find_chromium()
    if not chromium:
        raise RuntimeError(
            "Chromium headless não encontrado em ~/.cache/ms-playwright/ — "
            "instale com: npx playwright install chromium --with-deps"
        )
    if not _CAPTURE_SCRIPT.exists():
        raise RuntimeError(f"script de captura ausente: {_CAPTURE_SCRIPT}")
    # frames_dir explícito nunca é apagado; diretório temporário sempre é.
    tmp = tempfile.TemporaryDirectory() if frames_dir is None else None
    frames_path = frames_dir or tmp.name
    try:
        os.makedirs(frames_path, exist_ok=True)
        result = subprocess.run(
            [node, str(_CAPTURE_SCRIPT),
             "--html", os.path.abspath(html_path),
             "--frames-dir", os.path.abspath(frames_path),
             "--duration", str(duration_sec), "--fps", str(fps),
             "--width", str(width), "--height", str(height),
             "--playwright-core", pw_core, "--chromium", chromium],
            capture_output=True, text=True, timeout=300,
        )
        if result.returncode != 0:
            raise RuntimeError(
                f"captura de frames falhou: {(result.stderr or result.stdout or '').strip()[-400:]}"
            )
        try:
            capture = json.loads((result.stdout or "").strip().splitlines()[-1])
        except (ValueError, IndexError):
            capture = {"frames": 0}
        os.makedirs(os.path.dirname(os.path.abspath(out_path)), exist_ok=True)
        assemble = subprocess.run(
            ["ffmpeg", "-y", "-v", "error", "-framerate", str(fps),
             "-i", os.path.join(os.path.abspath(frames_path), "frame-%04d.png"),
             "-c:v", "libx264", "-pix_fmt", "yuv420p", "-r", str(fps), out_path],
            capture_output=True, text=True, timeout=300,
        )
        if assemble.returncode != 0:
            raise RuntimeError(f"ffmpeg falhou ao montar os frames: {(assemble.stderr or '').strip()[-300:]}")
        measured = ffprobe_duration(out_path)
        return {
            **hyperframes_plan(html_path, duration_sec, fps, width, height),
            "output": out_path,
            "frames_captured": capture.get("frames", 0),
            "frames_dir": os.path.abspath(frames_path) if frames_dir else "",
            "measured_sec": round(measured, 2),
            "ok": True,
        }
    finally:
        if tmp is not None:
            tmp.cleanup()


def hyperframes_plan_to_markdown(plan: dict) -> str:
    lines = [
        "# Plano HyperFrames",
        "",
        f"- HTML: {plan['html']}",
        f"- Duração: {plan['duration_sec']}s · fps: {plan['fps']} · frames: {plan['frames']}",
        f"- Resolução: {plan['width']}x{plan['height']}",
        "- Custo: US$ 0,00 (local — Chromium + ffmpeg)",
        "- Plano (dry-run): nenhum frame foi capturado.",
        "",
    ]
    return NL.join(lines)
