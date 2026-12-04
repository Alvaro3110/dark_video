"""Testes de visuais por código — HTML autocontido (V16, v0.1.2)."""

import pytest

from dark_video_generator.stages.code_visuals import (
    PATTERNS,
    build_code_animation,
    code_animation_manifest_entry,
    is_self_contained,
)


def test_tres_padroes_geram_html_autocontido():
    for pattern in PATTERNS:
        html = build_code_animation(pattern, "Teste", {"label": "baht", "start": 0, "end": 100})
        assert "<!DOCTYPE html>" in html
        assert is_self_contained(html)


def test_html_nao_referencia_asset_externo():
    html = build_code_animation("number-counter", "Teste", {"label": "baht", "start": 0, "end": 50})
    lowered = html.lower()
    for token in ("http://", "https://", "<script src", "<link", "<img", "url(", "@import"):
        assert token not in lowered


def test_padrao_desconhecido_rejeitado():
    with pytest.raises(ValueError, match="padrão de animação desconhecido"):
        build_code_animation("holograma-3d", "Teste")


def test_manifesto_de_animacao_por_codigo():
    entry = code_animation_manifest_entry(3, "timeline-sweep", "animacao-cena-04.html")
    assert entry["visual_type"] == "code-animation"
    assert entry["pattern"] == "timeline-sweep"
    assert entry["file"] == "animacao-cena-04.html"
    assert "sem asset externo" in entry["license"]
