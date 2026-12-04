"""Estágio 2 — storyboard: um plano visual por cena/capítulo.

Cada cena do prompt pack vira um plano visual com tipo, prompt de imagem,
nota de licença, duração e transição. Nada aqui produz imagem: o plano é
o insumo dos provedores de imagem/vídeo (estágio 4).
"""

from __future__ import annotations

from dark_video_generator.models import PromptPack, StoryboardScene
from dark_video_generator.stages.motion_graphics import detect_graphic_triggers

LICENSE_NOTE = (
    'Licenciado apenas: domínio público (ex.: Wikimedia Commons) ou '
    'original do canal. Nunca reutilizar clipes de TV ou de terceiros (Y09/V03).'
)

VISUAL_TYPES = ('illustration', 'map', 'timeline', 'graph', 'text-on-screen', 'licensed-photo', 'code-animation')
NL = chr(10)


def classify_visual_type(visual_direction: str, broll_prompts: list[str]) -> str:
    """Classifica o tipo visual pela direção da cena (regra determinística)."""
    text = f'{visual_direction} {" ".join(broll_prompts)}'.lower()
    if 'animação por código' in text or 'code-animation' in text or 'animacao por codigo' in text:
        return 'code-animation'
    if 'mapa' in text:
        return 'map'
    if 'linha do tempo' in text or 'cronologia' in text or 'timeline' in text:
        return 'timeline'
    if 'gráfico' in text or 'grafico' in text or 'dados' in text:
        return 'graph'
    if 'citação' in text or 'citacao' in text or 'texto na tela' in text or 'data' in text:
        return 'text-on-screen'
    if 'foto' in text or 'retrato' in text or 'arquivo' in text or 'wikimedia' in text:
        return 'licensed-photo'
    if 'animação' in text or 'animacao' in text:
        return 'code-animation'
    return 'illustration'


def build_image_prompt(scene_narration: str, visual_direction: str, title: str, style_prefix: str = "") -> str:
    """Prompt de imagem em pt-BR, derivado da direção visual da cena."""
    direction = (visual_direction or '').strip()
    prefix = (style_prefix or '').strip()
    prompt = (
        f'{prefix} {title}. ' if prefix else f'Documentário educativo, estilo sóbrio e cinematográfico, 16:9. {title}. '
    )
    prompt += f'Contexto da cena: {scene_narration[:160].strip()}'
    if direction:
        prompt += f' Direção visual: {direction}.'
    prompt += " Sem texto inventado, sem marca d'água, sem rosto de celebridade."
    return prompt


def build_storyboard(pack: PromptPack, style_prefix: str = "") -> list[StoryboardScene]:
    """Um StoryboardScene por cena do pack, na ordem das cenas.

    v2.1 (motor v0.3.0): quando o pack traz `data_cards`, a cena com a
    seção "Os números" vira `code-animation` (reusa o caminho V16) e
    anima os gráficos dos cards, com fonte na tela.
    """
    scenes: list[StoryboardScene] = []
    for i, scene in enumerate(pack.scenes):
        visual_type = classify_visual_type(scene.visual_direction, scene.broll_prompts)
        transition = 'fade' if i > 0 else 'fade-in'
        scenes.append(
            StoryboardScene(
                scene_index=i,
                start_sec=scene.start_sec,
                end_sec=scene.end_sec,
                visual_type=visual_type,
                image_prompt=build_image_prompt(scene.narration, scene.visual_direction, pack.title, style_prefix),
                license_note=LICENSE_NOTE,
                duration_sec=scene.duration_sec,
                transition=transition,
                narration_excerpt=scene.narration[:200].strip(),
                graphic_triggers=detect_graphic_triggers(scene.narration, scene.start_sec, scene.duration_sec),
                code_animation_file=f'animacao-cena-{i + 1:02d}.html' if visual_type == 'code-animation' else '',
            )
        )
    _attach_chart_scenes(pack, scenes)
    return scenes


def _attach_chart_scenes(pack: PromptPack, scenes: list[StoryboardScene]) -> None:
    """Liga os data cards (v2.1) à cena "Os números" como code-animation."""
    if not pack.data_cards:
        return
    target = None
    for item in scenes:
        if "Dados:" in item.narration_excerpt or "Os números" in item.narration_excerpt:
            target = item
            break
    if target is None:
        # Pack v2.1 sem cena de dados (pack feito à mão): os prompts ficam
        # listados no Markdown do storyboard, sem cena inventada.
        return
    target.visual_type = "code-animation"
    target.code_animation_file = f"animacao-cena-{target.scene_index + 1:02d}.html"
    target.data_card_id = str(pack.data_cards[0].get("id", ""))
    prompts = [str(c.get("chart_prompt", "")) for c in pack.data_cards if c.get("chart_prompt")]
    target.image_prompt = (
        "Code-animation (V16, HTML autocontido): gráficos dos data cards, "
        "um por card, com fonte na tela. " + " | ".join(prompts)
    )


def storyboard_to_markdown(pack: PromptPack, storyboard: list[StoryboardScene]) -> str:
    """Renderiza o storyboard como Markdown legível (plano, não produção)."""
    lines = [
        f'# Storyboard — {pack.title}',
        '',
        f'Vídeo: {pack.video_type} · {pack.aspect} · {pack.duration_min} min · arco {pack.story_arc}',
        '',
        'Plano de storyboard (dry-run): nenhum visual foi produzido.',
        '',
    ]
    for item in storyboard:
        lines.append(f'## Cena {item.scene_index + 1} — {item.start_sec:.0f}s–{item.end_sec:.0f}s ({item.duration_sec:.0f}s)')
        lines.append('')
        lines.append(f'- **Tipo visual:** {item.visual_type}')
        if item.code_animation_file:
            lines.append(f'- **Animação por código:** {item.code_animation_file} (HTML autocontido, offline — V16)')
        lines.append(f'- **Transição:** {item.transition}')
        lines.append(f'- **Prompt de imagem:** {item.image_prompt}')
        lines.append(f'- **Licença:** {item.license_note}')
        if item.graphic_triggers:
            lines.append('- **Motion graphics (gatilhos):**')
            for trigger in item.graphic_triggers:
                lines.append(
                    f"  - '{trigger.trigger_word}' aos {trigger.at_sec:.0f}s → {trigger.graphic_name}: {trigger.description}"
                )
        lines.append(f'- **Narração (trecho):** {item.narration_excerpt}')
        lines.append('')
    if pack.data_cards:
        lines.append('## Gráficos (data cards — prompt pack v2.1)')
        lines.append('')
        lines.append('Cada card vira uma cena de gráfico (code-animation, V16) com fonte na tela.')
        lines.append('')
        for card in pack.data_cards:
            lines.append(
                f"- [{card.get('id', '')}] {card.get('label', '')}: {card.get('value', '')} "
                f"{card.get('unit', '')} (baseline {card.get('baseline', '—')}; "
                f"variação {card.get('change_abs', '—')} ({card.get('change_pct', '—')}%) — "
                f"{'hipótese' if card.get('is_hypothesis') else 'fato verificado'}; "
                f"fonte: {card.get('source', '')})"
            )
        lines.append('')
    return NL.join(lines)
