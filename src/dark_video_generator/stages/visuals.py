"""Estágio 4 — visuais: plano de imagens e B-roll com licença registrada.

Cada visual registra licença e fonte. Nada aqui produz imagem ou vídeo:
o estágio produz o manifesto que os provedores (stubs) vão executar
quando configurados. Regra anti-spam: nada de imagem de IA genérica e
repetitiva em vários vídeos (V03).
"""

from __future__ import annotations

from dark_video_generator.models import PromptPack, StoryboardScene
from dark_video_generator.providers.image import ImageProvider
from dark_video_generator.stages.broll import build_broll_checks
from dark_video_generator.stages.code_visuals import code_animation_manifest_entry

NL = chr(10)


def plan_visuals(pack: PromptPack, storyboard: list[StoryboardScene]) -> list[dict]:
    """Manifesto de visuais: um item por cena do storyboard."""
    provider = ImageProvider()
    broll_checks = build_broll_checks(pack, storyboard)
    manifest: list[dict] = []
    for item in storyboard:
        scene = pack.scenes[item.scene_index]
        entry: dict = {
            'scene_index': item.scene_index,
            'start_sec': item.start_sec,
            'end_sec': item.end_sec,
            'visual_type': item.visual_type,
            'image_prompt': item.image_prompt,
            'broll_prompts': list(scene.broll_prompts),
            'license': item.license_note,
            'source': 'Wikimedia Commons (domínio público) ou original do canal',
            'status': 'dry-run',
            'broll_checks': [
                {
                    'prompt': c.prompt,
                    'timestamp_sec': c.timestamp_sec,
                    'verified': c.verified,
                    'on_screen': c.on_screen,
                    'source': c.source,
                }
                for c in broll_checks
                if c.scene_index == item.scene_index
            ],
        }
        if item.visual_type == 'code-animation':
            entry['code_animation'] = code_animation_manifest_entry(
                item.scene_index, 'timeline-sweep', item.code_animation_file
            )
        manifest.append(entry)
    return manifest


def visuals_plan_markdown(manifest: list[dict]) -> str:
    """Manifesto de visuais legível."""
    lines = ['# Plano de visuais', '', 'Plano (dry-run): nenhum visual foi produzido.', '']
    for item in manifest:
        lines.append(
            f"## Cena {item['scene_index'] + 1} — {item['start_sec']:.0f}s–{item['end_sec']:.0f}s · {item['visual_type']}"
        )
        lines.append('')
        lines.append(f"- **Prompt de imagem:** {item['image_prompt']}")
        lines.append(f"- **B-roll planejado:** {'; '.join(item['broll_prompts']) or 'nenhum'}")
        lines.append("- **Verificação de B-roll (V15):** todo clipe precisa ser verificado no timestamp antes de entrar na montagem — ver `broll_checks` do manifesto (ainda não verificado em dry-run).")
        if item.get('code_animation'):
            entry = item['code_animation']
            lines.append(f"- **Animação por código (V16):** {entry['file']} — padrão {entry['pattern']}, HTML autocontido e offline.")
        lines.append(f"- **Licença/fonte:** {item['license']}")
        lines.append('')
    return NL.join(lines)
