"""Skill de roteiro destilada de transcrições (etapa de pesquisa).

Lição do vídeo "Antigravity 2.0 EDIT my Entire YouTube Video"
(AndyNoCode, 2026-12-04): use /swarm para estudar seis transcrições
e transformar o que se aprende numa skill de roteiro. Aqui o estudo
é manual (o humano lê as 6 transcrições no Antigravity e preenche a
tabela de observações); este módulo só agrega as observações numa
skill e valida um roteiro contra ela. Nenhum texto de transcrição é
copiado para o projeto — só métricas e padrões.
"""

from __future__ import annotations

import re
from dataclasses import dataclass, field

BEAT_MARKERS = ("?", "mas ", "porém", "imagine", "e se ", "contraponto", "por outro lado")


@dataclass
class TranscriptSkill:
    """Skill destilada: só padrões mensuráveis, nada de texto copiado."""

    channel_or_style: str
    hook_type: str
    hook_keywords: list[str] = field(default_factory=list)
    tone: str = ""
    median_sentence_words: float = 0.0
    median_beat_spacing_sec: float = 60.0
    banned_phrases: list[str] = field(default_factory=list)
    do_list: list[str] = field(default_factory=list)
    dont_list: list[str] = field(default_factory=list)
    transcripts_studied: int = 0


def _median(values: list[float]) -> float:
    ordered = sorted(values)
    n = len(ordered)
    if n == 0:
        return 0.0
    mid = n // 2
    return ordered[mid] if n % 2 else (ordered[mid - 1] + ordered[mid]) / 2


def _most_common(values: list[str]) -> str:
    counts: dict[str, int] = {}
    for value in values:
        counts[value] = counts.get(value, 0) + 1
    return max(counts, key=counts.get) if counts else ""


def distil_skill(channel_or_style: str, observations: list[dict]) -> TranscriptSkill:
    """Agrega ≥6 observações (uma por transcrição) numa skill.

    Cada observação: {hook_type, hook_keywords[], tone, avg_sentence_words,
    beat_spacing_sec, banned_phrases[], do, dont}. Exige 6 observações.
    """
    if len(observations) < 6:
        raise ValueError(f"estudar transcrições exige 6 observações (recebido: {len(observations)})")
    banned: list[str] = []
    do_list: list[str] = []
    dont_list: list[str] = []
    keywords: list[str] = []
    for obs in observations:
        banned.extend(str(p).strip().lower() for p in obs.get("banned_phrases", []) if str(p).strip())
        do_list.extend(str(p).strip() for p in obs.get("do", []) if str(p).strip())
        dont_list.extend(str(p).strip() for p in obs.get("dont", []) if str(p).strip())
        keywords.extend(str(k).strip().lower() for k in obs.get("hook_keywords", []) if str(k).strip())
    return TranscriptSkill(
        channel_or_style=channel_or_style,
        hook_type=_most_common([str(o.get("hook_type", "")) for o in observations]),
        hook_keywords=sorted(set(keywords)),
        tone=_most_common([str(o.get("tone", "")) for o in observations]),
        median_sentence_words=_median([float(o.get("avg_sentence_words", 0)) for o in observations]),
        median_beat_spacing_sec=_median([float(o.get("beat_spacing_sec", 60)) for o in observations]),
        banned_phrases=sorted(set(banned)),
        do_list=sorted(set(do_list)),
        dont_list=sorted(set(dont_list)),
        transcripts_studied=len(observations),
    )


def _sentences(text: str) -> list[str]:
    return [s.strip() for s in re.split(r"[.!?]+", text) if s.strip()]


def validate_script_against_skill(narration: str, skill: TranscriptSkill) -> list[str]:
    """Valida a narração contra a skill; lista vazia = dentro do padrão."""
    violations: list[str] = []
    text = narration.strip()
    if not text:
        return ["narração vazia"]
    first_75_words = " ".join(text.split()[:75]).lower()
    if skill.hook_keywords and not any(kw in first_75_words for kw in skill.hook_keywords):
        violations.append(
            f"hook não segue o padrão '{skill.hook_type}': nenhuma palavra-gatilho "
            f"({', '.join(skill.hook_keywords)}) nos primeiros 30 s"
        )
    sentences = _sentences(text)
    if sentences and skill.median_sentence_words > 0:
        avg = sum(len(s.split()) for s in sentences) / len(sentences)
        low, high = skill.median_sentence_words * 0.5, skill.median_sentence_words * 1.5
        if avg < low or avg > high:
            violations.append(
                f"frase média de {avg:.1f} palavras, fora da faixa da skill "
                f"({low:.1f}–{high:.1f} palavras)"
            )
    lowered = text.lower()
    for phrase in skill.banned_phrases:
        if phrase and phrase in lowered:
            violations.append(f"frase banida pela skill presente no roteiro: '{phrase}'")
    words = text.split()
    beat_every = max(1, int(skill.median_beat_spacing_sec / 60 * 150))
    chunks = [" ".join(words[i : i + beat_every]) for i in range(0, len(words), beat_every)]
    for i, chunk in enumerate(chunks):
        if not any(marker in chunk.lower() for marker in BEAT_MARKERS):
            violations.append(f"trecho {i + 1} (~{beat_every} palavras) sem beat de retenção")
            break
    return violations
