"""Estágio — plano de SFX: um som para cada movimento do motion map.

Passo 8 do fluxo de Lucas Leite. Busca primeiro na pasta local de SFX;
o que falta fica pendente (ou com a fonte indicada: YouTube Audio
Library gratuita, ou Epidemic Sound só com assinatura). SFX nunca cobre
a narração: nível −18 dB abaixo da voz. Ver ``specs/SFX.md``.
"""

from __future__ import annotations

import json
import os
from dataclasses import dataclass, field

from dark_video_generator.models import PromptPack, StoryboardScene
from dark_video_generator.stages.motion_map import MotionMap, MotionScene

NL = chr(10)

SFX_LEVEL_DB = -18  # abaixo da voz, sempre; nunca acima de -12 dB
SFX_EXTENSIONS = (".mp3", ".wav", ".ogg")

# movimento do mapa -> chave de SFX (ver specs/SFX.md §2.1)
SFX_BY_KIND: dict[str, str] = {
    "camera": "whoosh-suave",
    "transition": "whoosh-curto",
    "text": "click-suave",
}
SFX_BY_GRAPHIC: dict[str, str] = {
    "number-counter": "pop-suave",
    "timeline-highlight": "pop-suave",
    "map-zoom": "swish",
    "lower-third": "click-suave",
    "split-screen": "swish",
    "source-card": "click-suave",
    "disclaimer-card": "click-suave",
}


@dataclass
class SfxEvent:
    event_id: str
    scene_index: int
    at_sec: float
    kind: str
    sfx_key: str
    file: str | None  # caminho relativo, quando existe na pasta local
    source: str  # local|youtube-audio-library|epidemic-sound|pendente
    level_db: float = SFX_LEVEL_DB
    duration_sec: float = 0.6
    note: str = ""


@dataclass
class SfxPlan:
    video_title: str
    sfx_dir: str
    events: list[SfxEvent] = field(default_factory=list)


def _sfx_key_for(kind: str, description: str) -> str:
    if kind == "graphic":
        for graphic, key in SFX_BY_GRAPHIC.items():
            if graphic in description:
                return key
        return "pop-suave"
    return SFX_BY_KIND.get(kind, "whoosh-suave")


def _find_local_file(sfx_dir: str, sfx_key: str) -> str | None:
    """Procura <sfx_key>.mp3|wav|ogg na pasta local; None quando não existe."""
    if not sfx_dir or not os.path.isdir(sfx_dir):
        return None
    for ext in SFX_EXTENSIONS:
        candidate = os.path.join(sfx_dir, f"{sfx_key}{ext}")
        if os.path.isfile(candidate):
            return candidate
    return None


def build_sfx_plan(
    pack: PromptPack,
    storyboard: list[StoryboardScene] | None = None,
    motion_map: MotionMap | None = None,
    sfx_dir: str = "assets/sfx",
) -> SfxPlan:
    """Um SFX por movimento do mapa (ou do storyboard, sem mapa)."""
    scenes: list[MotionScene] = []
    if motion_map is not None:
        scenes = motion_map.scenes
    elif storyboard is not None:
        from dark_video_generator.stages.motion_map import build_motion_map

        scenes = build_motion_map(pack, storyboard).scenes
    events: list[SfxEvent] = []
    counter = 0
    for scene in scenes:
        for event in scene.events:
            if event.kind not in ("graphic", "camera", "text", "transition"):
                continue
            counter += 1
            key = _sfx_key_for(event.kind, event.description)
            local = _find_local_file(sfx_dir, key)
            events.append(
                SfxEvent(
                    event_id=f"sfx-{counter:02d}",
                    scene_index=scene.scene_index,
                    at_sec=event.at_sec,
                    kind=event.kind,
                    sfx_key=key,
                    file=local,
                    source="local" if local else "pendente",
                    level_db=SFX_LEVEL_DB,
                    duration_sec=0.6 if event.kind != "camera" else 1.0,
                    note=(
                        f"Dispara com: {event.description}. "
                        f"SFX abaixo da voz ({SFX_LEVEL_DB} dB); nunca cobre a narração."
                        + ("" if local else " Arquivo não encontrado na pasta local — entregar ou buscar na fonte indicada.")
                    ),
                )
            )
    return SfxPlan(video_title=pack.title, sfx_dir=sfx_dir, events=events)


def sfx_plan_to_dict(plan: SfxPlan) -> dict:
    return {
        "video_title": plan.video_title,
        "sfx_dir": plan.sfx_dir,
        "events": [
            {
                "event_id": e.event_id,
                "scene_index": e.scene_index,
                "at_sec": e.at_sec,
                "kind": e.kind,
                "sfx_key": e.sfx_key,
                "file": e.file,
                "source": e.source,
                "level_db": e.level_db,
                "duration_sec": e.duration_sec,
                "note": e.note,
            }
            for e in plan.events
        ],
    }


def sfx_plan_to_json(plan: SfxPlan) -> str:
    return json.dumps(sfx_plan_to_dict(plan), indent=2, ensure_ascii=False)


def sfx_plan_to_markdown(plan: SfxPlan) -> str:
    lines = [
        f"# Plano de SFX — {plan.video_title}",
        "",
        f"- Pasta local de SFX: `{plan.sfx_dir}` (primeira busca, sempre)",
        "- Nível: −18 dB abaixo da voz; SFX nunca cobre a narração.",
        "- Fontes: local → YouTube Audio Library (gratuita) → Epidemic Sound (só com assinatura).",
        "",
    ]
    if not plan.events:
        lines.append("Nenhum evento de SFX (mapa sem movimentos).")
        lines.append("")
        return NL.join(lines)
    for event in plan.events:
        status = f"`{event.file}`" if event.file else "pendente — arquivo não entregue"
        lines.append(
            f"- {event.at_sec:.1f}s · cena {event.scene_index + 1} · **{event.sfx_key}** "
            f"({event.kind}, {event.duration_sec:.1f}s, {event.level_db:.0f} dB) · {status}"
        )
    lines.append("")
    return NL.join(lines)
