# AGENTS.md — Gerador de Vídeo Dark

> Instruções para qualquer agente que abrir este projeto no Antigravity.
> Leia `.antigravity/HARNESS.md` antes de escrever qualquer código.
> Este arquivo é só o resumo: o detalhe vive em `specs/` e `docs/`.

- **Projeto (v0.4.0):** Gerador de Vídeo Dark — Documentário Longo (Python, CLI).
  Consome prompt pack v2.0/v2.1 do dark-script-engine e produz o plano completo
  de um documentário (storyboard, narração ElevenLabs, visuais, música,
  montagem ffmpeg, pacote de publicação), narração cena a cena (`narrate`),
  re-temporização por `ffprobe` (`retime`) e, com o provedor Muse (v0.2.0),
  o vídeo pronto: `render-manifest.json` + `muse-render`. Ver `specs/PRD.md`,
  `specs/NARRATE.md`, `specs/RETIME.md` e `specs/MUSE_PROVIDER.md`.
- **Método:** uma fase por vez, spec-first, Gate provado, humano aprova.
  Prompts em `.antigravity/prompts/fase-00.md` … `fase-06.md`. Nunca pule
  de fase. **Swarm só para fase ampla que se divide em lanes sem colisão;
  tarefa pequena resolve com agente único** (ver `.antigravity/SWARM.md`).
- **Guardrails:** `.antigravity/GUARDRAILS.md` (V01–V20 + V18 proposta).
  Violação = Gate reprovado. Pack reprovado (`overall_passed=false`) ou sem divulgação de
  IA é recusado na ingestão (V01/V06).
- **ElevenLabs é o provedor principal de narração** (ver `specs/ELEVENLABS.md`
  e `specs/NARRATE.md`): chunking de 2.500 caracteres, voz única por canal,
  custo estimado antes de produzir (`narrate` dry-run por padrão; `--approve`
  sintetiza). Chave só no `.env` — nunca no código, nos docs ou no chat.
  Piper é o TTS local opcional (ver `docs/PROVIDERS-LOCAIS.md`); o CLI
  Python nunca chama os modelos do Muse diretamente — a mídia do agente
  entra pelo `render-manifest.json` (ver `specs/MUSE_PROVIDER.md`).
- **UI web (v0.1.3):** uma tela em `web/` + `src/dark_video_generator/serve.py` — ver `specs/UI.md`.
- **Dry-run honesto:** em dry-run nada é produzido de fato; só planos e
  estimativas. Nunca use a palavra "gerado" para saídas de dry-run.
- **Código:** `src/dark_video_generator/` — um módulo por estágio, máx.
  150 linhas por função, uma responsabilidade por função. Testes em `tests/`.
- **Nunca:** commitar segredo ou chave real; publicar automaticamente no
  YouTube; montar ou publicar sem `--approve` e revisão humana (V09);
  modificar `dark-script-engine` ou `ai-video-factory` (só leitura).
- **Docs:** atualizar `README.md`, `docs/CHANGELOG.md` e a spec afetada ao
  fim de cada fase — sem docs, a fase não fecha.
- **Pesquisa de produção (2026-12-04):** `docs/RESEARCH.md` (o que foi
  verificado e o que falta conferir; §6: Antigravity 2.0 — 3 vídeos);
  guia em `docs/PRODUCTION_GUIDE.md`.
