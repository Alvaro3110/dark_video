# AGENTS.md — Gerador de Vídeo Dark

> Instruções para qualquer agente que abrir este projeto no Antigravity.
> Leia `.antigravity/HARNESS.md` antes de escrever qualquer código.
> Este arquivo é só o resumo: o detalhe vive em `specs/` e `docs/`.

- **Projeto (v0.5.0):** Gerador de Vídeo Dark — Documentário Longo (Python, CLI).
  Consome prompt pack v2.0/v2.1 (do `dark-script-engine` ou do motor embutido
  `brief_builder.py`) e produz plano e MP4 final de ponta a ponta: diagnóstico
  (`doctor`), narração cena a cena (`narrate`), re-temporização por `ffprobe`
  (`retime`), visuais via Google Imagen 3 / Veo 2 (`generate-visuals`), fluxo
  unificado (`produce`) e montagem (`render-manifest.json` + `muse-render` com
  ducking). Ver `specs/PRD.md`, `specs/PRODUCE.md`, `specs/PROVIDERS_REAL.md`,
  `specs/VISUALS_GEN.md`, `specs/BRIEF_FALLBACK.md` e `docs/ENV_SETUP.md`.
- **Método:** uma fase por vez, spec-first, Gate provado, humano aprova.
  Prompts em `.antigravity/prompts/fase-00.md` … `fase-06.md`. Nunca pule
  de fase. **Swarm só para fase ampla que se divide em lanes sem colisão;
  tarefa pequena resolve com agente único** (ver `.antigravity/SWARM.md`).
- **Guardrails:** `.antigravity/GUARDRAILS.md` (V01–V20 + V18 proposta).
  Violação = Gate reprovado. Pack reprovado (`overall_passed=false`) ou sem divulgação de
  IA é recusado na ingestão (V01/V06).
- **Provedores e `.env` (`docs/ENV_SETUP.md`):** ElevenLabs é o provedor
  principal de narração (`specs/ELEVENLABS.md`, `specs/NARRATE.md`, chunks de
  2.500 chars, voz única V04, `narrate --approve`); fallback Google Cloud TTS
  (`providers/google_tts.py`) ou Piper local (`docs/PROVIDERS-LOCAIS.md`).
  Imagen 3 e Veo 2 usam `GOOGLE_API_KEY` (`generate-visuals`). Chaves só no
  `.env` — nunca no código, nos docs ou no chat (V02). O CLI Python nunca
  chama os modelos do Muse diretamente (`specs/MUSE_PROVIDER.md`).
- **UI web (v0.5.0):** uma tela em `web/` + `src/dark_video_generator/serve.py`
  (inclui `/api/env-status`, `/api/narrate`, `/api/produce` e fallback
  `/api/brief`) — ver `specs/UI.md`.
- **Dry-run honesto:** em dry-run nada é produzido de fato; só planos e
  estimativas. Nunca use a palavra "gerado" para saídas de dry-run.
- **Código:** `src/dark_video_generator/` — um módulo por estágio, máx.
  150 linhas por função, uma responsabilidade por função. Testes em `tests/`.
- **Nunca:** commitar segredo ou chave real; publicar automaticamente no
  YouTube; montar ou publicar sem `--approve` e revisão humana (V09);
  modificar `dark-script-engine` ou `ai-video-factory` (só leitura).
- **Docs:** atualizar `README.md`, `docs/CHANGELOG.md` e a spec afetada ao
  fim de cada fase — sem docs, a fase não fecha.
- **Pesquisa de produção (2026-12-04):** `docs/RESEARCH.md` e `docs/PRODUCTION_GUIDE.md`.
