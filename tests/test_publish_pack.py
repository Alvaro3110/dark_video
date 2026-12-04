"""Testes do estágio 7 — pacote de publicação."""

from __future__ import annotations

from dark_video_generator.stages.publish import (
    CHECKLIST_V01_V12,
    build_description,
    build_publish_pack,
    build_tags,
    build_title_options,
)

BANNED = ("você não vai acreditar", "chocante")


def test_descricao_traz_capitulos_e_bibliografia(pack):
    description = build_description(pack)
    for chapter in pack.chapters:
        assert chapter.title in description
    for entry in pack.bibliography:
        assert entry.author in description
        assert entry.reference in description
    assert pack.disclosure_text in description


def test_titulos_honestos_sem_clickbait(pack):
    titles = build_title_options(pack)
    assert len(titles) == 3
    for title in titles:
        assert title.strip()
        lowered = title.lower()
        assert not any(b in lowered for b in BANNED)


def test_publish_pack_tem_checklist_v01_v17(pack):
    publish_pack = build_publish_pack(pack)
    ids = [item["id"] for item in publish_pack["checklist"]]
    assert ids == [vid for vid, _ in CHECKLIST_V01_V12]
    assert len(ids) == 17  # V01–V17 (V17 em v0.1.3)
    assert ids[-2:] == ["V16", "V17"]
    assert publish_pack["ai_disclosure"] is True
    assert publish_pack["disclosure_text"] == pack.disclosure_text
    assert publish_pack["tags"]
    assert publish_pack["thumbnail_brief"]["texto"]


def test_tags_derivadas_do_pack(pack):
    tags = build_tags(pack)
    assert "documentário" in tags
    assert pack.story_arc in tags
    assert len(tags) <= 15
