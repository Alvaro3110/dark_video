"""Estágio 1 — ingestão e validação do prompt pack v2.0/v2.1.

Portão de conformidade (V01): recusa prompt packs com
``compliance.overall_passed == false`` ou sem divulgação de IA
(``ai_disclosure == false``). O gate Y01–Y16 do dark-script-engine é
herdado: um pack reprovado lá não entra aqui. v2.1 adiciona
``data_cards``/``chart_prompts`` (motor v0.3.0); v2.0 segue aceito.
"""

from __future__ import annotations

import json
import os

from dark_video_generator.models import VALID_TIERS, PromptPack


class PackValidationError(ValueError):
    """Pack inválido ou reprovado; carrega a lista de erros."""

    def __init__(self, errors: list[str]) -> None:
        self.errors = errors
        super().__init__("prompt pack inválido: " + "; ".join(errors))


def load_pack(path: str) -> PromptPack:
    """Lê um prompt-pack.json e devolve o PromptPack (sem validar ainda)."""
    if not os.path.exists(path):
        raise FileNotFoundError(f"prompt pack não encontrado: {path}")
    with open(path, encoding="utf-8") as f:
        data = json.load(f)
    if not isinstance(data, dict):
        raise PackValidationError(["o prompt pack precisa ser um objeto JSON"])
    return PromptPack.from_dict(data)


def validate_pack(pack: PromptPack) -> list[str]:
    """Valida o pack e devolve a lista de erros (vazia = válido)."""
    errors: list[str] = []
    if pack.version not in ("2.0", "2.1"):
        errors.append(f"version precisa ser '2.0' ou '2.1' (recebido: '{pack.version}')")
    if pack.engine != "dark-script-engine":
        errors.append(f"engine precisa ser 'dark-script-engine' (recebido: '{pack.engine}')")
    if not pack.title:
        errors.append("title é obrigatório")
    if pack.video_type not in ("long", "shorts", "documentary"):
        errors.append(f"video_type inválido: '{pack.video_type}'")
    if pack.video_type in ("long", "documentary") and pack.aspect != "16:9":
        errors.append(f"aspect precisa ser '16:9' para long/documentary (recebido: '{pack.aspect}')")
    if pack.video_type == "shorts" and pack.aspect != "9:16":
        errors.append(f"aspect precisa ser '9:16' para shorts (recebido: '{pack.aspect}')")
    if not pack.compliance.get("overall_passed"):
        errors.append("compliance.overall_passed precisa ser true (pack reprovado no motor de roteiro — V01)")
    if not pack.ai_disclosure:
        errors.append("ai_disclosure precisa ser true (divulgação de IA obrigatória — V06)")
    if not pack.disclosure_text.strip():
        errors.append("disclosure_text é obrigatório quando ai_disclosure é true")
    if "[fonte:" in pack.narration:
        errors.append("narration não pode conter marcadores [fonte: ...] (eles ficam no Markdown do roteiro)")
    if not pack.hook.strip():
        errors.append("hook é obrigatório")
    if not pack.scenes:
        errors.append("scenes é obrigatório e não pode estar vazio")
    if pack.scenes:
        errors.extend(_validate_scenes(pack))
    if pack.chapters:
        errors.extend(_validate_chapters(pack))
    else:
        errors.append("chapters é obrigatório (um capítulo a cada ~60 s)")
    errors.extend(_validate_bibliography(pack))
    return errors


def _validate_scenes(pack: PromptPack) -> list[str]:
    errors: list[str] = []
    expected_start = 0.0
    for i, scene in enumerate(pack.scenes):
        if scene.end_sec <= scene.start_sec:
            errors.append(f"cena {i}: end_sec ({scene.end_sec}) precisa ser maior que start_sec ({scene.start_sec})")
        if abs(scene.start_sec - expected_start) > 0.01:
            errors.append(
                f"cena {i}: começa em {scene.start_sec}s, mas a cena anterior termina em "
                f"{expected_start}s (lacuna ou sobreposição)"
            )
        if "[fonte:" in scene.narration:
            errors.append(f"cena {i}: narration não pode conter marcadores [fonte: ...]")
        if not scene.narration.strip():
            errors.append(f"cena {i}: narration vazia")
        expected_start = scene.end_sec
    total = pack.total_seconds
    declared = pack.duration_min * 60
    if declared < total:
        errors.append(
            f"duration_min ({pack.duration_min} min = {declared}s) é menor que a duração "
            f"coberta pelas cenas ({total}s)"
        )
    if declared - total >= 60:
        errors.append(
            f"duration_min ({pack.duration_min} min) diverge mais de 60 s da duração "
            f"coberta pelas cenas ({total}s)"
        )
    return errors


def _validate_chapters(pack: PromptPack) -> list[str]:
    errors: list[str] = []
    starts = [c.start_sec for c in pack.chapters]
    if starts[0] != 0:
        errors.append("o primeiro capítulo precisa começar em 0 s")
    if starts != sorted(starts):
        errors.append("chapters precisam estar em ordem crescente de start_sec")
    for chapter in pack.chapters:
        if not chapter.title.strip():
            errors.append(f"capítulo em {chapter.start_sec}s sem título")
        if chapter.start_sec > pack.total_seconds:
            errors.append(f"capítulo '{chapter.title}' começa após o fim do vídeo")
    return errors


def _validate_bibliography(pack: PromptPack) -> list[str]:
    errors: list[str] = []
    if not pack.bibliography:
        errors.append("bibliography é obrigatória (Y14)")
        return errors
    for entry in pack.bibliography:
        if entry.tier not in VALID_TIERS:
            errors.append(f"fonte {entry.id}: tier inválido '{entry.tier}'")
        if not entry.reference.strip():
            errors.append(f"fonte {entry.id}: reference vazia")
    tiers = {entry.tier for entry in pack.bibliography}
    if pack.video_type in ("long", "documentary") and not (tiers & {"academic", "official"}):
        errors.append("vídeo longo/documentário exige ao menos 1 fonte academic ou official (Y14)")
    return errors


def validate_or_raise(pack: PromptPack) -> None:
    """Valida e levanta PackValidationError com todos os erros, se houver."""
    errors = validate_pack(pack)
    if errors:
        raise PackValidationError(errors)
