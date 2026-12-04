"""Estágio — motion map: o que aparece, quando, ritmo, densidade, câmera.

Passo 4 do fluxo de Lucas Leite ("o passo mais importante"): planejar
tudo antes de animar. O mapa é um artefato próprio (``motion-map.md`` +
``motion-map.json``) com gate de aprovação humana antes de renderizar
(ver ``specs/MOTION_MAP.md``). Reaproveita os gatilhos de
``motion_graphics.py`` (máx. 2 por cena) e deriva o movimento de câmera
do tipo visual da cena.
"""

from __future__ import annotations

import json
from dataclasses import dataclass, field

from dark_video_generator.models import PromptPack, StoryboardScene
from dark_video_generator.stages.motion_graphics import MAX_TRIGGERS_PER_SCENE

NL = chr(10)

VALID_DENSITIES = ("pouca", "media", "alta")
VALID_KINDS = ("graphic", "camera", "text", "transition")

# Presets de texto cinético (v0.3.0 — conceito 7 do estudo @hollyfield.ia).
# O CSS é o que o hyperframes/muse-render aplica no overlay de texto.
KINETIC_PRESETS = {
    "pop-palavra": {
        "css": ".kinetic{animation:pop .3s ease-out}@keyframes pop{0%{transform:scale(1)}50%{transform:scale(1.25)}100%{transform:scale(1)}}",
        "description": "cada palavra 'pula' (escala 1,0 → 1,25 → 1,0) ao ser dita, em sincronia com o SRT por palavra",
    },
    "destaque": {
        "css": ".kinetic{background:#facc15;color:#0f172a;font-weight:700;padding:0 .2em}",
        "description": "a palavra-chave ganha fundo amarelo + negrito por 1,5 s",
    },
    "slide-in": {
        "css": ".kinetic{animation:slidein .4s ease-out}@keyframes slidein{from{transform:translateX(-40px);opacity:0}to{transform:translateX(0);opacity:1}}",
        "description": "o texto entra deslizando da esquerda (0,4 s) e sai em fade",
    },
}


def list_kinetic_presets() -> list[str]:
    """Nomes dos presets de texto cinético disponíveis."""
    return sorted(KINETIC_PRESETS)


def kinetic_preset_event(preset: str, text: str, at_sec: float, duration_sec: float = 2.0) -> MotionEvent:
    """Evento de texto cinético: o texto na tela com o preset de animação."""
    if preset not in KINETIC_PRESETS:
        raise ValueError(f"preset cinético desconhecido: '{preset}' (válidos: {', '.join(sorted(KINETIC_PRESETS))})")
    info = KINETIC_PRESETS[preset]
    return MotionEvent(
        at_sec=at_sec,
        kind="text",
        description=f"[cinético: {preset}] {text} — {info['description']} · CSS: {info['css']}",
        duration_sec=duration_sec,
    )

# tipo visual da cena -> movimento de câmera padrão do mapa
CAMERA_BY_VISUAL = {
    "map": "zoom-in lento no mapa",
    "timeline": "pan lateral lento",
    "graph": "zoom de ênfase no gráfico",
    "text-on-screen": "zoom-in lento",
    "licensed-photo": "zoom-in lento (Ken Burns)",
    "code-animation": "zoom-in lento",
    "illustration": "zoom-in lento (Ken Burns)",
}


@dataclass
class MotionEvent:
    """Um evento do mapa: o que aparece, quando, por quanto tempo."""

    at_sec: float
    kind: str  # graphic|camera|text|transition
    description: str
    trigger_word: str = ""
    duration_sec: float = 3.0


@dataclass
class MotionScene:
    scene_index: int
    start_sec: float
    end_sec: float
    density: str
    rhythm: str
    events: list[MotionEvent] = field(default_factory=list)


@dataclass
class MotionMap:
    video_title: str
    density: str
    scenes: list[MotionScene] = field(default_factory=list)
    approved: bool = False
    approved_at: str | None = None


def _max_graphics(density: str) -> int:
    if density == "pouca":
        return 1
    if density == "alta":
        return 3
    return MAX_TRIGGERS_PER_SCENE


