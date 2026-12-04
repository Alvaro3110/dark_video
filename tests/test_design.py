"""Testes do design.md por canal (v0.2.0, specs/STYLES.md § design.md)."""

from __future__ import annotations

import pytest

from dark_video_generator.stages.design import load_design, parse_design, validate_design

DESIGN_MD = """# Design — canal Isabela

## Fontes

- titulo: DejaVu Sans Bold
- corpo: DejaVu Sans

## Cores

- fundo: verde de campo (#3E6B2F)
- destaque: âmbar (#E8A33D)

## Ritmo

- ritmo: calmo, ~140 palavras/min

## Referências

- Fotos originais do passeio a cavalo
- Vídeo cartoon v2

## Prompt de imagem

- prefixo: Ilustração cartoon calorosa de sítio brasileiro, cores quentes.

## Regras

- O cabritinho só aparece na cena 4, nunca antes.
"""


def test_parse_le_fontes_cores_ritmo_e_prefixo():
    design = parse_design(DESIGN_MD)
    assert design.channel == "canal Isabela"
    assert design.fonts["titulo"] == "DejaVu Sans Bold"
    assert design.colors["fundo"] == "verde de campo (#3E6B2F)"
    assert "140 palavras/min" in design.rhythm
    assert design.image_prompt_prefix.startswith("Ilustração cartoon")
    assert len(design.references) == 2
    assert design.rules == ["O cabritinho só aparece na cena 4, nunca antes."]


def test_design_valido_nao_tem_erros():
    assert validate_design(parse_design(DESIGN_MD)) == []


def test_design_sem_fontes_ou_cores_e_invalido():
    assert "Fontes" in "; ".join(validate_design(parse_design("# Design — x\n\n## Cores\n\n- fundo: verde\n")))
    assert "Cores" in "; ".join(validate_design(parse_design("# Design — x\n\n## Fontes\n\n- corpo: Arial\n")))


def test_template_de_exemplo_do_projeto_e_valido():
    from pathlib import Path

    root = Path(__file__).resolve().parents[1]
    design = load_design(str(root / "templates" / "design-exemplo.md"))
    assert validate_design(design) == []
    assert design.image_prompt_prefix
    assert design.colors


def test_arquivo_inexistente_levanta_erro():
    with pytest.raises(FileNotFoundError):
        load_design("/tmp/design-que-nao-existe.md")
