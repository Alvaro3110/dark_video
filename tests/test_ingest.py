"""Testes do estágio 1 — ingestão e validação (V01)."""

from __future__ import annotations

from dark_video_generator.models import PromptPack
from dark_video_generator.stages.ingest import (
    PackValidationError,
    load_pack,
    validate_or_raise,
    validate_pack,
)
from tests.conftest import make_pack_dict


def test_pack_valido_passa(pack):
    assert validate_pack(pack) == []


def test_pack_reprovado_e_recusado(pack_dict):
    pack = PromptPack.from_dict(
        make_pack_dict(compliance={"overall_passed": False, "variation_score": 0.1})
    )
    errors = validate_pack(pack)
    assert any("overall_passed" in e for e in errors)
    assert pack_dict["compliance"]["overall_passed"] is True  # fixture intacta


def test_pack_sem_divulgacao_e_recusado(pack_dict):
    pack = PromptPack.from_dict(make_pack_dict(ai_disclosure=False, disclosure_text=""))
    errors = validate_pack(pack)
    assert any("ai_disclosure" in e for e in errors)


def test_lacuna_entre_cenas_e_recusada(pack_dict):
    data = make_pack_dict()
    data["scenes"][1]["start_sec"] = 70  # lacuna de 10 s após a cena 1 (termina em 60)
    data["scenes"][1]["end_sec"] = 130
    errors = validate_pack(PromptPack.from_dict(data))
    assert any("lacuna" in e for e in errors)


def test_aspect_errado_para_long_e_recusado(pack_dict):
    pack = PromptPack.from_dict(make_pack_dict(aspect="9:16"))
    assert any("16:9" in e for e in validate_pack(pack))


def test_narracao_com_marcador_fonte_e_recusada(pack_dict):
    data = make_pack_dict()
    data["narration"] = "Texto com marcador [fonte: s1] no meio."
    assert any("[fonte:" in e for e in validate_pack(PromptPack.from_dict(data)))


def test_validate_or_raise_levanta_com_erros(pack_dict):
    pack = PromptPack.from_dict(make_pack_dict(version="1.0"))
    try:
        validate_or_raise(pack)
    except PackValidationError as exc:
        assert exc.errors
    else:
        raise AssertionError("validate_or_raise deveria levantar PackValidationError")


def test_load_pack_arquivo_inexistente_levanta(tmp_path):
    try:
        load_pack(str(tmp_path / "nao-existe.json"))
    except FileNotFoundError:
        pass
    else:
        raise AssertionError("load_pack deveria levantar FileNotFoundError")
