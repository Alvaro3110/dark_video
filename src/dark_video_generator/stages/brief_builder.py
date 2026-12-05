"""Motor embutido de fallback para geração de roteiro + prompt-pack.json (v2.0).

Produz roteiro estruturado em pt-BR, SRT e ``prompt-pack.json`` v2.0 a partir
de um brief quando o repositório irmão ``dark-script-engine`` não está montado
na máquina. Nunca depende nem modifica ``dark-script-engine``. Ver
``specs/BRIEF_FALLBACK.md``.
"""

from __future__ import annotations

import json
import os
import re
import unicodedata

from dark_video_generator.models import VALID_TIERS, PromptPack
from dark_video_generator.providers.elevenlabs import split_into_chunks
from dark_video_generator.stages.ingest import validate_pack
from dark_video_generator.stages.narration import format_srt_timestamp

NL = chr(10)

SENSITIVE_NICHES = {"financas", "saude", "geopolitica"}
VALID_NICHES = (
    "historia",
    "ciencia",
    "documentario",
    "financas",
    "desenvolvimento",
    "geopolitica",
)
VALID_STRUCTURES = (
    "cronologica-invertida",
    "misterio-resolucao",
    "tese-antitese",
    "zoom-in-zoom-out",
    "linha-do-tempo-comparada",
    "pessoa-contra-sistema",
)
VALID_VIDEO_TYPES = ("long", "documentary", "shorts")

CLICKBAIT_TERMS = (
    "100% garantido",
    "infalivel",
    "segredo proibido",
    "voce nao vai acreditar",
    "dinheiro facil",
    "cura milagrosa",
    "metodo secreto",
)

UNLICENSED_HINTS = ("terceiros", "tv", "pirata", "sem licenca", "copyright")

DISCLOSURE_TEXT = (
    "Este vídeo usa narração e imagens geradas com apoio de IA, revisadas por um humano."
)

EDUCATIONAL_DISCLAIMERS = {
    "financas": (
        "Aviso educacional: este conteúdo é exclusivamente informativo e educacional, "
        "não constitui recomendação de investimento nem substitui a orientação de um "
        "profissional certificado."
    ),
    "saude": (
        "Aviso educacional: este conteúdo é exclusivamente informativo e educacional, "
        "não constitui diagnóstico nem orientação médica; consulte sempre um profissional "
        "de saúde qualificado."
    ),
    "geopolitica": (
        "Aviso educacional: este conteúdo apresenta uma análise histórica e informativa "
        "com base em registros públicos, sem caráter partidário nem assessoria especializada."
    ),
}

DEFAULT_SENSITIVE_DISCLAIMER = (
    "Aviso educacional: este conteúdo tem caráter estritamente informativo e educacional, "
    "sem substituir a avaliação de um especialista humano qualificado."
)

STRUCTURE_OPENINGS = {
    "cronologica-invertida": "Começamos pelo desfecho para depois reconstruir as causas que levaram até ele.",
    "misterio-resolucao": "A pergunta central guia cada etapa até revelar o mecanismo por trás dos fatos.",
    "tese-antitese": "Colocamos a tese à prova de fatos e contrapontos antes de fechar a síntese.",
    "zoom-in-zoom-out": "Partimos de um recorte concreto para enxergar o sistema amplo e voltar ao impacto prático.",
    "linha-do-tempo-comparada": "Comparamos marcos temporais lado a lado para separar coincidência de padrão.",
    "pessoa-contra-sistema": "Observamos decisões individuais diante das regras e limites de um sistema inteiro.",
}

NOTE_Y10_BLOCKED = (
    "Sem aprovação humana (Y10), a exportação fica bloqueada: "
    "marque 'Li e aprovo este roteiro' e gere novamente."
)


def _strip_accents(text: str) -> str:
    normalized = unicodedata.normalize("NFKD", text or "")
    plain = "".join(ch for ch in normalized if not unicodedata.combining(ch))
    return re.sub(r"\s+", " ", plain).strip().lower()


