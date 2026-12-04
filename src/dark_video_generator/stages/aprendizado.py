"""Estágio — caderno de aprendizado por projeto/canal (aprendizado.md).

Lição de Viccari e de Leite: cada correção humana é registrada com data
e cena; o humano promove correção a regra permanente; o pipeline lê o
caderno na próxima execução e lista as regras ativas. O motor nunca
promove sozinho e nunca apaga regra. Ver ``specs/APRENDIZADO.md``.
Candidato a guardrail V18 (proposta).
"""

from __future__ import annotations

import os
import re
from dataclasses import dataclass, field
from datetime import date

NL = chr(10)

_RULE_RE = re.compile(r"^-\s*\[(R\d+)\]\s*(.+?)\s*$")
_CORRECTION_RE = re.compile(r"^###\s*(C\d+)\s*—\s*(\d{4}-\d{2}-\d{2})\s*—\s*cena\s*(\d+)\s*$")
_FIELD_RE = re.compile(r"^-\s*(O que estava errado|O que mudou|Status):\s*(.+?)\s*$")


@dataclass
class Rule:
    rule_id: str
    text: str
    origin: str = ""  # ex.: "promovida em 2026-12-04, da correção C2"


@dataclass
class Correction:
    correction_id: str
    when: str
    scene: int
    wrong: str
    changed: str
    status: str = "registrada"  # registrada|promovida (R#)|descartada


@dataclass
class Notebook:
    channel: str
    rules: list[Rule] = field(default_factory=list)
    corrections: list[Correction] = field(default_factory=list)

    def active_rules(self) -> list[Rule]:
        """Regras ativas: todas as listadas (só o humano remove)."""
        return list(self.rules)

    def pending_corrections(self) -> list[Correction]:
        return [c for c in self.corrections if c.status == "registrada"]


def new_notebook(channel: str = "canal") -> Notebook:
    return Notebook(channel=channel)


def load_notebook(path: str) -> Notebook:
    """Lê um aprendizado.md; arquivo inexistente = caderno vazio (não é erro)."""
    if not os.path.exists(path):
        return Notebook(channel="canal")
    with open(path, encoding="utf-8") as f:
        text = f.read()
    return parse_notebook(text)


def parse_notebook(text: str) -> Notebook:
    channel = "canal"
    rules: list[Rule] = []
    corrections: list[Correction] = []
    section = ""
    current: Correction | None = None
    current_rule_origin = ""
    for raw in text.splitlines():
        line = raw.strip()
        if line.startswith("# "):
            channel = line[2:].strip().removeprefix("Aprendizado — ").strip() or "canal"
            continue
        if line.startswith("## "):
            section = line[3:].strip().lower()
            if current is not None:
                corrections.append(current)
                current = None
            continue
        if section.startswith("regras"):
            match = _RULE_RE.match(line)
            if match:
                rules.append(Rule(rule_id=match.group(1), text=match.group(2), origin=current_rule_origin))
                current_rule_origin = ""
            elif line.startswith("(") and rules:
                rules[-1].origin = line.strip("()")
            continue
        if section.startswith("correç"):
            match = _CORRECTION_RE.match(line)
            if match:
                if current is not None:
                    corrections.append(current)
                current = Correction(
                    correction_id=match.group(1),
                    when=match.group(2),
                    scene=int(match.group(3)),
                    wrong="",
                    changed="",
                )
                continue
            field_match = _FIELD_RE.match(line)
            if field_match and current is not None:
                key, value = field_match.group(1), field_match.group(2)
                if key == "O que estava errado":
                    current.wrong = value
                elif key == "O que mudou":
                    current.changed = value
                elif key == "Status":
                    current.status = value
    if current is not None:
        corrections.append(current)
    return Notebook(channel=channel, rules=rules, corrections=corrections)


def _next_id(prefix: str, existing: list[str]) -> str:
    numbers = [int(e[len(prefix):]) for e in existing if e.startswith(prefix) and e[len(prefix):].isdigit()]
    return f"{prefix}{max(numbers, default=0) + 1}"


def add_correction(
    notebook: Notebook,
    scene: int,
    wrong: str,
    changed: str,
    when: str | None = None,
) -> Correction:
    """Anexa uma correção (id automático, data de hoje quando omitida)."""
    correction = Correction(
        correction_id=_next_id("C", [c.correction_id for c in notebook.corrections]),
        when=when or date.today().isoformat(),
        scene=scene,
        wrong=wrong.strip(),
        changed=changed.strip(),
        status="registrada",
    )
    notebook.corrections.append(correction)
    return correction


def promote_correction(
    notebook: Notebook,
    correction_id: str,
    rule_text: str,
    when: str | None = None,
) -> Rule:
    """Humano promove correção a regra permanente. Só o humano chama isto."""
    target = next((c for c in notebook.corrections if c.correction_id == correction_id), None)
    if target is None:
        raise ValueError(f"correção não encontrada: {correction_id}")
    if not rule_text.strip():
        raise ValueError("o texto da regra não pode ser vazio")
    rule = Rule(
        rule_id=_next_id("R", [r.rule_id for r in notebook.rules]),
        text=rule_text.strip(),
        origin=f"promovida em {when or date.today().isoformat()}, da correção {correction_id}",
    )
    notebook.rules.append(rule)
    target.status = f"promovida ({rule.rule_id})"
    return rule


def notebook_to_markdown(notebook: Notebook) -> str:
    lines = [f"# Aprendizado — {notebook.channel}", "", "## Regras ativas", ""]
    if not notebook.rules:
        lines.append("_(nenhuma regra promovida ainda)_")
        lines.append("")
    for rule in notebook.rules:
        lines.append(f"- [{rule.rule_id}] {rule.text}")
        if rule.origin:
            lines.append(f"  ({rule.origin})")
    lines.append("")
    lines.append("## Correções")
    lines.append("")
    if not notebook.corrections:
        lines.append("_(nenhuma correção registrada ainda)_")
        lines.append("")
    for correction in notebook.corrections:
        lines.append(f"### {correction.correction_id} — {correction.when} — cena {correction.scene}")
        lines.append(f"- O que estava errado: {correction.wrong}")
        lines.append(f"- O que mudou: {correction.changed}")
        lines.append(f"- Status: {correction.status}")
        lines.append("")
    return NL.join(lines)


def save_notebook(notebook: Notebook, path: str) -> str:
    os.makedirs(os.path.dirname(os.path.abspath(path)), exist_ok=True)
    with open(path, "w", encoding="utf-8") as f:
        f.write(notebook_to_markdown(notebook))
    return path