def build_motion_map(
    pack: PromptPack,
    storyboard: list[StoryboardScene],
    density: str = "media",
    kinetic_preset: str | None = None,
) -> MotionMap:
    """Constrói o mapa a partir do pack + storyboard (sempre não aprovado).

    ``kinetic_preset`` (opcional) aplica um preset de texto cinético
    aos eventos de texto das cenas ``text-on-screen`` (ver §6 da spec).
    """
    if density not in VALID_DENSITIES:
        raise ValueError(f"densidade inválida: '{density}' (válidas: {', '.join(VALID_DENSITIES)})")
    if kinetic_preset is not None and kinetic_preset not in KINETIC_PRESETS:
        raise ValueError(f"preset cinético desconhecido: '{kinetic_preset}' (válidos: {', '.join(sorted(KINETIC_PRESETS))})")
    rhythm = f"calma, ~150 palavras/min"
    scenes: list[MotionScene] = []
    for item in storyboard:
        scene = pack.scenes[item.scene_index]
        events: list[MotionEvent] = []
        for trigger in item.graphic_triggers[: _max_graphics(density)]:
            events.append(
                MotionEvent(
                    at_sec=trigger.at_sec,
                    kind="graphic",
                    description=f"{trigger.graphic_name}: {trigger.description}",
                    trigger_word=trigger.trigger_word,
                    duration_sec=3.0,
                )
            )
        camera = CAMERA_BY_VISUAL.get(item.visual_type, "zoom-in lento (Ken Burns)")
        camera_at = events[0].at_sec if events else item.start_sec
        events.append(
            MotionEvent(
                at_sec=camera_at,
                kind="camera",
                description=camera,
                duration_sec=max(item.duration_sec, 1.0),
            )
        )
        if item.visual_type == "text-on-screen":
            if kinetic_preset is not None:
                events.append(kinetic_preset_event(
                    kinetic_preset,
                    f"Texto na tela: {scene.narration[:60].strip()}",
                    item.start_sec + 1.0,
                    2.0,
                ))
            else:
                events.append(
                    MotionEvent(
                        at_sec=item.start_sec + 1.0,
                        kind="text",
                        description=f"Texto na tela: {scene.narration[:60].strip()}",
                        duration_sec=4.0,
                    )
                )
        events.append(
            MotionEvent(
                at_sec=item.start_sec,
                kind="transition",
                description=f"Transição de entrada: {item.transition}",
                duration_sec=0.7,
            )
        )
        events.sort(key=lambda e: (e.at_sec, e.kind))
        scenes.append(
            MotionScene(
                scene_index=item.scene_index,
                start_sec=item.start_sec,
                end_sec=item.end_sec,
                density=density,
                rhythm=rhythm,
                events=events,
            )
        )
    return MotionMap(video_title=pack.title, density=density, scenes=scenes)


def validate_motion_map(motion_map: MotionMap, pack: PromptPack) -> list[str]:
    """Valida o mapa; lista vazia = válido (ver specs/MOTION_MAP.md §4)."""
    errors: list[str] = []
    if motion_map.density not in VALID_DENSITIES:
        errors.append(f"densidade inválida: '{motion_map.density}'")
    narrations = {i: s.narration.lower() for i, s in enumerate(pack.scenes)}
    for scene in motion_map.scenes:
        graphics = 0
        kinetic_texts = 0
        has_camera = False
        last_at = -1.0
        for event in scene.events:
            if event.kind not in VALID_KINDS:
                errors.append(f"cena {scene.scene_index + 1}: kind inválido '{event.kind}'")
            if not (scene.start_sec <= event.at_sec < scene.end_sec):
                errors.append(
                    f"cena {scene.scene_index + 1}: evento '{event.description}' "
                    f"aos {event.at_sec:.1f}s fora da cena "
                    f"({scene.start_sec:.0f}s–{scene.end_sec:.0f}s)"
                )
            if event.at_sec < last_at:
                errors.append(f"cena {scene.scene_index + 1}: eventos fora de ordem temporal")
            last_at = max(last_at, event.at_sec)
            if event.kind == "graphic":
                graphics += 1
                if event.trigger_word and event.trigger_word.lower() not in narrations.get(scene.scene_index, ""):
                    errors.append(
                        f"cena {scene.scene_index + 1}: gatilho '{event.trigger_word}' "
                        f"não ocorre na narração"
                    )
            if event.kind == "camera":
                has_camera = True
            if event.kind == "text" and event.description.startswith("[cinético:"):
                kinetic_texts += 1
        if kinetic_texts > 1:
            errors.append(
                f"cena {scene.scene_index + 1}: {kinetic_texts} textos cinéticos "
                "(máx. 1 por cena — cinético é tempero, não legenda)"
            )
        if graphics > _max_graphics(scene.density):
            errors.append(
                f"cena {scene.scene_index + 1}: {graphics} gráficos, "
                f"acima do máximo {_max_graphics(scene.density)} (densidade {scene.density})"
            )
        if not has_camera:
            errors.append(f"cena {scene.scene_index + 1}: sem movimento de câmera no mapa")
    return errors


