"""Estágio 7 — pacote de publicação: títulos, descrição, tags, thumbnail.

Tudo honesto e derivado do prompt pack: a descrição traz capítulos e
bibliografia do pack, o texto de divulgação de IA e o checklist V01–V17
para re-conferir antes do upload. Nada aqui publica nada.
"""

from __future__ import annotations

from dark_video_generator.models import CostEstimate, PromptPack

NL = chr(10)

CHECKLIST_V01_V17 = [
    ('V01', 'Prompt pack aprovado (overall_passed=true) e sem lacunas nas cenas'),
    ('V02', 'Nenhuma chave de API no código, nos docs ou nos logs'),
    ('V03', 'Todos os visuais licenciados (domínio público ou originais)'),
    ('V04', 'Uma só voz de narrador por canal (ElevenLabs)'),
    ('V05', 'Vídeo único, não produção em massa (tese e estrutura próprias)'),
    ('V06', 'Divulgação de IA marcada no upload + texto de divulgação na descrição'),
    ('V07', 'Capítulos e SRT conferem com a narração'),
    ('V08', 'Só música original ou licenciada'),
    ('V09', 'Revisão humana feita antes da renderização e da publicação'),
    ('V10', 'Estimativa de custo conferida antes da produção real'),
    ('V11', 'Nenhuma persona de IA se passando por especialista em tema sensível'),
    ('V12', 'ffmpeg e renderização verificados (plano de montagem revisado)'),
    ('V13', 'Stills-first: Veo só para 1–2 planos de no máximo 8 s'),
    ('V14', 'Estilo visual travado com prévia de 3–5 imagens aprovada'),
    ('V15', 'Todo B-roll verificado no timestamp: o que está na tela, se combina com a narração, fonte/licença'),
    ('V16', 'Animações por código autocontidas e offline (sem asset externo)'),
    ('V17', 'Custo estimado dentro do orçamento (config/costs.yaml); se acima, --approve após revisar a estimativa'),
]
# Compatibilidade: os nomes antigos continuam apontando para a lista atual.
CHECKLIST_V01_V16 = CHECKLIST_V01_V17
CHECKLIST_V01_V12 = CHECKLIST_V01_V17

CLICKBAIT_BANNED = ('você não vai acreditar', 'chocante', 'impossível (não perca)')


def build_title_options(pack: PromptPack) -> list[str]:
    """Três opções honestas de título, cumpridas pelo vídeo."""
    base = pack.title.strip()
    return [
        base,
        f'{base} — explicado',
        f'O que a história de {pack.story_arc} ensina: {base}',
    ]


def build_description(pack: PromptPack) -> str:
    """Descrição do YouTube: resumo, capítulos, bibliografia, divulgação."""
    lines = [pack.title, '', pack.hook.strip(), '', 'Capítulos:']
    for chapter in pack.chapters:
        lines.append(f'{chapter.time} — {chapter.title}')
    lines.append('')
    lines.append('Fontes:')
    for entry in pack.bibliography:
        lines.append(f'- [{entry.tier}] {entry.author} ({entry.date}) — {entry.reference}')
    lines.append('')
    lines.append(pack.disclosure_text.strip())
    lines.append('')
    lines.append(
        'Este vídeo é educacional e não é recomendação de investimento. '
        'Consulte um profissional certificado antes de decidir.'
    )
    return NL.join(lines)


def build_tags(pack: PromptPack) -> list[str]:
    """Tags derivadas do pack (título, arco, tipo)."""
    tags = ['documentário', 'história', 'educação financeira', pack.story_arc]
    for word in pack.title.lower().replace(',', '').split():
        if len(word) > 4 and word not in tags:
            tags.append(word)
    return tags[:15]


def build_thumbnail_brief(pack: PromptPack) -> dict:
    """Brief da thumbnail: honesta, cumprida pelo vídeo, sem clickbait."""
    return {
        'texto': pack.title[:60],
        'imagem': 'Imagem sóbria do tema (licenciada ou original), sem rosto inventado',
        'regras': [
            'A thumbnail precisa ser cumprida pelo vídeo (V05).',
            'Sem texto sensacionalista e sem promessa que o vídeo não entrega.',
            'Sem reutilizar imagem de terceiros.',
        ],
    }


def build_publish_pack(
    pack: PromptPack,
    cost: CostEstimate | None = None,
) -> dict:
    """Pacote de publicação completo (dicionário serializável)."""
    return {
        'title_options': build_title_options(pack),
        'description': build_description(pack),
        'tags': build_tags(pack),
        'thumbnail_brief': build_thumbnail_brief(pack),
        'ai_disclosure': pack.ai_disclosure,
        'disclosure_text': pack.disclosure_text,
        'checklist': [
            {'id': vid, 'item': item, 'status': 'a confirmar pelo humano'}
            for vid, item in CHECKLIST_V01_V17
        ],
        'estimated_cost_usd': cost.cost_usd if cost else 0.0,
        'video_type': pack.video_type,
        'aspect': pack.aspect,
        'duration_min': pack.duration_min,
    }
