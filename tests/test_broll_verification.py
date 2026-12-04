"""Testes de verificação de B-roll — guardrail V15 (v0.1.2)."""

from dark_video_generator.stages.broll import (
    build_broll_checks,
    mark_broll_verified,
    validate_broll_checks,
)
from dark_video_generator.stages.storyboard import build_storyboard


def test_broll_sem_verificacao_falha(pack):
    storyboard = build_storyboard(pack)
    checks = build_broll_checks(pack, storyboard)
    assert checks, "o pack de teste tem B-roll e precisa gerar checks"
    assert validate_broll_checks(checks) != []


def test_broll_verificado_passa(pack):
    storyboard = build_storyboard(pack)
    checks = build_broll_checks(pack, storyboard)
    verified = [
        mark_broll_verified(c, on_screen="Mapa da Tailândia na tela", source="Wikimedia Commons", matches_narration=True)
        for c in checks
    ]
    assert validate_broll_checks(verified) == []


def test_broll_verificado_sem_fonte_falha(pack):
    storyboard = build_storyboard(pack)
    checks = build_broll_checks(pack, storyboard)
    verified = [
        mark_broll_verified(c, on_screen="Mapa na tela", source="", matches_narration=True)
        for c in checks
    ]
    assert validate_broll_checks(verified) != []


def test_broll_verificado_que_nao_combina_falha(pack):
    storyboard = build_storyboard(pack)
    checks = build_broll_checks(pack, storyboard)
    verified = [
        mark_broll_verified(c, on_screen="Outra coisa na tela", source="Wikimedia Commons", matches_narration=False)
        for c in checks
    ]
    assert validate_broll_checks(verified) != []


def test_build_cria_um_check_por_prompt(pack):
    storyboard = build_storyboard(pack)
    checks = build_broll_checks(pack, storyboard)
    total_prompts = sum(len(s.broll_prompts) for s in pack.scenes)
    assert len(checks) == total_prompts
    assert all(not c.verified for c in checks)
