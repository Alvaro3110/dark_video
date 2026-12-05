# Gerador de Vídeo Dark — Documentário Longo

Transforma um **prompt pack v2.0/v2.1** do dark-script-engine (ou do motor
embutido de fallback) no plano completo e no vídeo final de um documentário
longo (10–12 min, 16:9) ou Shorts (60 s, 9:16): storyboard, narração
**ElevenLabs** (provedor principal, com fallback **Google Cloud TTS** e
**Piper** local), visuais reais via **Google Imagen 3 / Veo 2** (ou provedor
Muse), mixagem de música com ducking e pacote de publicação.

> **Status: v0.5.0 — pronto para produção ponta a ponta assim que o `.env` for preenchido.**
> Dry-run honesto continua sendo o padrão: sem `--approve`, nada é gasto nem
> produzido de fato (só planos, manifestos e estimativas). Veja o passo a
> passo rápido em `docs/ENV_SETUP.md`.

## Destaques da v0.5.0

- **Diagnóstico do ambiente (`doctor`):** verifica `.env`, chaves, provedores,
  `ffmpeg`/`ffprobe` e dependências sem expor segredos (V02).
- **Produção ponta a ponta (`produce`):** 1 comando do `prompt-pack.json` ao
  `video_final.mp4` (`narrate` retomável → `retime` via `ffprobe` →
  `generate-visuals` retomável → `render-manifest` → `muse-render` com
  ducking e `-14 LUFS` → Shorts 9:16 opcionais com `--with-shorts`).
- **Provedores Google reais (stdlib):** **Google Imagen 3** (`providers/image.py`),
  **Google Veo 2** (`providers/video.py`, com V13 ≤ 8 s e trava de personagem
  V19) e **Google Cloud TTS** (`providers/google_tts.py` como fallback de
  narração em `narrate`).
- **Visuais cena a cena (`generate-visuals`):** prévia V14 (`--preview-only`,
  até 3 cenas), V19 (`--character-ref`) e retomada idempotente.
- **Mixagem automática de música com ducking (`muse-render`):** aplica
  `sidechaincompress` sob a narração antes do `loudnorm` em duas passadas,
  preservando V20 (áudio nativo de clipes descartado).
- **Motor embutido de brief (`stages/brief_builder.py`):** gera roteiro,
  compliance `Y01`–`Y16` e `prompt-pack.json` v2.0 no painel web mesmo sem o
  repositório irmão `dark-script-engine` montado.

## Formato-alvo

Longo 10–12 min, 1920x1080, narração pt-BR a ~150 palavras/min, capítulos a
cada ~60 s, arco Pessoa contra Sistema. Exemplo incluído: o caso Fraga/Soros/
baht 1997 (estrutura do vídeo de referência — sem copiar narração, imagem ou
música dele). O detalhe do produto está em `specs/PRD.md`; o pipeline, em
`specs/PIPELINE.md`; o guia do `.env`, em `docs/ENV_SETUP.md`.

## Como rodar

```bash
python3 -m venv .venv && source .venv/bin/activate
pip install -r requirements.txt && pip install -e .
cp .env.example .env   # preencha só no .env — nunca versione chaves reais (ver docs/ENV_SETUP.md)

# Verificar prontidão do .env, provedores e ferramentas (sem expor segredos)
python -m dark_video_generator.cli doctor
python -m dark_video_generator.cli doctor --strict

# Escolher a história por evidência (tabela humana de views — etapa 0)
python -m dark_video_generator.cli story-select --table examples/story-selection-exemplo.json

# Plano completo em dry-run (sem chave), com preset de estilo
python -m dark_video_generator.cli plan --pack examples/prompt-pack-exemplo.json --out out/ --style documentary-illustrated

# Estimativa de custo ElevenLabs, auditoria e checagens
python -m dark_video_generator.cli cost-estimate --pack examples/prompt-pack-exemplo.json
python -m dark_video_generator.cli audit --pack examples/prompt-pack-exemplo.json
python -m dark_video_generator.cli check-providers
python -m dark_video_generator.cli check-ffmpeg

# v0.5.0 — produção ponta a ponta (dry-run por padrão; --approve executa)
python -m dark_video_generator.cli produce --pack examples/prompt-pack-exemplo.json --out out/meu-video
# Prévia visual V14 (até 3 cenas) e produção completa com motion map aprovado + Shorts
python -m dark_video_generator.cli produce --pack examples/prompt-pack-exemplo.json --out out/meu-video --preview-only --approve
python -m dark_video_generator.cli produce --pack examples/prompt-pack-exemplo.json --out out/meu-video --approve --approve-motion-map --with-shorts

# Visuais isolados (Imagen 3 / Veo 2; dry-run por padrão)
python -m dark_video_generator.cli generate-visuals --pack examples/prompt-pack-exemplo.json --out out/visuais --preview-only

# Narração cena a cena e re-temporização automática (specs/NARRATE.md, specs/RETIME.md)
python -m dark_video_generator.cli narrate --pack examples/prompt-pack-exemplo.json --out out/narracao
python -m dark_video_generator.cli narrate --pack examples/prompt-pack-exemplo.json --out out/narracao --scene 1 --approve
python -m dark_video_generator.cli narrate --pack examples/prompt-pack-exemplo.json --out out/narracao --approve
python -m dark_video_generator.cli retime --pack examples/prompt-pack-exemplo.json --audio-dir out/narracao --out out/retimado

# Provedor Muse: manifesto e montagem real com ducking opcional (specs/MUSE_PROVIDER.md, specs/RENDER.md)
python -m dark_video_generator.cli render-manifest --pack examples/prompt-pack-exemplo.json --out out/muse --style documentary-illustrated
python -m dark_video_generator.cli muse-render --manifest out/muse/render-manifest.json --assets-dir out/muse/assets --out out/muse/final --approve

# Utilitários de edição (specs/WHISPER.md, specs/SHORTS.md)
python -m dark_video_generator.cli transcribe --audio narracao.mp3 --out out/transcricao --text-file roteiro.txt
python -m dark_video_generator.cli shorts --video longo.mp4 --pack examples/prompt-pack-exemplo.json --srt out/narracao.srt --out out/shorts --approve

# Testes
python -m pytest -q
```

