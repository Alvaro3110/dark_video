"""Estágio — slide-to-video (v0.1.3).

Entrada: deck .pptx, pasta de imagens (PNG/JPG, um slide por imagem) ou
PDF (uma página por slide, via `pdftoppm` — poppler). Cada slide vira
uma cena: título, bullets, imagem/gráfico do slide; as notas do
apresentador são a narração da cena. Sem notas, a narração é o texto do
slide — nunca se inventa número que não esteja no slide.

Saída: plano (Markdown + JSON) com cenas, duração por slide a partir da
contagem de palavras (~150 palavras/min), Ken Burns nas imagens,
transições, legendas (SRT) e plano ffmpeg com enquadramento seguro
(letterbox/pad — nunca corta o texto do slide, em 16:9 e em 9:16).
"""

from __future__ import annotations

import json
import os
import re
import shutil
import subprocess
import tempfile
from dataclasses import dataclass, field

WORDS_PER_MINUTE = 150
MIN_SCENE_SEC = 3.0
IMAGE_EXTENSIONS = (".png", ".jpg", ".jpeg")

# Enquadramento seguro (nunca corta o texto do slide):
# 16:9 — o slide já é 16:9; 9:16 — escala e preenche com barras (pad).
FRAMING_FILTERS = {
    "16:9": "scale=1920:1080:force_original_aspect_ratio=decrease,"
            "pad=1920:1080:(ow-iw)/2:(oh-ih)/2",
    "9:16": "scale=1080:1920:force_original_aspect_ratio=decrease,"
            "pad=1080:1920:(ow-iw)/2:(oh-ih)/2",
}
OUTPUT_SIZE = {"16:9": (1920, 1080), "9:16": (1080, 1920)}


@dataclass
class Slide:
    index: int  # 1-based
    title: str
    bullets: list[str] = field(default_factory=list)
    notes: str = ""
    image_path: str = ""  # só para pasta de imagens / PDF
    source: str = ""  # pptx | images | pdf


def _clean(text: str) -> str:
    return re.sub(r"\s+", " ", text or "").strip()


def narration_for_slide(slide: Slide) -> str:
    """Narração da cena: notas do apresentador ou texto do slide.

    Nada é inventado: só o que está no slide (título, bullets, notas).
    """
    if slide.notes.strip():
        return _clean(slide.notes)
    parts = [slide.title] + list(slide.bullets)
    return _clean(". ".join(p for p in parts if p.strip()))


def words_to_seconds(word_count: int, wpm: int = WORDS_PER_MINUTE) -> float:
    """Duração da cena a partir das palavras (~150 palavras/min)."""
    return max(MIN_SCENE_SEC, round(word_count / wpm * 60, 1))


def parse_pptx(path: str) -> list[Slide]:
    """Lê um .pptx com python-pptx (dependência em requirements.txt)."""
    try:
        from pptx import Presentation
    except ImportError as exc:
        raise RuntimeError(
            "python-pptx não instalado — instale com: pip install python-pptx "
            "(ou use uma pasta de imagens de slides)"
        ) from exc
    prs = Presentation(path)
    slides: list[Slide] = []
    for i, slide in enumerate(prs.slides, start=1):
        title = ""
        bullets: list[str] = []
        for shape in slide.shapes:
            if not shape.has_text_frame:
                continue
            text = _clean(shape.text_frame.text)
            if not text:
                continue
            if shape.has_table:
                continue
            if shape == slide.shapes.title or (not title and shape.text_frame.paragraphs):
                if not title:
                    title = text.split(". ")[0][:120]
                    continue
            bullets.append(text)
        notes = ""
        if slide.has_notes_slide:
            notes = _clean(slide.notes_slide.notes_text_frame.text)
        slides.append(Slide(index=i, title=title, bullets=bullets, notes=notes, source="pptx"))
    return slides


def parse_images_folder(path: str) -> list[Slide]:
    """Uma imagem por slide (PNG/JPG), em ordem alfabética de arquivo."""
    files = sorted(
        f for f in os.listdir(path)
        if f.lower().endswith(IMAGE_EXTENSIONS)
        and os.path.isfile(os.path.join(path, f))
    )
    if not files:
        raise ValueError(f"nenhuma imagem PNG/JPG em: {path}")
    slides = []
    for i, name in enumerate(files, start=1):
        title = os.path.splitext(name)[0].replace("_", " ").replace("-", " ").strip()
        slides.append(
            Slide(index=i, title=title or f"Slide {i}",
                  image_path=os.path.join(path, name), source="images")
        )
    return slides


