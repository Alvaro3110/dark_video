"""Motion graphics por gatilho de palavra (Neon-style).

Lição do vídeo "Antigravity 2.0 EDIT my Entire YouTube Video"
(AndyNoCode, 2026-12-04): dê ao Neon uma palavra específica da
narração para disparar um motion graphic. Regra deste projeto: o
gatilho precisa ser uma palavra/frase que EXISTE na narração da
cena — gatilho sem ocorrência é erro, nunca "quase".
"""

from __future__ import annotations

from dark_video_generator.models import GraphicTrigger

# palavra/frase (minúsculas) -> (gráfico, descrição do que aparece)
TRIGGER_BANK: dict[str, tuple[str, str]] = {
    "2 de julho": ("timeline-highlight", "Destaque da data na linha do tempo"),
    "1997": ("timeline-highlight", "Ano em destaque na linha do tempo"),
    "câmbio fixo": ("lower-third", "Termo na tela: câmbio fixo"),
    "crises gêmeas": ("split-screen", "Tela dividida: banco × moeda"),
    "tailândia": ("map-zoom", "Zoom no mapa da Tailândia"),
    "contágio": ("map-zoom", "Zoom no mapa do contágio na Ásia"),
    "baht": ("number-counter", "Contador: valor do baht"),
    "banco central": ("lower-third", "Cartão: Banco Central"),
    "corsetti": ("source-card", "Cartão de fonte na tela: Corsetti et al. (2004)"),
    "não é recomendação": ("disclaimer-card", "Cartão de disclaimer educacional na tela"),
}

MAX_TRIGGERS_PER_SCENE = 2


def detect_graphic_triggers(narration: str, start_sec: float, duration_sec: float) -> list[GraphicTrigger]:
    """Detecta gatilhos do banco na narração; no máximo 2 por cena."""
    lowered = narration.lower()
    found: list[GraphicTrigger] = []
    for word, (graphic, description) in TRIGGER_BANK.items():
        idx = lowered.find(word)
        if idx < 0:
            continue
        at_sec = start_sec + (idx / max(1, len(narration))) * duration_sec
        found.append(
            GraphicTrigger(
                trigger_word=word,
                graphic_name=graphic,
                description=description,
                at_sec=round(at_sec, 1),
            )
        )
        if len(found) >= MAX_TRIGGERS_PER_SCENE:
            break
    return found


def validate_graphic_triggers(triggers: list[GraphicTrigger], narration: str) -> list[str]:
    """Cada gatilho precisa ocorrer na narração; lista vazia = válido."""
    lowered = narration.lower()
    errors = []
    for trigger in triggers:
        if trigger.trigger_word.lower() not in lowered:
            errors.append(
                f"gatilho '{trigger.trigger_word}' não ocorre na narração "
                f"(gráfico '{trigger.graphic_name}' sem disparo)"
            )
        if not trigger.graphic_name.strip():
            errors.append(f"gatilho '{trigger.trigger_word}' sem nome de gráfico")
    return errors