Códigos de saída: 0 sucesso · 1 validação/conformidade ou bloqueio (sem
`--approve`) · 2 erro de uso. Mensagens em pt-BR.

## ElevenLabs e provedores (resumo)

Narração principal: chunking por cena (máx. 2.500 caracteres por chunk, corte
em fronteira de frase), voz única por canal (V04), custo estimado antes de
produzir (`narrate`), fallback **Google Cloud TTS** (`providers/google_tts.py`)
e **Piper TTS** local opcional (`docs/PROVIDERS-LOCAIS.md`). Setup completo em
`docs/ENV_SETUP.md` e `docs/ELEVENLABS_SETUP.md`, detalhe técnico em
`specs/ELEVENLABS.md`, `specs/NARRATE.md` e `specs/PROVIDERS_REAL.md`, custos
em `docs/COSTS.md`. Pesquisa de produção em `docs/RESEARCH.md`, guia passo a
passo em `docs/PRODUCTION_GUIDE.md`, painel web em `specs/UI.md` e ficha do
primeiro vídeo em `docs/PRIMEIRO_VIDEO.md` (pack em `out/primeiro-video/`).

## Painel web (v0.5.0) — prefere tela a terminal?

```bash
python -m dark_video_generator.serve   # abre http://127.0.0.1:8000 no navegador
```

Uma tela com 6 páginas: **Dashboard** (visão geral, **Prontidão do ambiente
(.env)** via `/api/env-status`, custos do mês, bloqueados), **Roteiro** (editor
do brief com fallback embutido `Y01`–`Y16`), **Vídeo** (pack, estilo, provedor,
Planejar, Auditar, **Narrar (áudio)** e **Produzir vídeo (MP4)** com checkboxes
V09/V14 e player `<video>`), **Slides** (deck → vídeo com prévia), **Custos**
(por vídeo/provedor, orçamento, gráfico) e **Biblioteca** (projetos feitos,
players `<video>`/`<audio>` inline e download com `Accept-Ranges`). Detalhe em
`specs/UI.md`. Dry-run por padrão; nada é gasto sem aprovação explícita.

## Estrutura

```
dark-video-generator/
├── AGENTS.md / GEMINI.md / COMO_ABRIR_NO_ANTIGRAVITY.md / .env.example
├── .antigravity/        # HARNESS, GUARDRAILS (V01–V20 + V18 proposta), SWARM, rules, prompts, subagents
├── specs/               # fonte da verdade (PRD, PIPELINE, PRODUCE, PROVIDERS_REAL, VISUALS_GEN, BRIEF_FALLBACK, NARRATE, RETIME, UI, ...)
├── config/styles.yaml   # 4 presets de estilo (só Antigravity, sem Claude/ChatGPT/Higgsfield)
├── src/dark_video_generator/
│   ├── pipeline.py / cli.py / config.py / models.py / serve.py
│   ├── providers/       # elevenlabs, google_tts (real), image (Imagen 3), video (Veo 2), piper_tts (local opcional)
│   ├── stages/          # 7 estágios + doctor, brief_builder, narrate, retime, visuals_gen, muse_render, produce, slides, shorts
│   └── observability/   # logging, cost, cost_ledger, metrics
├── config/providers.yaml  # taxas e limites (com verified_at)
├── examples/ / templates/ / docs/ / tests/
```

## Projetos relacionados (só leitura — não modificar)

- `~/workspace/dark-script-engine/` — motor de roteiro (origem do prompt pack v2.0; opcional em v0.5.0 graças ao `brief_builder.py`).
- `~/workspace/ai-video-factory/` — padrão híbrido de provedores espelhado aqui.

## O que NÃO fazer

- Não colocar chaves reais no código, nos docs, nos testes ou no chat.
- Não afirmar produção em dry-run; não usar "gerado" para saídas de dry-run.
- Não publicar automaticamente no YouTube nem montar sem revisão humana (V09).
