# GEMINI.md — Gerador de Vídeo Dark

> Resumo executivo lido pelo Antigravity em toda sessão. Regras completas em `.antigravity/HARNESS.md`, `GUARDRAILS.md` e `SWARM.md` — leia os três antes de escrever código. Em conflito, vale o HARNESS.

## O que é

Gerador de Vídeo Dark — Documentário Longo (Python, CLI, v0.5.0): transforma um prompt pack v2.0/v2.1 (do `dark-script-engine` ou do motor embutido `brief_builder.py`) no plano e no MP4 final de um documentário longo (10–12 min, 16:9) ou Shorts (60 s, 9:16). Inclui diagnóstico (`doctor`), narração (`narrate` com ElevenLabs, Google TTS ou Piper), re-temporização via `ffprobe` (`retime`), visuais reais via Google Imagen 3 / Veo 2 (`generate-visuals`), produção em 1 comando (`produce`), painel web (`serve.py`) e fluxo Muse (`render-manifest.json` + `muse-render --approve` com ducking). Guia de setup: `docs/ENV_SETUP.md`. Em dry-run, só planos e estimativas — nada é produzido de fato.

## Mapa do projeto

- `AGENTS.md` — resumo para agentes. `.antigravity/` — HARNESS, GUARDRAILS
  (V01–V20 + V18 proposta), SWARM, rules, prompts `fase-00.md` … `fase-06.md`, subagents.
- `specs/` — fonte da verdade (PRD, PIPELINE, PRODUCE, PROVIDERS_REAL,
  VISUALS_GEN, BRIEF_FALLBACK, ELEVENLABS, NARRATE, RETIME, VISUALS, RENDER,
  YOUTUBE_PUBLISH, DATA_MODEL, API_CONTRACT, STYLES, CODE_VISUALS,
  TRANSCRIPT_SKILL, MUSE_PROVIDER, MOTION_MAP, SFX, APRENDIZADO, UI). Se não está em `specs/`, não implementa.
- `src/dark_video_generator/` — `pipeline.py`, `cli.py`, `config.py`, `serve.py`,
  `providers/` (ElevenLabs principal, Google TTS/Imagen/Veo reais via `GOOGLE_API_KEY`, Piper local opcional),
  `stages/` (7 estágios + `doctor`, `brief_builder`, `narrate`, `retime`, `visuals_gen`, `produce`, `muse_render`, `slides`, `shorts`). `config/providers.yaml` — taxas e limites (com `verified_at`).
- `examples/` — brief, prompt pack v2.0 válido (Fraga/Soros 1997), storyboard,
  script ffmpeg (plano), slides `.pptx`. `templates/` — storyboard, narração, checklists.
- `docs/` — ENV_SETUP, CHANGELOG, RUNBOOK, ELEVENLABS_SETUP, COSTS, RESEARCH,
  PRODUCTION_GUIDE, PRIMEIRO_VIDEO. `tests/` — pytest.

## Como trabalhar aqui

1. **Uma fase por vez, spec-first, Gate provado, humano aprova.** Fases 0–6.
2. **Swarm só para fase ampla** em lanes sem colisão; tarefa pequena = agente
   único (ver `.antigravity/SWARM.md`). Nunca duas fases no mesmo `/swarm`.
3. Só avance de fase com `APROVADO FASE X`. Sem `/swarm`, execute em sequência:
   Implementer → Reviewer → Docs, e declare cada passo.

## Regras que nunca podem ser quebradas

- Pack reprovado ou sem divulgação de IA é recusado (V01/V06); sem `--approve`,
  montagem e publicação ficam bloqueadas (V09); motion map não aprovado
  bloqueia o `muse-render --approve` e o `produce --approve`.
- Chaves (`ELEVENLABS_API_KEY`, `GOOGLE_API_KEY`) só no `.env` (nunca no código,
  docs ou chat); uma só voz de narrador por canal (V02/V04); custo estimado antes de produzir (V10).
- Só visuais licenciados e só música original ou licenciada (V03/V08); nada de
  persona de IA como especialista em tema sensível (V11).
- Dry-run honesto: nunca afirmar produção em dry-run; nunca usar "gerado" para saídas de dry-run.
