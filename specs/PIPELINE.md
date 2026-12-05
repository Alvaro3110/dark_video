# PIPELINE — ordem dos estágios

> v0.5.0 — 2026-12-04. Diagnóstico de ambiente (`doctor`), motor embutido
> de brief fallback (`brief_builder`), geração visual cena a cena via Imagen 3 /
> Veo 2 (`visuals_gen`), fallback real Google Cloud TTS em `narrate`, mixagem
> automática de música com ducking em `muse_render` e orquestração completa
> ponta a ponta (`produce`). Ver `specs/PRODUCE.md`, `specs/PROVIDERS_REAL.md`,
> `specs/VISUALS_GEN.md`, `specs/BRIEF_FALLBACK.md` e `docs/ENV_SETUP.md`.
>
> v0.4.0 — 2026-12-04. Narração cena a cena (`narrate`, `specs/NARRATE.md`)
> e re-temporização automática pelas durações medidas via `ffprobe` (`retime`,
> `specs/RETIME.md`).
>
> v0.3.0 — 2026-12-04. Estágios utilitários do estudo @hollyfield.ia:
> transcrição local (`specs/WHISPER.md`), Shorts a partir do longo
> (`specs/SHORTS.md`), HyperFrames (`specs/HYPERFRAMES.md`), polimento de
> talking-head (`specs/TALKING_HEAD.md`), mapa de ritmo (`specs/RHYTHM.md`)
> e `docs/VIDEO_SKILLS.md`.
>
> v0.2.0 — 2026-12-04. Motion map (`specs/MOTION_MAP.md`), plano de SFX
> (`specs/SFX.md`), render manifest (`specs/MUSE_PROVIDER.md`) e SRT por
> palavra (`specs/RENDER.md` §5).
>
> v0.1.3 — 2026-12-04. Ledger de custos (`out/cost-ledger.jsonl`) e guardrail
> V17 (`docs/COSTS.md`).

| # | Estágio / Comando | Módulo | Entrada → Saída |
|---|---|---|---|
| — | Diagnóstico (`doctor`) | `stages/doctor.py` | `.env` + `providers.yaml` + ferramentas → relatório de prontidão (sem segredos, V02) |
| 0 | Seleção de história (opcional) | `stages/story_selection.py` | tabela JSON humana (views reais) → história vencedora por views/dia (`story-select`) |
| 0b | Fallback de roteiro (brief) | `stages/brief_builder.py` | brief (nicho, tese, ≥ 3 insights) → `Y01`–`Y16` e, com `approve=True`, `prompt-pack.json` v2.0 (`specs/BRIEF_FALLBACK.md`) |
| 1 | Ingestão e validação | `stages/ingest.py` | `prompt-pack.json` → `PromptPack` validado (recusa pack reprovado — V01/V06); lê o caderno `aprendizado.md` |
| 2 | Storyboard | `stages/storyboard.py` | cenas → 1 plano visual por cena + gatilhos de motion graphics (`out/storyboard.md`) |
| 2b | Motion map | `stages/motion_map.py` | storyboard → mapa de motion por cena com câmera (`motion-map.md`, `motion-map.json`; exige `motion-map --approve` ou `--approve-motion-map`) |
| 3 | Plano de narração | `stages/narration.py` + `stages/word_srt.py` | narração → chunks (máx. 2.500 chars) + SRT por frase + SRT por palavra ESTIMADO (`narracao.srt`, `narracao-palavras.srt` + `.NOTA.md`) |
| 3a | Síntese de narração (`narrate`) | `stages/narrate.py` | `PromptPack` → plano dry-run ou, com `--approve`, `narracao-cenaNN.mp3`/`.wav` via ElevenLabs → Google Cloud TTS → Piper (`specs/NARRATE.md`) |
| 3b | Transcrição local (`transcribe`) | `stages/whisper_transcribe.py` | áudio real → transcrição com timestamps por palavra (`faster-whisper` opcional; sem ele, falha claramente sem fingir) |
| 3c | Re-temporização (`retime`) | `stages/retime.py` | áudios por cena + `ffprobe` → 6 artefatos re-temporizados sem sobreposição de capítulos (`specs/RETIME.md`, V07) |
| 4 | Plano de visuais | `stages/visuals.py` + `stages/code_visuals.py` + `stages/broll.py` | storyboard → manifesto com licença + animações por código (`V16`) + checks `V15` (`visuais-plano.md`, `animacao-cena-XX.html`) |
| 4b | HyperFrames | `stages/hyperframes.py` | HTML autocontido (V16) → MP4 via Chromium headless + ffmpeg |
| 4c | Síntese de visuais (`generate-visuals`) | `stages/visuals_gen.py` | storyboard → `visuals-gen-plan.*` ou, com `--approve`, `cenaNN.png` (Imagen 3) / `cenaNN.mp4` (Veo 2) com V13, V14 (`--preview-only`), V19 (`--character-ref`) e retomada idempotente (`specs/VISUALS_GEN.md`) |
| 5 | Música e mix | `stages/music.py` | pack → manifesto de trilha original, alvo -14 LUFS |
| 5b | SFX | `stages/sfx.py` | motion map → plano de SFX por evento, pasta local primeiro (`sfx-plan.json`; −18 dB, nunca sobre a narração) |
| 5c | Render manifest | `stages/muse_render.py` | pack + storyboard + mapa + SFX + design → contrato `render-manifest.json` (`specs/MUSE_PROVIDER.md`) |
| 6 | Plano de montagem | `stages/assembly.py` | storyboard → script `ffmpeg-plano.sh` + `ffmetadata` + pré-visualização da abertura (plano, não executado) |
| 6a | Talking-head | `stages/talking_head.py` | gravação bruta → plano de polimento (silêncios, legendas, pulso de zoom) |
| 6b | Ritmo | `stages/rhythm.py` | vídeo de referência local → mapa de cortes (só números) aplicado à montagem |
| 6c | Montagem final (`muse-render`) | `stages/muse_render.py` | `render-manifest.json` + assets → validação (`V01/V06/V09/V13/V20`), ducking automático de música (`sidechaincompress`), `loudnorm` -14 LUFS, legendas queimadas e `video_final.mp4` (`--approve`) |
| 7 | Publicação | `stages/publish.py` | pack → `publish-pack.json` (títulos, descrição, checklist V01–V17) |
| 8 | Shorts | `stages/shorts.py` | vídeo longo + pack + SRT → Shorts 9:16 ≤ 60 s (`shorts --approve`) |
| 1–8 | Produção ponta a ponta (`produce`) | `stages/produce.py` | `PromptPack` → `produce-plan.*` (dry-run) ou execução retomável completa (`narrate` → `retime` → `visuals_gen` → `render-manifest` → `muse_render` → `shorts` opcional) (`specs/PRODUCE.md`) |

