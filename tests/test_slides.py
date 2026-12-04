"""Testes do slide-to-video (v0.1.3)."""

import re
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "src"))

from dark_video_generator.stages import slides  # noqa: E402

ROOT = Path(__file__).resolve().parents[1]
EXAMPLE_DECK = ROOT / "examples" / "slides-exemplo" / "por-que-o-ceu-e-azul.pptx"


def test_parse_example_deck_one_scene_per_slide():
    parsed = slides.parse_deck(str(EXAMPLE_DECK))
    assert len(parsed) == 3
    assert parsed[0].title == "Por que o céu é azul"
    assert parsed[0].notes.startswith("A luz do Sol parece branca")
    assert parsed[1].title == "O espalhamento de Rayleigh"
    assert all(s.source == "pptx" for s in parsed)


def test_narration_uses_notes_not_invented_text():
    parsed = slides.parse_deck(str(EXAMPLE_DECK))
    narration = slides.narration_for_slide(parsed[0])
    assert "arco-íris" in narration
    assert "espalha a luz azul" in narration
    # Sem notas, a narração é só o texto do slide.
    slide = slides.Slide(index=1, title="Título", bullets=["primeiro ponto", "segundo ponto"])
    assert slides.narration_for_slide(slide) == "Título. primeiro ponto. segundo ponto"


def test_no_invented_numbers():
    slide = slides.Slide(index=1, title="O céu é azul", bullets=["a luz se espalha", "sem números aqui"])
    narration = slides.narration_for_slide(slide)
    assert not re.search(r"\d", narration), "slide sem números não pode gerar número na narração"


def test_duration_from_word_count():
    assert slides.words_to_seconds(150) == 60.0
    assert slides.words_to_seconds(75) == 30.0
    assert slides.words_to_seconds(1) == slides.MIN_SCENE_SEC


def test_build_slide_plan_scenes_and_total():
    parsed = slides.parse_deck(str(EXAMPLE_DECK))
    plan = slides.build_slide_plan(parsed, aspect="16:9")
    assert len(plan.scenes) == 3
    assert plan.scenes[0].start_sec == 0
    assert plan.scenes[1].start_sec == plan.scenes[0].end_sec
    assert plan.total_sec == plan.scenes[-1].end_sec
    assert plan.total_chars == sum(len(s.narration) for s in plan.scenes)
    assert all(s.duration_sec >= slides.MIN_SCENE_SEC for s in plan.scenes)


def test_framing_9x16_pads_never_crops():
    parsed = slides.parse_deck(str(EXAMPLE_DECK))
    plan = slides.build_slide_plan(parsed, aspect="9:16")
    assert "pad=1080:1920" in plan.framing_filter
    assert "force_original_aspect_ratio=decrease" in plan.framing_filter
    assert "crop" not in plan.framing_filter
    ffmpeg = slides.slide_plan_to_ffmpeg(plan)
    assert "pad=1080:1920" in ffmpeg
    assert "FontSize=12" in ffmpeg  # lição do vídeo do consórcio


def test_framing_16x9():
    parsed = slides.parse_deck(str(EXAMPLE_DECK))
    plan = slides.build_slide_plan(parsed, aspect="16:9")
    assert "pad=1920:1080" in plan.framing_filter


def test_srt_one_entry_per_slide():
    parsed = slides.parse_deck(str(EXAMPLE_DECK))
    plan = slides.build_slide_plan(parsed, aspect="16:9")
    srt = slides.slide_plan_to_srt(plan)
    assert srt.count("-->") == 3
    assert "Por que o céu é azul" not in srt  # SRT é narração, não título


def test_parse_images_folder(tmp_path):
    from PIL import Image

    for i in range(2):
        Image.new("RGB", (100, 60), color="white").save(tmp_path / f"slide-{i + 1}.png")
    parsed = slides.parse_deck(str(tmp_path))
    assert len(parsed) == 2
    assert parsed[0].image_path.endswith("slide-1.png")
    assert parsed[0].source == "images"


def test_parse_deck_rejects_unknown_format(tmp_path):
    bad = tmp_path / "deck.txt"
    bad.write_text("não é deck", encoding="utf-8")
    try:
        slides.parse_deck(str(bad))
    except ValueError as exc:
        assert "não suportado" in str(exc)
    else:
        raise AssertionError("formato desconhecido deveria falhar")


def test_build_slide_plan_rejects_bad_aspect():
    parsed = slides.parse_deck(str(EXAMPLE_DECK))
    try:
        slides.build_slide_plan(parsed, aspect="4:3")
    except ValueError as exc:
        assert "aspect inválido" in str(exc)
    else:
        raise AssertionError("aspecto inválido deveria falhar")
