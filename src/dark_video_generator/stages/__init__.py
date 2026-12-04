"""Estágios do pipeline, em ordem fixa.

ingest → storyboard → narration → visuals → music → assembly → publish
"""

from __future__ import annotations

from dark_video_generator.stages.aprendizado import (
    add_correction,
    load_notebook,
    new_notebook,
    notebook_to_markdown,
    promote_correction,
    save_notebook,
)
from dark_video_generator.stages.assembly import (
    assembly_plan_markdown,
    build_assembly_script,
    build_ffmetadata,
    check_ffmpeg,
)
from dark_video_generator.stages.broll import build_broll_checks, validate_broll_checks
from dark_video_generator.stages.code_visuals import build_code_animation, is_self_contained
from dark_video_generator.stages.design import design_to_markdown, load_design, parse_design, validate_design
from dark_video_generator.stages.ingest import PackValidationError, load_pack, validate_pack
from dark_video_generator.stages.motion_graphics import detect_graphic_triggers, validate_graphic_triggers
from dark_video_generator.stages.motion_map import (
    build_motion_map,
    motion_map_from_dict,
    motion_map_to_dict,
    motion_map_to_json,
    motion_map_to_markdown,
    validate_motion_map,
)
from dark_video_generator.stages.muse_render import (
    build_render_manifest,
    load_manifest,
    manifest_to_json,
    render_video,
    run_muse_render,
    validate_assets,
)
from dark_video_generator.stages.music import music_manifest
from dark_video_generator.stages.narration import (
    chunk_narration,
    generate_srt,
    narration_plan_markdown,
)
from dark_video_generator.stages.publish import build_publish_pack
from dark_video_generator.stages.sfx import build_sfx_plan, sfx_plan_to_json, sfx_plan_to_markdown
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
from dark_video_generator.stages.word_srt import (
    align_measured_to_script,
    build_word_srt,
    estimate_word_timings,
    transcribe_word_timings,
    word_srt_note,
)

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
    "build_motion_map",
    "motion_map_to_dict",
    "motion_map_from_dict",
    "motion_map_to_json",
    "motion_map_to_markdown",
    "validate_motion_map",
    "build_sfx_plan",
    "sfx_plan_to_json",
    "sfx_plan_to_markdown",
    "load_notebook",
    "new_notebook",
    "notebook_to_markdown",
    "add_correction",
    "promote_correction",
    "save_notebook",
    "load_design",
    "parse_design",
    "validate_design",
    "design_to_markdown",
    "estimate_word_timings",
    "transcribe_word_timings",
    "align_measured_to_script",
    "build_word_srt",
    "word_srt_note",
    "build_render_manifest",
    "manifest_to_json",
    "load_manifest",
    "validate_assets",
    "render_video",
    "run_muse_render",
    "Slide",
    "SlidePlan",
    "build_slide_plan",
    "parse_deck",
    "slide_plan_to_ffmpeg",
    "slide_plan_to_json",
    "slide_plan_to_markdown",
    "slide_plan_to_srt",
]
