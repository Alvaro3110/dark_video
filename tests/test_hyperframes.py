"""Testes do HyperFrames — HTML autocontido vira MP4 (v0.3.0)."""

from __future__ import annotations

from pathlib import Path

import pytest

from dark_video_generator.stages.hyperframes import (
    find_chromium,
    find_node,
    find_playwright_core,
    hyperframes_plan,
    hyperframes_plan_to_markdown,
    render_html_to_mp4,
)

ROOT = Path(__file__).resolve().parents[1]

TINY_HTML = """<!DOCTYPE html><html><head><meta charset="utf-8"><style>
html,body{margin:0;height:100%;background:#0f172a}
#box{position:absolute;width:120px;height:120px;background:#facc15;left:0;top:40px}
</style></head><body><div id="box"></div><script>
function renderFrame(t){document.getElementById('box').style.left=(t*60)+'px';}
function loop(){const t=(window.HF_TIME!==undefined)?window.HF_TIME:performance.now()/1000;renderFrame(t);requestAnimationFrame(loop);}
loop();window.__HF_READY__=true;</script></body></html>
"""

NON_SELF_CONTAINED = """<!DOCTYPE html><html><head>
<script src="https://cdn.exemplo.com/lib.js"></script>
</head><body>oi</body></html>
"""


def _capture_available() -> bool:
    return bool(find_node() and find_playwright_core() and find_chromium())


def test_plano_valida_limites():
    plan = hyperframes_plan("/tmp/cena.html", duration_sec=5, fps=10, width=1280, height=720)
    assert plan["frames"] == 50
    assert plan["cost_usd"] == 0.0
    assert "nenhum frame foi capturado" in hyperframes_plan_to_markdown(plan)
    with pytest.raises(ValueError, match="duração inválida"):
        hyperframes_plan("/tmp/cena.html", duration_sec=0)
    with pytest.raises(ValueError, match="fps inválido"):
        hyperframes_plan("/tmp/cena.html", fps=60)
    with pytest.raises(ValueError, match="resolução inválida"):
        hyperframes_plan("/tmp/cena.html", width=4000)


def test_html_nao_autocontido_e_recusado(tmp_path):
    html = tmp_path / "externo.html"
    html.write_text(NON_SELF_CONTAINED, encoding="utf-8")
    with pytest.raises(ValueError, match="não autocontido"):
        render_html_to_mp4(str(html), str(tmp_path / "out.mp4"))


def test_html_inexistente_e_file_not_found(tmp_path):
    with pytest.raises(FileNotFoundError):
        render_html_to_mp4(str(tmp_path / "nao-existe.html"), str(tmp_path / "out.mp4"))


@pytest.mark.skipif(not _capture_available(), reason="Chromium/playwright-core ausentes")
def test_captura_real_de_html_tiny(tmp_path):
    html = tmp_path / "cena.html"
    html.write_text(TINY_HTML, encoding="utf-8")
    report = render_html_to_mp4(
        str(html), str(tmp_path / "cena.mp4"),
        duration_sec=1.0, fps=2, width=320, height=180,
        frames_dir=str(tmp_path / "frames"),
    )
    assert report["ok"] is True
    assert report["frames_captured"] == 2
    assert Path(report["output"]).exists()
    assert report["measured_sec"] == pytest.approx(1.0, abs=0.3)
    assert len(list((tmp_path / "frames").glob("frame-*.png"))) == 2


@pytest.mark.skipif(not _capture_available(), reason="Chromium/playwright-core ausentes")
def test_template_threejs_renderiza(tmp_path):
    template = ROOT / "templates" / "threejs-scene.html"
    assert template.exists()
    report = render_html_to_mp4(
        str(template), str(tmp_path / "threejs.mp4"),
        duration_sec=1.0, fps=2, width=640, height=360,
    )
    assert report["ok"] is True
    assert Path(report["output"]).exists()
    assert report["measured_sec"] == pytest.approx(1.0, abs=0.3)