## Regras

- **Dry-run honesto por padrão:** `plan`, `narrate`, `generate-visuals`,
  `produce`, `render-manifest`, `muse-render`, `slides` e `shorts` nunca
  chamam APIs pagas nem montam MP4 sem `--approve`. A palavra `"gerado"`
  nunca é usada para saídas de dry-run.
- **Pré-voo de ambiente (`doctor`):** use `python -m dark_video_generator.cli doctor`
  (ou `doctor --strict`) antes de executar `--approve` para confirmar `.env`
  (`docs/ENV_SETUP.md`), `ffmpeg`/`ffprobe` e dependências sem expor chaves (V02).
- **Fluxo recomendado de produção real (v0.5.0):**
  1. `audit` e `plan` (ou `produce` sem `--approve`) para estimar custo e revisar o plano (V10/V17).
  2. `produce --preview-only --approve` (ou `generate-visuals --preview-only --approve`)
     para travar o estilo visual em até 3 cenas antes do vídeo inteiro (**V14**).
  3. `produce --approve --approve-motion-map` para narrar (`narrate` retomável),
     re-temporizar pelas durações reais do `ffprobe` (`retime`), sintetizar os
     visuais restantes (`visuals_gen` retomável), montar com ducking e `-14 LUFS`
     (`muse_render`) e, opcionalmente, cortar Shorts (`--with-shorts`).
  4. Alternativamente, cada estágio pode ser executado separado (`narrate` → `retime` → `generate-visuals` ou agente Muse → `render-manifest` → `muse-render --approve`).
- **Estilo (`--style`):** o preset de `config/styles.yaml` (padrão
  `documentary-illustrated`) é validado antes do pipeline e prefixado aos
  prompts de imagem (`specs/STYLES.md`). Estilo desconhecido = erro (saída 2).
- **Design do canal e aprendizado:** `--design <design.md>` fica acima do preset
  de estilo; `aprendizado.md` registra correções e regras ativas (`specs/APRENDIZADO.md`).
- **Skill de transcrições:** antes do roteiro, estudar 6 transcrições e destilar
  a skill (`specs/TRANSCRIPT_SKILL.md`).
- **SRT por palavra:** o `plan` emite `narracao-palavras.srt` estimado; o SRT
  medido sai de `word-srt` com áudio real e `faster-whisper` (`specs/RENDER.md` §5).
- **B-roll (V15):** toda cena inclui verificação humana registrada antes de
  publicar; no `produce` e `muse-render`, áudio nativo de clipes é sempre
  descartado quando há narração (V20).
- **Sem `--approve`, montagem e publicação ficam bloqueadas** (V09) e o CLI sai com 1.
- **Códigos de saída:** 0 sucesso · 1 validação/conformidade ou bloqueio · 2 erro de uso.
- **Custo** é estimado a partir de `config/providers.yaml` / `config/costs.yaml`
  e registrado em `out/cost-ledger.jsonl` (`docs/COSTS.md`).
