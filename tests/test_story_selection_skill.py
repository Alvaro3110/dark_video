"""Testes de seleção de história e skill de transcrições (v0.1.2)."""

import json

import pytest

from dark_video_generator.stages.story_selection import (
    load_candidates_table,
    score_candidates,
    select_story,
)
from dark_video_generator.stages.transcript_skill import (
    TranscriptSkill,
    distil_skill,
    validate_script_against_skill,
)


def _videos():
    from dark_video_generator.stages.story_selection import CandidateVideo

    return [
        CandidateVideo(title="Vídeo A", views=100_000, days_ago=10),
        CandidateVideo(title="Vídeo B", views=50_000, days_ago=5),
        CandidateVideo(title="Vídeo C", views=30_000, days_ago=30),
    ]


def test_views_por_dia_vence_nao_views_totais():
    ranked = score_candidates(_videos())
    assert ranked[0].candidate.title == "Vídeo A"  # 10.000/dia, igual a B; desempate por ordem estável
    assert ranked[0].score == pytest.approx(1.0)
    assert ranked[-1].candidate.title == "Vídeo C"


def test_selecao_exige_3_videos():
    from dark_video_generator.stages.story_selection import CandidateVideo

    with pytest.raises(ValueError, match="ao menos 3"):
        score_candidates([CandidateVideo(title="Só um", views=100, days_ago=1)])


def test_tabela_invalida_sem_views_rejeitada(tmp_path):
    path = tmp_path / "tabela.json"
    path.write_text(json.dumps({"channel": "X", "videos": [
        {"title": "A", "views": 10, "days_ago": 1},
        {"title": "B", "views": 20, "days_ago": 2},
        {"title": "C", "views": "muitas", "days_ago": 3},
    ]}), encoding="utf-8")
    with pytest.raises(ValueError, match="views precisa ser inteiro"):
        load_candidates_table(str(path))


def test_select_story_traz_motivo_com_evidencia():
    _, rationale = select_story(_videos())
    assert "views/dia" in rationale


def _observations():
    return [
        {"hook_type": "pessoa-contra-sistema", "hook_keywords": ["contra", "aposta"],
         "tone": "sóbrio", "avg_sentence_words": 12, "beat_spacing_sec": 60,
         "banned_phrases": ["você não vai acreditar"], "do": ["citar fonte"], "dont": ["sensacionalismo"]}
        for _ in range(6)
    ]


def test_distil_exige_6_transcricoes():
    with pytest.raises(ValueError, match="6 observações"):
        distil_skill("canal X", _observations()[:3])


def test_skill_valida_roteiro_dentro_do_padrao():
    skill = distil_skill("canal X", _observations())
    narration = (
        "Um brasileiro contra uma moeda, apostando contra o sistema inteiro. "
        "A aposta era vender baht que o fundo não tinha, esperando recomprar depois. "
        "Mas o sistema resistiu por semanas, porém as reservas do governo acabaram. "
        "Imagine o câmbio fixo como uma trava que ninguém consegue segurar para sempre. "
        "Contraponto: a acusação era séria, mas os fundamentos já estavam fracos antes. "
        "Por outro lado, o veredito acadêmico diz que o especulador apenas acelera a crise."
    )
    assert validate_script_against_skill(narration, skill) == []


def test_skill_reprova_frase_banida_e_hook_fora_do_padrao():
    skill = distil_skill("canal X", _observations())
    violations = validate_script_against_skill("Você não vai acreditar no que aconteceu hoje.", skill)
    assert any("banida" in v for v in violations)
    assert any("hook" in v for v in violations)
