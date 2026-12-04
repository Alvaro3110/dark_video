"""Fixtures compartilhadas dos testes."""

from __future__ import annotations

import json
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
SRC = ROOT / "src"
if str(SRC) not in sys.path:
    sys.path.insert(0, str(SRC))

import pytest  # noqa: E402

from dark_video_generator.models import PromptPack  # noqa: E402


def make_pack_dict(**overrides) -> dict:
    """Prompt pack v2.0 pequeno e válido (2 cenas, 2 min)."""
    pack = {
        "version": "2.0",
        "engine": "dark-script-engine",
        "title": "Vídeo de teste",
        "video_type": "long",
        "duration_min": 2,
        "aspect": "16:9",
        "story_arc": "pessoa-contra-sistema",
        "narration": "Primeira cena de teste. Segunda cena de teste.",
        "hook": "Hook de teste.",
        "chapters": [
            {"time": "00:00", "title": "Introdução", "start_sec": 0},
            {"time": "01:00", "title": "Desenvolvimento", "start_sec": 60},
        ],
        "bibliography": [
            {"id": "s1", "author": "Autor Acadêmico", "date": "2020",
             "reference": "Artigo de teste (Revista)", "tier": "academic"},
            {"id": "s2", "author": "Órgão Oficial", "date": "2021",
             "reference": "Relatório oficial de teste", "tier": "official"},
        ],
        "visual_direction": {
            "assets": "licensed only — domínio público ou originais",
            "note": "Nunca reutilizar clipes de TV ou de terceiros (Y09).",
        },
        "scenes": [
            {"start_sec": 0, "end_sec": 60, "narration": "Primeira cena de teste.",
             "visual_direction": "Mapa de teste.", "broll_prompts": ["mapa de teste"]},
            {"start_sec": 60, "end_sec": 120, "narration": "Segunda cena de teste.",
             "visual_direction": "Gráfico de teste.", "broll_prompts": ["gráfico de teste"]},
        ],
        "ai_disclosure": True,
        "disclosure_text": "Este vídeo usa narração e imagens geradas com apoio de IA, revisadas por um humano.",
        "sources": [
            {"id": "s1", "author": "Autor Acadêmico", "date": "2020", "reference": "Artigo de teste"},
        ],
        "compliance": {"overall_passed": True, "variation_score": 0.8},
    }
    pack.update(overrides)
    return pack


@pytest.fixture
def pack_dict() -> dict:
    return make_pack_dict()


@pytest.fixture
def pack(pack_dict) -> PromptPack:
    return PromptPack.from_dict(pack_dict)


@pytest.fixture
def pack_path(tmp_path, pack_dict) -> Path:
    path = tmp_path / "prompt-pack.json"
    path.write_text(json.dumps(pack_dict, ensure_ascii=False), encoding="utf-8")
    return path
