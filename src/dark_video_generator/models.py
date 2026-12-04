"""Modelos centrais: prompt pack v2.0/v2.1 (entrada) e pacote de publicação (saída).

O prompt pack v2.0/v2.1 é o contrato definido em
``dark-script-engine/specs/API_CONTRACT.md``. Nada aqui inventa campos:
todo campo vem do pack ou é derivado dele de forma determinística.
v2.1 (v0.3.0 do motor) adiciona `data_cards` e `chart_prompts`;
v2.0 continua aceito (retrocompatível).
"""

from __future__ import annotations

from dataclasses import dataclass, field


VALID_TIERS = ("academic", "official", "book", "press", "other")
VALID_VIDEO_TYPES = ("long", "shorts", "documentary")
VALID_STYLES = ("documentary-illustrated", "news-explainer", "motion-graphics-heavy", "minimal-text")


@dataclass
class Chapter:
    time: str
    title: str
    start_sec: float

    @classmethod
    def from_dict(cls, data: dict) -> "Chapter":
        return cls(
            time=str(data.get("time", "")),
            title=str(data.get("title", "")),
            start_sec=float(data.get("start_sec", 0)),
        )


@dataclass
class BibliographyEntry:
    id: str
    author: str
    date: str
    reference: str
    tier: str

    @classmethod
    def from_dict(cls, data: dict) -> "BibliographyEntry":
        return cls(
            id=str(data.get("id", "")),
            author=str(data.get("author", "")),
            date=str(data.get("date", "")),
            reference=str(data.get("reference", "")),
            tier=str(data.get("tier", "other")),
        )


@dataclass
class GraphicTrigger:
    """Uma palavra da narração que dispara um motion graphic (v0.1.2)."""

    trigger_word: str
    graphic_name: str
    description: str = ""
    at_sec: float = 0.0


@dataclass
class BrollCheck:
    """Verificação humana de um clipe de B-roll no timestamp (V15)."""

    scene_index: int
    broll_index: int
    prompt: str
    timestamp_sec: float
    on_screen: str = ""
    source: str = ""
    matches_narration: bool = False
    verified: bool = False


@dataclass
class Scene:
    start_sec: float
    end_sec: float
    narration: str
    visual_direction: str = ""
    broll_prompts: list[str] = field(default_factory=list)

    @property
    def duration_sec(self) -> float:
        return self.end_sec - self.start_sec

    @classmethod
    def from_dict(cls, data: dict) -> "Scene":
        return cls(
            start_sec=float(data.get("start_sec", 0)),
            end_sec=float(data.get("end_sec", 0)),
            narration=str(data.get("narration", "")),
            visual_direction=str(data.get("visual_direction", "")),
            broll_prompts=list(data.get("broll_prompts", [])),
        )


@dataclass
class PromptPack:
    """Prompt pack v2.0/v2.1, na íntegra, como recebido do dark-script-engine."""

    version: str
    engine: str
    title: str
    video_type: str
    duration_min: int
    aspect: str
    story_arc: str
    narration: str
    hook: str
    chapters: list[Chapter]
    bibliography: list[BibliographyEntry]
    visual_direction: dict
    scenes: list[Scene]
    ai_disclosure: bool
    disclosure_text: str
    sources: list[dict]
    compliance: dict
    style: str = "documentary-illustrated"  # preset de estilo (v0.1.2); v2.0 não o traz
    data_cards: list[dict] = field(default_factory=list)  # v2.1 (motor v0.3.0)
    chart_prompts: list[str] = field(default_factory=list)  # v2.1 (motor v0.3.0)

    @classmethod
    def from_dict(cls, data: dict) -> "PromptPack":
        return cls(
            version=str(data.get("version", "")),
            engine=str(data.get("engine", "")),
            title=str(data.get("title", "")),
            video_type=str(data.get("video_type", "")),
            duration_min=int(round(float(data.get("duration_min", 0)))),
            aspect=str(data.get("aspect", "")),
            story_arc=str(data.get("story_arc", "")),
            narration=str(data.get("narration", "")),
            hook=str(data.get("hook", "")),
            chapters=[Chapter.from_dict(c) for c in data.get("chapters", [])],
            bibliography=[BibliographyEntry.from_dict(b) for b in data.get("bibliography", [])],
            visual_direction=dict(data.get("visual_direction", {})),
            scenes=[Scene.from_dict(s) for s in data.get("scenes", [])],
            ai_disclosure=bool(data.get("ai_disclosure", False)),
            disclosure_text=str(data.get("disclosure_text", "")),
            sources=list(data.get("sources", [])),
            compliance=dict(data.get("compliance", {})),
            style=str(data.get("style", "documentary-illustrated") or "documentary-illustrated"),
            data_cards=list(data.get("data_cards", []) or []),
            chart_prompts=list(data.get("chart_prompts", []) or []),
        )

    @property
    def total_seconds(self) -> float:
        """Duração total coberta pelas cenas (fim da última cena)."""
        if not self.scenes:
            return 0.0
        return max(s.end_sec for s in self.scenes)

    @property
    def total_chars(self) -> int:
        return len(self.narration)


@dataclass
class StoryboardScene:
    """Um plano visual por cena: o que aparece na tela, por quanto tempo."""

    scene_index: int
    start_sec: float
    end_sec: float
    visual_type: str  # illustration|map|timeline|graph|text-on-screen|licensed-photo|code-animation
    image_prompt: str
    license_note: str
    duration_sec: float
    transition: str
    narration_excerpt: str
    graphic_triggers: list[GraphicTrigger] = field(default_factory=list)
    code_animation_file: str = ""  # só quando visual_type == "code-animation"
    data_card_id: str = ""  # v2.1: id do data card que esta cena anima


@dataclass
class NarrationChunk:
    """Um pedaço de narração pronto para uma chamada ElevenLabs."""

    index: int
    scene_index: int
    text: str
    char_count: int
    estimated_sec: float
    start_sec: float
    voice_id: str
    model_id: str

    @property
    def word_count(self) -> int:
        return len(self.text.split())


@dataclass
class CostEstimate:
    provider: str
    model_id: str
    total_chars: int
    estimated_minutes: float
    rate_per_1000_chars_usd: float
    cost_usd: float
    verified_at: str
    note: str


@dataclass
class StageResult:
    stage: str
    status: str  # "plano", "ok", "bloqueado", "erro"
    detail: str = ""
    estimated_cost_usd: float = 0.0


@dataclass
class PipelineResult:
    pack: PromptPack
    stages: list[StageResult] = field(default_factory=list)
    provider_name: str = ""
    estimated_cost_usd: float = 0.0
    dry_run: bool = True
    blocked: bool = False
    artifacts: dict[str, str] = field(default_factory=dict)
    budget_usd: float = 0.0  # v0.1.3 (V17)
    budget_exceeded: bool = False  # v0.1.3 (V17)

    @property
    def stage_order(self) -> list[str]:
        return [s.stage for s in self.stages]

    @property
    def video_rendered(self) -> bool:
        """Sempre False em dry-run: nenhum vídeo é renderizado sem aprovação."""
        return False