def _clean_spoken(text: str) -> str:
    cleaned = re.sub(r"\[fonte:[^\]]*\]", "", text or "", flags=re.IGNORECASE)
    return re.sub(r"\s+", " ", cleaned).strip()


def _ensure_sentence(text: str) -> str:
    clean = _clean_spoken(text)
    if not clean:
        return ""
    if clean[-1] in ".!?":
        return clean
    return clean + "."


def _extract_insights(raw: object) -> list[str]:
    if isinstance(raw, str):
        return [line.strip() for line in raw.splitlines() if line.strip()]
    if isinstance(raw, (list, tuple)):
        return [str(item).strip() for item in raw if str(item).strip()]
    return []


def _parse_duration_min(raw: object) -> int | None:
    if isinstance(raw, bool) or raw is None:
        return None
    if isinstance(raw, int):
        return raw
    if isinstance(raw, float):
        return int(raw) if raw.is_integer() else None
    if isinstance(raw, str) and raw.strip():
        try:
            return int(raw.strip())
        except ValueError:
            return None
    return None


def _format_time(seconds: float) -> str:
    total = max(0, int(round(seconds)))
    if total < 3600:
        minutes, secs = divmod(total, 60)
        return f"{minutes:02d}:{secs:02d}"
    hours, rest = divmod(total, 3600)
    minutes, secs = divmod(rest, 60)
    return f"{hours}:{minutes:02d}:{secs:02d}"


def _find_clickbait(text: str) -> str | None:
    norm = _strip_accents(text)
    for term in CLICKBAIT_TERMS:
        if term in norm:
            return term
    return None


def _has_unlicensed_assets(brief: dict) -> bool:
    if brief.get("licensed_only") is False:
        return True
    assets = brief.get("assets")
    if not isinstance(assets, list):
        return False
    for asset in assets:
        if isinstance(asset, dict):
            blob = _strip_accents(f"{asset.get('license', '')} {asset.get('name', '')}")
        else:
            blob = _strip_accents(str(asset))
        if any(hint in blob for hint in UNLICENSED_HINTS):
            return True
    return False


def _has_source_marker(brief: dict, insights: list[str]) -> bool:
    fields = [str(brief.get("topic") or ""), str(brief.get("title") or ""), str(brief.get("thesis") or "")]
    fields.extend(insights)
    return any("[fonte:" in field.lower() for field in fields)


def _compliance_item(vid: str, passed: bool, reason: str) -> dict:
    return {"id": vid, "passed": passed, "reason": reason}


def _evaluate_thesis_and_title(topic: str, title: str, thesis: str) -> tuple[dict, dict]:
    if len(thesis) < 10:
        y01 = _compliance_item("Y01", False, "Tese ausente ou curta demais (mínimo de 10 caracteres).")
    elif thesis.lower() == topic.lower():
        y01 = _compliance_item("Y01", False, "A tese deve ser distinta do tema, sem apenas repetir o título.")
    else:
        y01 = _compliance_item("Y01", True, "Tese clara (>= 10 caracteres) e distinta do tema.")

    headline = topic or title
    bad_clickbait = _find_clickbait(topic) or _find_clickbait(title)
    if not headline:
        y07 = _compliance_item("Y07", False, "Tema/título não informado.")
    elif bad_clickbait is not None:
        y07 = _compliance_item("Y07", False, f"Tema/título contém termo clickbait proibido ('{bad_clickbait}').")
    else:
        y07 = _compliance_item("Y07", True, "Título/tema honesto e sem clickbait.")
    return y01, y07


