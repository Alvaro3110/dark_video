"""Estágios do pipeline, em ordem fixa.

ingest → storyboard → narration → visuals → music → assembly → publish
"""

from __future__ import annotations

from dark_video_generator.stages.assembly import (
    assembly_plan_markdown,
    build_assembly_script,
    build_ffmetadata,
    check_ffmpeg,
)
from dark_video_generator.stages.broll import build_broll_checks, validate_broll_checks
from dark_video_generator.stages.code_visuals import build_code_animation, is_self_contained
from dark_video_generator.stages.ingest import PackValidationError, load_pack, validate_pack
from dark_video_generator.stages.motion_graphics import detect_graphic_triggers, validate_graphic_triggers
from dark_video_generator.stages.music import music_manifest
from dark_video_generator.stages.narration import (
    chunk_narration,
    generate_srt,
    narration_plan_markdown,
)
from dark_video_generator.stages.publish import build_publish_pack
from dark_video_generator.stages.slides import (
    Slide,
    SlidePlan,
    build_slide_plan,
    parse_deck,
    slide_plan_to_ffmpeg,
    slide_plan_to_json,
    slide_plan_to_markdown,
    slide_plan_to_srt,
)
from dark_video_generator.stages.story_selection import load_candidates_table, score_candidates, select_story
from dark_video_generator.stages.storyboard import build_storyboard, storyboard_to_markdown
from dark_video_generator.stages.transcript_skill import distil_skill, validate_script_against_skill
from dark_video_generator.stages.visuals import plan_visuals, visuals_plan_markdown

__all__ = [
    "PackValidationError",
    "load_pack",
    "validate_pack",
    "build_storyboard",
    "storyboard_to_markdown",
    "chunk_narration",
    "generate_srt",
    "narration_plan_markdown",
    "plan_visuals",
    "visuals_plan_markdown",
    "music_manifest",
    "build_assembly_script",
    "build_ffmetadata",
    "check_ffmpeg",
    "assembly_plan_markdown",
    "build_publish_pack",
    "detect_graphic_triggers",
    "validate_graphic_triggers",
    "build_code_animation",
    "is_self_contained",
    "build_broll_checks",
    "validate_broll_checks",
    "load_candidates_table",
    "score_candidates",
    "select_story",
    "distil_skill",
    "validate_script_against_skill",
    "Slide",
    "SlidePlan",
    "build_slide_plan",
    "parse_deck",
    "slide_plan_to_ffmpeg",
    "slide_plan_to_json",
    "slide_plan_to_markdown",
    "slide_plan_to_srt",
]
