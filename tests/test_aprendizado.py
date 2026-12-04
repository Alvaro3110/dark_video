"""Testes do caderno de aprendizado (v0.2.0, specs/APRENDIZADO.md)."""

from __future__ import annotations

import pytest

from dark_video_generator.stages.aprendizado import (
    add_correction,
    load_notebook,
    new_notebook,
    notebook_to_markdown,
    parse_notebook,
    promote_correction,
    save_notebook,
)

NOTEBOOK_MD = """# Aprendizado — canal Isabela

## Regras ativas
- [R1] Narração de abertura sempre termina com pergunta ao espectador.
  (promovida em 2026-12-04, da correção C2)
- [R2] O cabritinho só aparece na cena 4, nunca antes.

## Correções
### C1 — 2026-12-04 — cena 4
- O que estava errado: a legenda do cabritinho aparecia sobre a imagem do cavalo.
- O que mudou: narração re-gravada em 6 segmentos de 10 s, um por clipe.
- Status: promovida (R2)

### C2 — 2026-12-04 — cena 1
- O que estava errado: abertura sem gancho.
- O que mudou: abertura reescrita terminando com pergunta.
- Status: registrada
"""


def test_parse_le_regras_e_correcoes():
    notebook = parse_notebook(NOTEBOOK_MD)
    assert notebook.channel == "canal Isabela"
    assert [r.rule_id for r in notebook.rules] == ["R1", "R2"]
    assert notebook.rules[0].origin == "promovida em 2026-12-04, da correção C2"
    assert len(notebook.corrections) == 2
    assert notebook.corrections[0].scene == 4
    assert notebook.corrections[0].status == "promovida (R2)"
    assert notebook.corrections[1].status == "registrada"


def test_regras_ativas_listadas_e_pendentes_separadas():
    notebook = parse_notebook(NOTEBOOK_MD)
    assert len(notebook.active_rules()) == 2
    assert [c.correction_id for c in notebook.pending_corrections()] == ["C2"]


def test_adicionar_correcao_gera_id_sequencial():
    notebook = parse_notebook(NOTEBOOK_MD)
    correction = add_correction(notebook, scene=2, wrong="corte seco", changed="fade suave", when="2026-12-04")
    assert correction.correction_id == "C3"
    assert correction.status == "registrada"
    assert len(notebook.corrections) == 3


def test_promover_cria_regra_e_marca_a_correcao():
    notebook = parse_notebook(NOTEBOOK_MD)
    rule = promote_correction(notebook, "C2", "Toda abertura termina com pergunta.", when="2026-12-04")
    assert rule.rule_id == "R3"
    assert "da correção C2" in rule.origin
    target = next(c for c in notebook.corrections if c.correction_id == "C2")
    assert target.status == "promovida (R3)"


def test_promover_correcao_inexistente_e_erro():
    notebook = new_notebook("canal")
    with pytest.raises(ValueError, match="não encontrada"):
        promote_correction(notebook, "C99", "Regra qualquer.")


def test_promover_com_regra_vazia_e_erro():
    notebook = parse_notebook(NOTEBOOK_MD)
    with pytest.raises(ValueError, match="não pode ser vazio"):
        promote_correction(notebook, "C2", "   ")


def test_salvar_e_reler_preserva_o_caderno(tmp_path):
    notebook = parse_notebook(NOTEBOOK_MD)
    add_correction(notebook, scene=3, wrong="x", changed="y", when="2026-12-04")
    path = save_notebook(notebook, str(tmp_path / "aprendizado.md"))
    reloaded = load_notebook(path)
    assert len(reloaded.rules) == 2
    assert len(reloaded.corrections) == 3
    assert "C3" in notebook_to_markdown(reloaded)


def test_arquivo_inexistente_e_caderno_vazio(tmp_path):
    notebook = load_notebook(str(tmp_path / "nao-existe.md"))
    assert notebook.rules == []
    assert notebook.corrections == []