def parse_pdf(path: str, workdir: str | None = None) -> list[Slide]:
    """PDF: uma página por slide, renderizada com `pdftoppm` (poppler).

    Fallback documentado: sem poppler instalado, exporte o deck como
    imagens (PNG/JPG) e passe a pasta. Nenhuma página é inventada.
    """
    if shutil.which("pdftoppm") is None:
        raise RuntimeError(
            "pdftoppm não encontrado — instale o poppler-utils ou exporte o "
            "deck como imagens (PNG/JPG) e passe a pasta de slides"
        )
    tmp = workdir or tempfile.mkdtemp(prefix="slides-pdf-")
    prefix = os.path.join(tmp, "slide")
    subprocess.run(
        ["pdftoppm", "-png", "-r", "150", path, prefix],
        check=True, capture_output=True, text=True,
    )
    return parse_images_folder(tmp)


def parse_deck(path: str) -> list[Slide]:
    """Roteia o deck pelo tipo: .pptx, pasta de imagens ou .pdf."""
    if os.path.isdir(path):
        return parse_images_folder(path)
    lower = path.lower()
    if lower.endswith(".pptx"):
        return parse_pptx(path)
    if lower.endswith(".pdf"):
        return parse_pdf(path)
    raise ValueError(
        f"formato de deck não suportado: {path} "
        "(use .pptx, pasta de imagens PNG/JPG ou .pdf)"
    )


@dataclass
class SlideScene:
    slide_index: int
    title: str
    start_sec: float
    end_sec: float
    narration: str
    visual_direction: str
    image_path: str = ""
    transition: str = "fade"

    @property
    def duration_sec(self) -> float:
        return round(self.end_sec - self.start_sec, 1)

    @property
    def word_count(self) -> int:
        return len(self.narration.split())


@dataclass
class SlidePlan:
    title: str
    aspect: str
    scenes: list[SlideScene]
    source: str

    @property
    def total_sec(self) -> float:
        return round(self.scenes[-1].end_sec, 1) if self.scenes else 0.0

    @property
    def total_chars(self) -> int:
        return sum(len(s.narration) for s in self.scenes)

    @property
    def framing_filter(self) -> str:
        return FRAMING_FILTERS[self.aspect]


def build_slide_plan(slides: list[Slide], aspect: str = "16:9", title: str = "") -> SlidePlan:
    """Um slide = uma cena; duração pela contagem de palavras da narração."""
    if aspect not in FRAMING_FILTERS:
        raise ValueError(f"aspect inválido: '{aspect}' (válidos: 16:9, 9:16)")
    if not slides:
        raise ValueError("deck vazio: nenhum slide encontrado")
    scenes: list[SlideScene] = []
    cursor = 0.0
    for slide in slides:
        narration = narration_for_slide(slide)
        duration = words_to_seconds(len(narration.split()))
        visual = (
            f"Slide {slide.index} em tela cheia ({aspect}), Ken Burns suave "
            f"na imagem do slide; título: {slide.title or 'sem título'}."
        )
        if slide.bullets:
            visual += " Bullets aparecem um a um, sincronizados com a narração."
        scenes.append(
            SlideScene(
                slide_index=slide.index,
                title=slide.title,
                start_sec=round(cursor, 1),
                end_sec=round(cursor + duration, 1),
                narration=narration,
                visual_direction=visual,
                image_path=slide.image_path,
                transition="fade" if slide.index > 1 else "fade-in",
            )
        )
        cursor += duration
    return SlidePlan(
        title=title or (slides[0].title if slides else "Vídeo de slides"),
        aspect=aspect,
        scenes=scenes,
        source=slides[0].source,
    )


def _srt_timestamp(seconds: float) -> str:
    ms = int(round(seconds * 1000))
    h, rem = divmod(ms, 3_600_000)
    m, rem = divmod(rem, 60_000)
    s, ms = divmod(rem, 1000)
    return f"{h:02d}:{m:02d}:{s:02d},{ms:03d}"