def motion_map_to_dict(motion_map: MotionMap) -> dict:
    """Serialização JSON do mapa (o que o manifest embute)."""
    return {
        "video_title": motion_map.video_title,
        "density": motion_map.density,
        "approved": motion_map.approved,
        "approved_at": motion_map.approved_at,
        "scenes": [
            {
                "scene_index": s.scene_index,
                "start_sec": s.start_sec,
                "end_sec": s.end_sec,
                "density": s.density,
                "rhythm": s.rhythm,
                "events": [
                    {
                        "at_sec": e.at_sec,
                        "kind": e.kind,
                        "description": e.description,
                        "trigger_word": e.trigger_word,
                        "duration_sec": e.duration_sec,
                    }
                    for e in s.events
                ],
            }
            for s in motion_map.scenes
        ],
    }


def motion_map_from_dict(data: dict) -> MotionMap:
    """Reconstrói o mapa a partir do JSON (para aprovar e revalidar)."""
    scenes = []
    for item in data.get("scenes", []):
        scenes.append(
            MotionScene(
                scene_index=int(item.get("scene_index", 0)),
                start_sec=float(item.get("start_sec", 0)),
                end_sec=float(item.get("end_sec", 0)),
                density=str(item.get("density", "media")),
                rhythm=str(item.get("rhythm", "")),
                events=[
                    MotionEvent(
                        at_sec=float(e.get("at_sec", 0)),
                        kind=str(e.get("kind", "")),
                        description=str(e.get("description", "")),
                        trigger_word=str(e.get("trigger_word", "")),
                        duration_sec=float(e.get("duration_sec", 3.0)),
                    )
                    for e in item.get("events", [])
                ],
            )
        )
    return MotionMap(
        video_title=str(data.get("video_title", "")),
        density=str(data.get("density", "media")),
        scenes=scenes,
        approved=bool(data.get("approved", False)),
        approved_at=data.get("approved_at"),
    )


def motion_map_to_markdown(motion_map: MotionMap) -> str:
    """Mapa legível: por cena, o que aparece, quando, ritmo, densidade, câmera."""
    lines = [
        f"# Motion map — {motion_map.video_title}",
        "",
        f"- Densidade: {motion_map.density} (pouca|media|alta)",
        f"- Aprovado: {'sim' + (f' em {motion_map.approved_at}' if motion_map.approved_at else '') if motion_map.approved else 'NÃO — aprovar antes de renderizar (motion-map --approve)'}",
        "",
        "Plano (dry-run): nenhuma animação foi produzida a partir deste mapa.",
        "",
    ]
    for scene in motion_map.scenes:
        lines.append(
            f"## Cena {scene.scene_index + 1} — {scene.start_sec:.0f}s–{scene.end_sec:.0f}s "
            f"(densidade {scene.density}, ritmo {scene.rhythm})"
        )
        lines.append("")
        for event in scene.events:
            trigger = f" (gatilho: '{event.trigger_word}')" if event.trigger_word else ""
            lines.append(
                f"- {event.at_sec:.1f}s · **{event.kind}** · {event.description}{trigger} · {event.duration_sec:.0f}s"
            )
        lines.append("")
    return NL.join(lines)


def motion_map_to_json(motion_map: MotionMap) -> str:
    return json.dumps(motion_map_to_dict(motion_map), indent=2, ensure_ascii=False)
