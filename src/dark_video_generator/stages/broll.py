"""Verificação de B-roll (V15).

Lição do vídeo "Antigravity 2.0 EDIT my Entire YouTube Video"
(AndyNoCode, 2026-12-04): confira o que está na tela em cada
timestamp do B-roll antes de usar o clipe. Regra (V15): nenhum
clipe entra na montagem sem verificação registrada — o que está
na tela naquele segundo, se combina com a narração e qual a
fonte/licença. A verificação é humana e registrada aqui; o código
só garante que nenhum item sem verificação passa.
"""

from __future__ import annotations

from dark_video_generator.models import BrollCheck, PromptPack, StoryboardScene


def build_broll_checks(pack: PromptPack, storyboard: list[StoryboardScene]) -> list[BrollCheck]:
    """Um BrollCheck por prompt de B-roll, todos começando como não verificados."""
    checks: list[BrollCheck] = []
    for item in storyboard:
        scene = pack.scenes[item.scene_index]
        for i, prompt in enumerate(scene.broll_prompts):
            checks.append(
                BrollCheck(
                    scene_index=item.scene_index,
                    broll_index=i,
                    prompt=prompt,
                    timestamp_sec=round(item.start_sec + i * 5.0, 1),
                    on_screen="",
                    source="",
                    matches_narration=False,
                    verified=False,
                )
            )
    return checks


def validate_broll_checks(checks: list[BrollCheck]) -> list[str]:
    """Erros de verificação; lista vazia = todos os clipes verificados (V15)."""
    errors = []
    for check in checks:
        label = f"B-roll cena {check.scene_index + 1} item {check.broll_index + 1} ('{check.prompt}')"
        if not check.verified:
            errors.append(f"{label}: não verificado no timestamp {check.timestamp_sec}s (V15)")
        if not check.on_screen.strip():
            errors.append(f"{label}: falta descrever o que está na tela")
        if not check.source.strip():
            errors.append(f"{label}: falta fonte/licença")
        if check.verified and not check.matches_narration:
            errors.append(f"{label}: verificado mas não combina com a narração")
    return errors


def mark_broll_verified(check: BrollCheck, on_screen: str, source: str, matches_narration: bool) -> BrollCheck:
    """Registra a verificação humana de um clipe (novo objeto, sem mutação)."""
    return BrollCheck(
        scene_index=check.scene_index,
        broll_index=check.broll_index,
        prompt=check.prompt,
        timestamp_sec=check.timestamp_sec,
        on_screen=on_screen,
        source=source,
        matches_narration=matches_narration,
        verified=True,
    )