def slide_plan_to_srt(plan: SlidePlan) -> str:
    """Legendas a partir da narração de cada cena (2 linhas no máximo)."""
    blocks: list[str] = []
    for i, scene in enumerate(plan.scenes, start=1):
        words = scene.narration.split()
        half = max(1, len(words) // 2)
        first, second = " ".join(words[:half]), " ".join(words[half:])
        text = first + ("\n" + second if second else "")
        blocks.append(
            f"{i}\n{_srt_timestamp(scene.start_sec)} --> {_srt_timestamp(scene.end_sec)}\n{text}\n"
        )
    return "\n".join(blocks)


def slide_plan_to_markdown(plan: SlidePlan) -> str:
    lines = [
        f"# Plano slide-to-video — {plan.title}",
        "",
        f"Fonte: {plan.source} · Aspecto: {plan.aspect} · "
        f"Duração total: {plan.total_sec:.0f}s ({plan.total_sec / 60:.1f} min) · "
        f"Cenas: {len(plan.scenes)} (1 por slide) · "
        f"Caracteres de narração: {plan.total_chars}",
        "",
        "Plano (dry-run): nenhum áudio, imagem ou vídeo foi produzido.",
        "Enquadramento: letterbox/pad — o texto do slide nunca é cortado.",
        "",
    ]
    for scene in plan.scenes:
        lines += [
            f"## Slide {scene.slide_index} — {scene.start_sec:.0f}s–{scene.end_sec:.0f}s ({scene.duration_sec:.0f}s)",
            "",
            f"- **Título:** {scene.title}",
            f"- **Narração ({scene.word_count} palavras):** {scene.narration}",
            f"- **Visual:** {scene.visual_direction}",
            f"- **Transição:** {scene.transition} · **Ken Burns:** zoom suave na imagem do slide",
        ]
        if scene.image_path:
            lines.append(f"- **Imagem do slide:** {scene.image_path}")
        lines.append("")
    return "\n".join(lines)


def slide_plan_to_json(plan: SlidePlan) -> str:
    data = {
        "title": plan.title,
        "aspect": plan.aspect,
        "source": plan.source,
        "total_sec": plan.total_sec,
        "total_chars": plan.total_chars,
        "framing_filter": plan.framing_filter,
        "scenes": [
            {
                "slide_index": s.slide_index,
                "title": s.title,
                "start_sec": s.start_sec,
                "end_sec": s.end_sec,
                "duration_sec": s.duration_sec,
                "narration": s.narration,
                "visual_direction": s.visual_direction,
                "image_path": s.image_path,
                "transition": s.transition,
            }
            for s in plan.scenes
        ],
    }
    return json.dumps(data, indent=2, ensure_ascii=False)


def slide_plan_to_ffmpeg(plan: SlidePlan, out_video: str = "video-slides.mp4") -> str:
    """Plano ffmpeg: slide em tela cheia (pad, sem corte) + Ken Burns + legendas.

    O script é um plano: os arquivos de imagem/narração precisam existir
    (slides exportados + áudios ElevenLabs por cena). FontSize 12 nas
    legendas — lição do vídeo do consórcio (34 renderizava gigante).
    """
    width, height = OUTPUT_SIZE[plan.aspect]
    lines = [
        "#!/bin/bash",
        "# Plano ffmpeg — slide-to-video (dry-run: revise antes de rodar).",
        f"# Aspecto {plan.aspect} ({width}x{height}) — pad, nunca corta o texto do slide.",
        "# Requisitos: imagens dos slides + áudios de narração por cena + legendas.srt.",
        "set -euo pipefail",
        "",
    ]
    for scene in plan.scenes:
        img = scene.image_path or f"slide-{scene.slide_index:02d}.png"
        lines.append(
            f"# Slide {scene.slide_index} ({scene.duration_sec:.0f}s): Ken Burns suave + pad {plan.aspect}"
        )
        lines.append(
            f"ffmpeg -y -loop 1 -i \"{img}\" -vf "
            f"\"zoompan=z='min(zoom+0.0005,1.10)':d={int(scene.duration_sec * 25)}:s={width}x{height},"
            f"{plan.framing_filter},format=yuv420p\" -t {scene.duration_sec:.1f} "
            f"\"segmento-{scene.slide_index:02d}.mp4\""
        )
    lines += [
        "",
        "# Concatenar os segmentos com fade entre eles (xfade) e queimar as legendas:",
        "#   ffmpeg -f concat -safe 0 -i lista.txt -i narracao.mp3 \\",
        "#     -vf \"subtitles=legendas.srt:force_style='FontSize=12,Alignment=2,MarginV=40'\" \\",
        "#     -c:v libx264 -c:a aac "
        + out_video,
        "",
    ]
    return "\n".join(lines)
