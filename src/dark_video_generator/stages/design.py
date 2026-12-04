"""Estágio — design.md por canal: manual estético lido em toda execução.

Lição de Jonny Viccari: antes de editar, montar um manual estético
(fontes, cores, ritmo, referências) e lê-lo toda vez que o agente abre
o projeto. O design do canal está acima dos presets de
``config/styles.yaml`` (ver ``specs/STYLES.md`` § design.md): quando há
``design.md``, o prefixo de prompt de imagem e as notas de estilo vêm
dele; o preset continua como ponto de partida, não como teto.
"""

from __future__ import annotations

import os
from dataclasses import dataclass, field

NL = chr(10)

REQUIRED_SECTIONS = ("fontes", "cores")


@dataclass
class DesignManual:
    channel: str
    fonts: dict[str, str] = field(default_factory=dict)
    colors: dict[str, str] = field(default_factory=dict)
    rhythm: str = ""
    references: list[str] = field(default_factory=list)
    image_prompt_prefix: str = ""
    rules: list[str] = field(default_factory=list)
    source_path: str = ""


def _parse_key_values(lines: list[str]) -> dict[str, str]:
    values: dict[str, str] = {}
    for line in lines:
        stripped = line.strip()
        if not stripped.startswith("- "):
            continue
        body = stripped[2:].strip()
        if ":" not in body:
            continue
        key, _, value = body.partition(":")
        values[key.strip().lower()] = value.strip()
    return values


def parse_design(text: str, source_path: str = "") -> DesignManual:
    """Lê um design.md (seções ## Fontes, ## Cores, ## Ritmo, ## Referências,
    ## Prompt de imagem, ## Regras). Seções ausentes = campos vazios."""
    sections: dict[str, list[str]] = {}
    current = ""
    channel = "canal"
    for raw in text.splitlines():
        line = raw.rstrip()
        if line.startswith("# ") and not line.startswith("## "):
            channel = line[2:].strip().removeprefix("Design — ").strip() or "canal"
            continue
        if line.startswith("## "):
            current = line[3:].strip().lower()
            sections.setdefault(current, [])
            continue
        if current:
            sections[current].append(line)
    fonts = _parse_key_values(sections.get("fontes", []))
    colors = _parse_key_values(sections.get("cores", []))
    rhythm_lines = [l.strip("- ").strip() for l in sections.get("ritmo", []) if l.strip()]
    references = [l.strip()[2:].strip() for l in sections.get("referências", []) if l.strip().startswith("- ")]
    if not references:
        references = [l.strip()[2:].strip() for l in sections.get("referencias", []) if l.strip().startswith("- ")]
    prefix_lines = [l.strip("- ").strip() for l in sections.get("prompt de imagem", []) if l.strip()]
    prefix = ""
    for item in prefix_lines:
        if item.lower().startswith("prefixo:"):
            prefix = item.split(":", 1)[1].strip()
            break
    rules = [l.strip()[2:].strip() for l in sections.get("regras", []) if l.strip().startswith("- ")]
    return DesignManual(
        channel=channel,
        fonts=fonts,
        colors=colors,
        rhythm="; ".join(rhythm_lines),
        references=references,
        image_prompt_prefix=prefix,
        rules=rules,
        source_path=source_path,
    )


def load_design(path: str) -> DesignManual:
    """Lê um design.md do disco; arquivo inexistente levanta FileNotFoundError."""
    if not os.path.exists(path):
        raise FileNotFoundError(f"design.md não encontrado: {path}")
    with open(path, encoding="utf-8") as f:
        return parse_design(f.read(), source_path=path)


def validate_design(design: DesignManual) -> list[str]:
    """Design válido precisa de fontes e cores (o mínimo do manual)."""
    errors: list[str] = []
    if not design.fonts:
        errors.append("design.md sem seção ## Fontes (ao menos uma fonte)")
    if not design.colors:
        errors.append("design.md sem seção ## Cores (ao menos uma cor)")
    return errors


def design_to_markdown(design: DesignManual) -> str:
    lines = [f"# Design — {design.channel}", "", "## Fontes", ""]
    for key, value in design.fonts.items():
        lines.append(f"- {key}: {value}")
    lines.append("")
    lines.append("## Cores")
    lines.append("")
    for key, value in design.colors.items():
        lines.append(f"- {key}: {value}")
    lines.append("")
    if design.rhythm:
        lines.append("## Ritmo")
        lines.append("")
        lines.append(f"- {design.rhythm}")
        lines.append("")
    if design.references:
        lines.append("## Referências")
        lines.append("")
        for ref in design.references:
            lines.append(f"- {ref}")
        lines.append("")
    if design.image_prompt_prefix:
        lines.append("## Prompt de imagem")
        lines.append("")
        lines.append(f"- prefixo: {design.image_prompt_prefix}")
        lines.append("")
    if design.rules:
        lines.append("## Regras")
        lines.append("")
        for rule in design.rules:
            lines.append(f"- {rule}")
        lines.append("")
    return NL.join(lines)
