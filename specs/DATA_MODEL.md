# DATA_MODEL — modelos

> v0.1.0 — 2026-12-04. Código em `src/dark_video_generator/models.py`.
> O contrato de entrada/saída está em `specs/API_CONTRACT.md`.

## 1. Entrada — PromptPack (v2.0)

Campos do prompt pack, sem invenção: `version`, `engine`, `title`,
`video_type` (`long`|`shorts`|`documentary`), `duration_min`, `aspect`,
`story_arc`, `narration`, `hook`, `chapters[]`, `bibliography[]`,
`visual_direction`, `scenes[]`, `ai_disclosure`, `disclosure_text`,
`sources[]`, `compliance{overall_passed, variation_score}`.

- `Chapter{time, title, start_sec}` · `BibliographyEntry{id, author, date, reference, tier}`
  (`tier`: academic|official|book|press|other).
- `Scene{start_sec, end_sec, narration, visual_direction, broll_prompts[]}`.
- `total_seconds` = fim da última cena; `total_chars` = tamanho da narração.

## 2. Derivados (produzidos pelo pipeline, em memória ou em `out/`)

- `StoryboardScene{scene_index, start_sec, end_sec, visual_type, image_prompt,
  license_note, duration_sec, transition, narration_excerpt}`.
- `NarrationChunk{index, scene_index, text, char_count, estimated_sec, start_sec,
  voice_id, model_id}` — no máximo 2.500 caracteres (ver `specs/ELEVENLABS.md`).
- `CostEstimate{provider, model_id, total_chars, estimated_minutes,
  rate_per_1000_chars_usd, cost_usd, verified_at, note}`.
- `StageResult{stage, status, detail, estimated_cost_usd}` e
  `PipelineResult{stages, provider_name, estimated_cost_usd, dry_run, blocked, artifacts}`.
