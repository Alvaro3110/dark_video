"""Testes de presets de estilo (v0.1.2)."""

import os

import pytest

from dark_video_generator.config import load_styles_config, validate_style_name

ROOT = os.path.join(os.path.dirname(os.path.abspath(__file__)), "..")


def test_quatro_presets_carregam():
    styles = load_styles_config(os.path.join(ROOT, "config", "styles.yaml"))
    assert set(styles) == {
        "documentary-illustrated",
        "news-explainer",
        "motion-graphics-heavy",
        "minimal-text",
    }


def test_cada_preset_tem_os_campos_obrigatorios():
    styles = load_styles_config(os.path.join(ROOT, "config", "styles.yaml"))
    for name, preset in styles.items():
        for field in ("palette", "typography", "visual_mix", "music_mood", "narration_pace", "image_prompt_prefix"):
            assert field in preset, f"preset {name} sem {field}"
        assert preset["visual_mix"]["stills"] + preset["visual_mix"]["code-animation"] + preset["visual_mix"]["veo"] == pytest.approx(1.0)


def test_estilo_desconhecido_rejeitado():
    styles = load_styles_config(os.path.join(ROOT, "config", "styles.yaml"))
    with pytest.raises(ValueError, match="estilo desconhecido"):
        validate_style_name("cinema-noir", styles)


def test_estilo_padrao_e_documentary_illustrated():
    styles = load_styles_config(os.path.join(ROOT, "config", "styles.yaml"))
    assert validate_style_name("documentary-illustrated", styles) == "documentary-illustrated"
