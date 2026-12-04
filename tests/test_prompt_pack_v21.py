"""Testes do prompt pack v2.1 (motor v0.3.0) — data cards e chart prompts."""

import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "src"))

from dark_video_generator.models import PromptPack  # noqa: E402
from dark_video_generator.stages.ingest import validate_pack  # noqa: E402
from dark_video_generator.stages.storyboard import build_storyboard, storyboard_to_markdown  # noqa: E402
from tests.conftest import make_pack_dict  # noqa: E402


def _v21_pack_dict(**overrides):
    pack = make_pack_dict(version="2.1")
    # Cena de dados (seção "Os números" do motor) + 2 data cards.
    pack["scenes"] = [
        {"start_sec": 0, "end_sec": 60, "narration": "Primeira cena de teste.",
         "visual_direction": "Mapa de teste.", "broll_prompts": ["mapa de teste"]},
        {"start_sec": 60, "end_sec": 120,
         "narration": "Dados: Caracteres de narração: de 4.528 caracteres para 10.000 caracteres.",
         "visual_direction": "Gráficos dos data cards na tela.",
         "broll_prompts": ["gráfico de barras"]},
    ]
    pack["narration"] = "Primeira cena de teste. Dados: Caracteres de narração."
    pack["data_cards"] = [
        {"id": "chars", "label": "Caracteres de narração", "value": 10000.0,
         "baseline": 4528.0, "unit": "caracteres", "source": "s1",
         "change_abs": 5472.0, "change_pp": 5472.0, "change_pct": 120.8,
         "chart_type": "bar", "chart_prompt": "Gráfico de barras: 'Caracteres de narração'",
         "is_hypothesis": False},
        {"id": "cost", "label": "Custo estimado da narração", "value": 0.8,
         "baseline": 0.36, "unit": "US$", "source": "s1",
         "change_abs": 0.44, "change_pp": 0.44, "change_pct": 122.2,
         "chart_type": "bar", "chart_prompt": "Gráfico de barras: 'Custo estimado da narração'",
         "is_hypothesis": False},
    ]
    pack["chart_prompts"] = [c["chart_prompt"] for c in pack["data_cards"]]
    pack.update(overrides)
    return pack


def test_ingest_accepts_v21_and_v20():
    assert validate_pack(PromptPack.from_dict(_v21_pack_dict())) == []
    assert validate_pack(PromptPack.from_dict(make_pack_dict(version="2.0"))) == []
    assert validate_pack(PromptPack.from_dict(make_pack_dict(version="2.2"))) != []


def test_storyboard_turns_data_scene_into_code_animation():
    pack = PromptPack.from_dict(_v21_pack_dict())
    board = build_storyboard(pack)
    assert len(board) == 2
    data_scene = board[1]
    assert data_scene.visual_type == "code-animation"
    assert data_scene.code_animation_file == "animacao-cena-02.html"
    assert data_scene.data_card_id == "chars"
    assert "Gráfico de barras" in data_scene.image_prompt


def test_storyboard_markdown_lists_data_cards():
    pack = PromptPack.from_dict(_v21_pack_dict())
    md = storyboard_to_markdown(pack, build_storyboard(pack))
    assert "## Gráficos (data cards" in md
    assert "10.000" in md or "10000" in md
    assert "fato verificado" in md


def test_v20_pack_has_no_chart_scenes():
    pack = PromptPack.from_dict(make_pack_dict(version="2.0"))
    board = build_storyboard(pack)
    assert all(s.visual_type != "code-animation" or not s.data_card_id for s in board)
    assert "## Gráficos" not in storyboard_to_markdown(pack, board)
