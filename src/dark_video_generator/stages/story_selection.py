"""Seleção de história por evidência (etapa 0 do pipeline).

Lição do vídeo "Antigravity 2.0 EDIT my Entire YouTube Video"
(AndyNoCode, 2026-12-04): no Antigravity, use /browser para achar uma
história e compare as visualizações dela com os uploads recentes do
mesmo canal. Neste CLI, a tabela de visualizações é entrada HUMANA
(ninguém inventa view count aqui): o humano cola os números que viu
no YouTube e o módulo só ordena e pontua. Sem tabela, a etapa é
pulada — nunca há view count inventado.
"""

from __future__ import annotations

import json
from dataclasses import dataclass


@dataclass
class CandidateVideo:
    title: str
    views: int
    days_ago: int
    url: str = ""

    @property
    def views_per_day(self) -> float:
        """Visualizações por dia desde a publicação (recência embutida)."""
        return self.views / max(1, self.days_ago)


@dataclass
class RankedCandidate:
    candidate: CandidateVideo
    views_per_day: float
    score: float  # 0–1, normalizado pelo melhor da tabela
    rank: int


def load_candidates_table(path: str) -> dict:
    """Lê uma tabela JSON: {"channel": str, "videos": [{title, views, days_ago, url?}]}."""
    with open(path, encoding="utf-8") as f:
        data = json.load(f)
    if not isinstance(data, dict) or not isinstance(data.get("videos"), list):
        raise ValueError("a tabela precisa ser um objeto com a lista 'videos'")
    videos = []
    for i, item in enumerate(data["videos"]):
        if not isinstance(item, dict) or not str(item.get("title", "")).strip():
            raise ValueError(f"vídeo {i}: title é obrigatório")
        views = item.get("views")
        days = item.get("days_ago")
        if not isinstance(views, int) or views <= 0:
            raise ValueError(f"vídeo {i} ('{item.get('title')}'): views precisa ser inteiro > 0")
        if not isinstance(days, int) or days < 0:
            raise ValueError(f"vídeo {i} ('{item.get('title')}'): days_ago precisa ser inteiro >= 0")
        videos.append(
            CandidateVideo(
                title=str(item["title"]),
                views=views,
                days_ago=days,
                url=str(item.get("url", "")),
            )
        )
    if len(videos) < 3:
        raise ValueError("a tabela precisa de ao menos 3 vídeos recentes do canal (comparação exige amostra)")
    return {"channel": str(data.get("channel", "")), "videos": videos}


def score_candidates(videos: list[CandidateVideo]) -> list[RankedCandidate]:
    """Ordena por visualizações/dia e normaliza o score pelo melhor."""
    if len(videos) < 3:
        raise ValueError("comparação exige ao menos 3 vídeos")
    ranked = sorted(videos, key=lambda v: v.views_per_day, reverse=True)
    best = ranked[0].views_per_day
    return [
        RankedCandidate(candidate=v, views_per_day=v.views_per_day, score=v.views_per_day / best, rank=i + 1)
        for i, v in enumerate(ranked)
    ]


def select_story(videos: list[CandidateVideo]) -> tuple[RankedCandidate, str]:
    """Devolve o vencedor e o motivo (evidência, não palpite)."""
    ranked = score_candidates(videos)
    top = ranked[0]
    second = ranked[1]
    rationale = (
        f"'{top.candidate.title}' vence com {top.views_per_day:,.0f} views/dia, "
        f"{top.score / second.score:.1f}x o segundo colocado "
        f"('{second.candidate.title}', {second.views_per_day:,.0f} views/dia). "
        "Views/dia — não views totais — para não favorecer vídeo antigo."
    )
    return top, rationale
