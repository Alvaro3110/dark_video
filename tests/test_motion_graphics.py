"""Testes de motion graphics por gatilho (v0.1.2)."""

from dark_video_generator.models import GraphicTrigger
from dark_video_generator.stages.motion_graphics import (
    detect_graphic_triggers,
    validate_graphic_triggers,
)


def test_detect_encontra_2_de_julho_na_cena_5(pack):
    scene = pack.scenes[1]
    triggers = detect_graphic_triggers("Em 2 de julho de 1997 a moeda caiu.", 60, 60)
    assert any(t.trigger_word == "2 de julho" and t.graphic_name == "timeline-highlight" for t in triggers)
    assert all(scene.start_sec <= t.at_sec <= scene.end_sec + 60 for t in triggers)


def test_trigger_precisa_existir_na_narracao():
    bad = [GraphicTrigger(trigger_word="baht", graphic_name="number-counter", at_sec=10)]
    assert validate_graphic_triggers(bad, "Narração sem a palavra-chave.") != []
    good = [GraphicTrigger(trigger_word="baht", graphic_name="number-counter", at_sec=10)]
    assert validate_graphic_triggers(good, "A aposta era vender baht.") == []


def test_no_maximo_2_gatilhos_por_cena():
    narration = "Tailândia, baht, câmbio fixo, crises gêmeas, 2 de julho de 1997, contágio."
    triggers = detect_graphic_triggers(narration, 0, 120)
    assert len(triggers) <= 2


def test_gatilho_sem_nome_de_grafico_falha():
    bad = [GraphicTrigger(trigger_word="baht", graphic_name="", at_sec=5)]
    assert validate_graphic_triggers(bad, "vender baht") != []