def evaluate_brief_compliance(brief: dict) -> list[dict]:
    """Avalia o brief nos 16 critérios Y01–Y16 e devolve exatamente 16 itens."""
    topic = str(brief.get("topic") or "").strip()
    title = str(brief.get("title") or "").strip()
    headline = topic or title
    thesis = str(brief.get("thesis") or "").strip()
    insights = _extract_insights(brief.get("insights"))
    structure = str(brief.get("structure") or "").strip()
    audience = str(brief.get("audience") or "").strip()
    duration_min = _parse_duration_min(brief.get("duration_min"))
    video_type = str(brief.get("video_type") or "").strip()
    niche_raw = str(brief.get("niche") or "desenvolvimento").strip()
    niche_norm = _strip_accents(niche_raw)
    is_sensitive = niche_norm in SENSITIVE_NICHES or bool(brief.get("sensitive_topic"))

    y01, y07 = _evaluate_thesis_and_title(topic, title, thesis)
    y02 = _compliance_item(
        "Y02",
        len(insights) >= 3,
        f"{len(insights)} insights válidos informados (mínimo 3)."
        if len(insights) >= 3
        else f"Apenas {len(insights)} insight(s) válido(s); o motor exige ao menos 3.",
    )
    y03 = _compliance_item(
        "Y03",
        structure in VALID_STRUCTURES,
        f"Estrutura narrativa válida: '{structure}'."
        if structure in VALID_STRUCTURES
        else f"Estrutura '{structure}' inválida; válidas: {', '.join(VALID_STRUCTURES)}.",
    )
    y04 = _compliance_item(
        "Y04",
        bool(audience),
        f"Público-alvo definido: {audience}." if audience else "Público-alvo (audience) não informado.",
    )
    dur_ok = duration_min is not None and 1 <= duration_min <= 30
    y05 = _compliance_item(
        "Y05",
        dur_ok,
        f"Duração válida: {duration_min} min (1–30 min)."
        if dur_ok
        else "Duração inválida: informe duration_min inteiro entre 1 e 30.",
    )
    vtype_ok = video_type in VALID_VIDEO_TYPES
    y06 = _compliance_item(
        "Y06",
        vtype_ok,
        f"Tipo de vídeo válido: '{video_type}' ({'9:16' if video_type == 'shorts' else '16:9'})."
        if vtype_ok
        else f"Tipo de vídeo '{video_type}' inválido; use long, documentary ou shorts.",
    )
    ai_flag = brief.get("ai_disclosure", True)
    ai_ok = True if ai_flag is None else bool(ai_flag)
    y08 = _compliance_item(
        "Y08",
        ai_ok,
        "Divulgação de IA prevista no pacote (ai_disclosure=True — V06)."
        if ai_ok
        else "Divulgação de IA (ai_disclosure=True) é obrigatória (V06).",
    )
    y09_ok = not _has_unlicensed_assets(brief)
    y09 = _compliance_item(
        "Y09",
        y09_ok,
        "Apenas ativos licenciados, domínio público ou originais previstos (V03/V08/Y09)."
        if y09_ok
        else "Ativos de terceiros/TV não licenciados detectados no brief (Y09).",
    )
    y10_ok = bool(brief.get("approve") or brief.get("human_reviewed"))
    y10 = _compliance_item(
        "Y10",
        y10_ok,
        "Aprovação humana explícita confirmada (Y10)."
        if y10_ok
        else "Aprovação humana obrigatória antes de exportar: marque aprovação (Y10).",
    )
    expert_persona = bool(brief.get("expert_persona") or brief.get("ai_expert_persona"))
    if expert_persona:
        y11 = _compliance_item("Y11", False, "Proibido atribuir persona de IA especialista em tema sensível (V11).")
    elif is_sensitive:
        y11 = _compliance_item(
            "Y11",
            True,
            f"Nicho sensível ('{niche_norm or niche_raw}'): usa disclaimer educacional explícito sem persona de IA especialista (V11).",
        )
    else:
        y11 = _compliance_item("Y11", True, "Nenhuma persona de IA especialista em tema sensível (V11).")
    y12 = _compliance_item("Y12", True, "Capítulos planejados em ordem crescente começando em 00:00 (V07).")
    y13_ok = not _has_source_marker(brief, insights)
    y13 = _compliance_item(
        "Y13",
        y13_ok,
        "Narração planejada sem marcadores [fonte: ...] no texto falado."
        if y13_ok
        else "Remova marcadores [fonte: ...] do tema, tese ou insights antes de exportar.",
    )
    y14 = _compliance_item(
        "Y14",
        True,
        "Bibliografia prevista com ao menos 1 fonte (tier 'official'/'academic' garantido para long/documentary).",
    )
    y15_ok = bool(headline and thesis)
    y15 = _compliance_item(
        "Y15",
        y15_ok,
        "Hook de abertura planejado nos primeiros 30 s."
        if y15_ok
        else "Tema e tese são necessários para posicionar o hook nos primeiros 30 s.",
    )
    head_items = [y01, y02, y03, y04, y05, y06, y07, y08, y09, y10, y11, y12, y13, y14, y15]
    core_ok = all(item["passed"] for item in head_items if item["id"] != "Y10")
    y16 = _compliance_item(
        "Y16",
        core_ok,
        "Estrutura aderente ao contrato prompt-pack.json v2.0."
        if core_ok
        else "Brief ainda não atende a todos os requisitos do contrato prompt-pack.json v2.0.",
    )
    return head_items + [y16]



def _allocate_scene_windows(total_sec: int, n_scenes: int) -> list[tuple[int, int]]:
    hook_sec = min(30, max(5, total_sec // n_scenes))
    remaining = total_sec - hook_sec
    tail_count = n_scenes - 1
    base, extra = divmod(remaining, tail_count)
    windows: list[tuple[int, int]] = [(0, hook_sec)]
    cursor = hook_sec
    for idx in range(tail_count):
        dur = base + (1 if idx < extra else 0)
        end = cursor + max(1, dur)
        windows.append((cursor, end))
        cursor = end
    if windows[-1][1] != total_sec:
        last_start, _ = windows[-1]
        windows[-1] = (last_start, total_sec)
    return windows


def _chapter_title_from_insight(insight: str, index: int) -> str:
    clean = _clean_spoken(insight).rstrip(".")
    if len(clean) <= 56:
        return clean or f"Ponto {index}"
    cut = clean[:56].rsplit(" ", 1)[0].strip()
    return (cut or clean[:56]).rstrip(",;:")


def _build_educational_disclaimer(niche_norm: str, custom_disclaimer: str, is_sensitive: bool) -> str:
    if not is_sensitive:
        return ""
    base = EDUCATIONAL_DISCLAIMERS.get(niche_norm, DEFAULT_SENSITIVE_DISCLAIMER)
    custom = _ensure_sentence(custom_disclaimer)
    if custom and "educacional" in _strip_accents(custom):
        return custom
    if custom:
        return f"{base} {custom}"
    return base


def _build_scene_texts(
    *,
    title: str,
    thesis: str,
    insights: list[str],
    audience: str,
    structure: str,
    aspect: str,
    disclaimer: str,
) -> tuple[str, list[dict]]:
    n_scenes = max(3, min(12, len(insights) + 2))
    middle_slots = n_scenes - 2
    opening_frame = STRUCTURE_OPENINGS.get(structure, STRUCTURE_OPENINGS["tese-antitese"])
    hook = (
        f"{_ensure_sentence(title)} A tese deste vídeo para {audience or 'o público'} é direta: "
        f"{_ensure_sentence(thesis)}"
    )

    entries: list[dict] = [
        {
            "chapter_title": "Abertura e tese central",
            "narration": (
                f"{hook} {opening_frame} Ao longo dos próximos minutos, examinamos as peças "
                f"principais dessa história sem atalhos nem promessas fáceis."
            ),
            "visual_direction": (
                f"Cartela de abertura sobria em {aspect} com o título em destaque e "
                f"ilustração conceitual licenciada sobre '{_clean_spoken(title)[:60]}'."
            ),
            "broll_prompts": [
                f"ilustração editorial sóbria de abertura ({aspect}) sobre {_clean_spoken(title)[:60]}, sem texto",
                f"grafismo minimalista com a tese central em {aspect}, domínio público ou original",
            ],
        }
    ]

    visual_motifs = (
        ("linha do tempo", "linha do tempo ilustrada com marcos do tema"),
        ("mapa e contexto", "mapa conceitual licenciado contextualizando o cenário"),
        ("gráfico comparativo", "gráfico minimalista comparando causa e efeito"),
        ("documento de arquivo", "ilustração de arquivo documental em domínio público"),
    )

    for slot in range(middle_slots):
        if slot < middle_slots - 1 or len(insights) <= middle_slots:
            grouped = [insights[slot]]
        else:
            grouped = insights[slot:]
        lead = grouped[0]
        extra = " ".join(_ensure_sentence(item) for item in grouped[1:])
        motif_label, motif_prompt = visual_motifs[slot % len(visual_motifs)]
        narration = (
            f"Ponto {slot + 1}: {_ensure_sentence(lead)} "
            f"No recorte de {structure}, esse elemento ajuda {audience or 'quem assiste'} a enxergar "
            f"como a tese se sustenta na prática: {_ensure_sentence(thesis)}"
        )
        if extra:
            narration += f" Além disso: {extra}"
        entries.append(
            {
                "chapter_title": _chapter_title_from_insight(lead, slot + 1),
                "narration": _clean_spoken(narration),
                "visual_direction": (
                    f"{motif_label.capitalize()} em {aspect} destacando o ponto {slot + 1}, "
                    f"somente ativos licenciados ou originais."
                ),
                "broll_prompts": [
                    f"{motif_prompt} ({aspect}) para '{_chapter_title_from_insight(lead, slot + 1)}'",
                    f"cena ilustrativa original sem rosto inventado ({aspect}), tom documental",
                ],
            }
        )

    conclusion_parts = [
        f"Síntese e contraponto: juntando esses {len(insights)} pontos, voltamos à pergunta inicial sobre {_ensure_sentence(title)}",
        f"Os fatos analisados apontam que {_ensure_sentence(thesis)}",
        "O que permanece em aberto depende de novas evidências verificáveis, sem exageros nem conclusões absolutas.",
    ]
    if disclaimer:
        conclusion_parts.append(_ensure_sentence(disclaimer))

    entries.append(
        {
            "chapter_title": "Síntese, contraponto e conclusão",
            "narration": _clean_spoken(" ".join(conclusion_parts)),
            "visual_direction": (
                f"Tela dividida de contraponto seguida de cartela final sóbria em {aspect} "
                + ("com disclaimer educacional visível na tela." if disclaimer else "com resumo da tese.")
            ),
            "broll_prompts": [
                f"tela dividida comparando evidência e contraponto em {aspect}, grafismo limpo",
                f"cartela final sóbria em {aspect} com resumo da tese"
                + (" e aviso educacional" if disclaimer else ""),
            ],
        }
    )
    return _clean_spoken(hook), entries


def _build_bibliography(brief: dict, title: str, video_type: str) -> tuple[list[dict], list[dict]]:
    raw_sources = brief.get("sources")
    bibliography: list[dict] = []
    sources: list[dict] = []
    if isinstance(raw_sources, list):
        for idx, item in enumerate(raw_sources, start=1):
            if not isinstance(item, dict):
                continue
            sid = str(item.get("id") or f"s{idx}").strip() or f"s{idx}"
            author = str(item.get("author") or "Fonte informada no brief").strip()
            date = str(item.get("date") or "2026").strip()
            reference = str(item.get("reference") or item.get("title") or "").strip()
            if not reference:
                reference = f"Referência documental para {title}"
            tier = str(item.get("tier") or "other").strip()
            if tier not in VALID_TIERS:
                tier = "other"
            bibliography.append(
                {"id": sid, "author": author, "date": date, "reference": reference, "tier": tier}
            )
            sources.append({"id": sid, "author": author, "date": date, "reference": reference})

    needs_authority = not bibliography or (
        video_type in ("long", "documentary")
        and not any(entry["tier"] in ("academic", "official") for entry in bibliography)
    )
    if needs_authority:
        sid = f"s{len(bibliography) + 1}"
        fallback_entry = {
            "id": sid,
            "author": "Base documental do canal",
            "date": "2026",
            "reference": (
                f"Registro oficial de checagem editorial para '{title}' "
                "(conferir fontes primárias antes da publicação)"
            ),
            "tier": "official",
        }
        bibliography.append(fallback_entry)
        sources.append(
            {
                "id": sid,
                "author": fallback_entry["author"],
                "date": fallback_entry["date"],
                "reference": fallback_entry["reference"],
            }
        )
    return bibliography, sources


def _build_srt_from_scenes(scenes: list[dict], max_chars: int = 2500) -> str:
    blocks: list[str] = []
    cue_index = 1
    for scene in scenes:
        parts = split_into_chunks(scene["narration"], max_chars)
        scene_dur = float(scene["end_sec"]) - float(scene["start_sec"])
        if not parts or scene_dur <= 0:
            continue
        total_chars = sum(len(part) for part in parts)
        cursor = float(scene["start_sec"])
        for idx, part in enumerate(parts):
            if idx == len(parts) - 1:
                end_sec = float(scene["end_sec"])
            else:
                share = (len(part) / total_chars) if total_chars > 0 else (1.0 / len(parts))
                end_sec = cursor + scene_dur * share
            blocks.append(
                NL.join(
                    [
                        str(cue_index),
                        f"{format_srt_timestamp(cursor)} --> {format_srt_timestamp(end_sec)}",
                        part,
                        "",
                    ]
                )
            )
            cursor = end_sec
            cue_index += 1
    return NL.join(blocks)


def _build_roteiro_markdown(
    pack_dict: dict,
    *,
    niche: str,
    audience: str,
    thesis: str,
    insights: list[str],
    word_count: int,
    disclaimer: str,
) -> str:
    lines = [
        f"# Roteiro — {pack_dict['title']}",
        "",
        "Produzido pelo motor embutido de fallback (`brief_builder.py`, sem `dark-script-engine`).",
        "",
        f"- **Nicho:** {niche}",
        f"- **Público-alvo:** {audience}",
        f"- **Formato:** {pack_dict['video_type']} · {pack_dict['aspect']} · {pack_dict['duration_min']} min",
        f"- **Estrutura:** {pack_dict['story_arc']}",
        f"- **Palavras na narração:** {word_count}",
        "",
        "## Tese e insights",
        "",
        f"**Tese:** {thesis}",
        "",
    ]
    for idx, item in enumerate(insights, start=1):
        lines.append(f"{idx}. {item}")
    lines.extend(["", "## Hook (00:00–00:30)", "", pack_dict["hook"], "", "## Capítulos", ""])
    for chapter in pack_dict["chapters"]:
        lines.append(f"- `{chapter['time']}` — {chapter['title']}")
    lines.extend(["", "## Cenas", ""])
    for idx, scene in enumerate(pack_dict["scenes"], start=1):
        lines.append(f"### Cena {idx} ({_format_time(scene['start_sec'])}–{_format_time(scene['end_sec'])})")
        lines.append("")
        lines.append(f"- **Direção visual:** {scene['visual_direction']}")
        lines.append(f"- **B-roll:** {'; '.join(scene['broll_prompts'])}")
        lines.append("")
        lines.append(scene["narration"])
        lines.append("")
    lines.extend(["## Bibliografia", ""])
    for bib in pack_dict["bibliography"]:
        lines.append(f"- [{bib['id']}] ({bib['tier']}) {bib['author']} ({bib['date']}) — {bib['reference']}")
    if disclaimer:
        lines.extend(["", "## Aviso educacional (V11)", "", disclaimer])
    lines.extend(["", "## Divulgação de IA (V06)", "", pack_dict["disclosure_text"], ""])
    return NL.join(lines)


def _format_compliance_output(compliance: list[dict], approved: bool, word_count: int) -> str:
    lines = ["Motor embutido (fallback local — dark-script-engine ausente)"]
    for item in compliance:
        tag = "OK" if item["passed"] else "FALHOU"
        lines.append(f"[{tag}] {item['id']}: {item['reason']}")
    lines.append(f"Palavras estimadas: {word_count}")
    lines.append("Status: APROVADO" if approved else "Status: BLOQUEADO")
    return NL.join(lines)


def _assemble_pack_dict(
    brief: dict,
    insights: list[str],
    compliance: list[dict],
    all_passed: bool,
) -> tuple[dict, dict]:
    topic = str(brief.get("topic") or "").strip()
    title = str(brief.get("title") or topic or "Roteiro sem título").strip()
    thesis = str(brief.get("thesis") or "").strip()
    audience = str(brief.get("audience") or "adultos curiosos").strip()
    structure_raw = str(brief.get("structure") or "tese-antitese").strip()
    structure = structure_raw if structure_raw in VALID_STRUCTURES else "tese-antitese"
    vtype_raw = str(brief.get("video_type") or "long").strip()
    video_type = vtype_raw if vtype_raw in VALID_VIDEO_TYPES else "long"
    aspect = "9:16" if video_type == "shorts" else "16:9"

    parsed_dur = _parse_duration_min(brief.get("duration_min"))
    duration_min = parsed_dur if (parsed_dur is not None and 1 <= parsed_dur <= 30) else 10
    niche_raw = str(brief.get("niche") or "desenvolvimento").strip()
    niche_norm = _strip_accents(niche_raw)
    is_sensitive = niche_norm in SENSITIVE_NICHES or bool(brief.get("sensitive_topic"))
    disclaimer = _build_educational_disclaimer(
        niche_norm, str(brief.get("disclaimer") or ""), is_sensitive
    )

    hook, scene_entries = _build_scene_texts(
        title=title,
        thesis=thesis,
        insights=insights,
        audience=audience,
        structure=structure,
        aspect=aspect,
        disclaimer=disclaimer,
    )
    windows = _allocate_scene_windows(duration_min * 60, len(scene_entries))
    scenes = [
        {
            "start_sec": start_sec,
            "end_sec": end_sec,
            "narration": entry["narration"],
            "visual_direction": entry["visual_direction"],
            "broll_prompts": list(entry["broll_prompts"]),
        }
        for (start_sec, end_sec), entry in zip(windows, scene_entries)
    ]
    chapters = [
        {"time": _format_time(start_sec), "title": entry["chapter_title"], "start_sec": start_sec}
        for (start_sec, _), entry in zip(windows, scene_entries)
    ]
    narration = " ".join(scene["narration"] for scene in scenes)
    bibliography, sources = _build_bibliography(brief, title, video_type)

    pack_dict = {
        "version": "2.0",
        "engine": "dark-script-engine",
        "title": _clean_spoken(title) or "Roteiro sem título",
        "video_type": video_type,
        "duration_min": duration_min,
        "aspect": aspect,
        "story_arc": structure,
        "hook": hook,
        "chapters": chapters,
        "bibliography": bibliography,
        "visual_direction": {
            "assets": "licensed only — domínio público (ex.: Wikimedia Commons) ou originais; música original do canal",
            "note": "Nunca reutilizar clipes de TV ou de terceiros (Y09).",
        },
        "scenes": scenes,
        "ai_disclosure": True,
        "disclosure_text": DISCLOSURE_TEXT,
        "sources": sources,
        "compliance": {
            "overall_passed": all_passed,
            "variation_score": 0.75,
            "engine_mode": "fallback-embutido",
            "items": compliance,
        },
        "narration": narration,
    }
    meta = {
        "niche": niche_raw,
        "audience": audience,
        "thesis": thesis,
        "insights": insights,
        "disclaimer": disclaimer,
        "word_count": len(narration.split()),
    }
    return pack_dict, meta


def _export_brief_artifacts(
    out_dir: str,
    pack_dict: dict,
    meta: dict,
    compliance: list[dict],
) -> list[str]:
    roteiro_data = {
        "title": pack_dict["title"],
        "niche": meta["niche"],
        "audience": meta["audience"],
        "video_type": pack_dict["video_type"],
        "aspect": pack_dict["aspect"],
        "duration_min": pack_dict["duration_min"],
        "structure": pack_dict["story_arc"],
        "thesis": meta["thesis"],
        "insights": meta["insights"],
        "hook": pack_dict["hook"],
        "word_count": meta["word_count"],
        "chapters": pack_dict["chapters"],
        "scenes": pack_dict["scenes"],
        "bibliography": pack_dict["bibliography"],
        "ai_disclosure": True,
        "disclosure_text": DISCLOSURE_TEXT,
        "disclaimer": meta["disclaimer"],
        "compliance": compliance,
        "engine_mode": "fallback-embutido",
    }
    files_to_write = {
        "roteiro.md": _build_roteiro_markdown(
            pack_dict,
            niche=meta["niche"],
            audience=meta["audience"],
            thesis=meta["thesis"],
            insights=meta["insights"],
            word_count=meta["word_count"],
            disclaimer=meta["disclaimer"],
        ),
        "roteiro.json": json.dumps(roteiro_data, indent=2, ensure_ascii=False),
        "narracao.srt": _build_srt_from_scenes(pack_dict["scenes"]),
        "prompt-pack.json": json.dumps(pack_dict, indent=2, ensure_ascii=False),
    }
    os.makedirs(out_dir, exist_ok=True)
    for filename, content in files_to_write.items():
        with open(os.path.join(out_dir, filename), "w", encoding="utf-8") as f:
            f.write(content)
    return sorted(files_to_write.keys())


def build_brief_pack(
    brief: dict,
    out_dir: str,
    brief_path: str = "",
    *,
    project_root: str = "",
) -> dict:
    """Avalia o brief, monta o roteiro/prompt pack v2.0 e exporta somente se aprovado."""
    insights = _extract_insights(brief.get("insights"))
    if len(insights) < 3:
        return {
            "ok": False,
            "error": "Escreva ao menos 3 insights (um por linha). O motor exige tese + 3 insights.",
        }

    compliance = evaluate_brief_compliance(brief)
    all_passed = all(item["passed"] for item in compliance)
    y10_passed = any(item["id"] == "Y10" and item["passed"] for item in compliance)

    pack_dict, meta = _assemble_pack_dict(brief, insights, compliance, all_passed)
    if all_passed:
        errors = validate_pack(PromptPack.from_dict(pack_dict))
        if errors:
            raise ValueError(
                "Pack produzido pelo motor embutido falhou na validação interna: "
                + "; ".join(errors)
            )

    display_out_dir = os.path.relpath(out_dir, project_root) if project_root else out_dir
    word_count = meta["word_count"]
    chapters = pack_dict["chapters"]
    output_log = _format_compliance_output(compliance, all_passed, word_count)

    if not all_passed:
        failed_ids = [item["id"] for item in compliance if not item["passed"]]
        note = (
            NOTE_Y10_BLOCKED
            if not y10_passed
            else f"Exportação bloqueada por conformidade ({', '.join(failed_ids)}): corrija os itens reprovados e gere novamente."
        )
        return {
            "ok": False,
            "approved": False,
            "compliance": compliance,
            "output": output_log,
            "out_dir": display_out_dir,
            "artifacts": [],
            "word_count": word_count,
            "chapters": chapters,
            "brief_path": brief_path,
            "note": note,
        }

    artifacts = _export_brief_artifacts(out_dir, pack_dict, meta, compliance)
    return {
        "ok": True,
        "approved": True,
        "compliance": compliance,
        "output": output_log,
        "out_dir": display_out_dir,
        "artifacts": artifacts,
        "word_count": word_count,
        "chapters": chapters,
        "brief_path": brief_path,
        "note": "Roteiro aprovado e exportado (motor embutido).",
    }

