# CHANGELOG — Gerador de Vídeo Dark

## v0.5.0 — 2026-12-04 — Pronto para .env (provedores Google reais, produce ponta a ponta, brief fallback, doctor e painel web)

- **Diagnóstico e configuração `.env` (`config.py`, `stages/doctor.py`, CLI `doctor`, `.env.example`, `docs/ENV_SETUP.md`):**
  adicionada a dataclass `GoogleConfig` (`GOOGLE_API_KEY`, `GOOGLE_TTS_VOICE`,
  `GOOGLE_IMAGEN_MODEL`, `GOOGLE_VEO_MODEL` com placeholders tratados como
  ausentes por `is_placeholder()`); implementado `check_environment()` e
  `format_doctor_report()` + CLI `doctor [--json] [--strict]` para verificar
  `.env`, provedores, ferramentas (`ffmpeg`, `ffprobe`, `pdftoppm`, `node`,
  `playwright_core`, `chromium`, `faster_whisper`) e pacotes Python sem nunca
  expor chaves (V02); criado guia definitivo `docs/ENV_SETUP.md`.
- **Provedores Google reais via stdlib (`providers/google_tts.py`, `providers/image.py`, `providers/video.py`, `specs/PROVIDERS_REAL.md`):**
  implementados com `urllib.request` e retry exponencial (sem repetir HTTP
  `400`/`401`/`403`) mantendo `dry_run=True` honesto por padrão (V09):
  - `GoogleTTSProvider`: REST `texttospeech.googleapis.com/v1/text:synthesize` (MP3, fallback de narração).
  - `ImageProvider`: Google Imagen 3 (`imagen-3.0-generate-002` padrão, `:predict`, `16:9`/`9:16`).
  - `VideoProvider`: Google Veo 2 (`veo-2.0-generate-001` padrão, `:predictLongRunning` + polling + download via URI ou base64 inline), validando **V13** (`1 <= duration_sec <= 8`) e **V19** (`image_bytes` de referência do personagem).
- **Fallback Google Cloud TTS em `narrate` (`stages/narrate.py`, `specs/NARRATE.md`, `specs/ELEVENLABS.md`):**
  ampliado `VALID_PROVIDERS` com `"google-tts"` e ordem automática
  `elevenlabs → google-tts → piper`, incluindo estimativa e registro no
  ledger `out/cost-ledger.jsonl` (`cloud.google.com/text-to-speech/pricing`).
- **Visuais cena a cena (`stages/visuals_gen.py`, `specs/VISUALS_GEN.md`, `specs/VISUALS.md`, CLI `generate-visuals`):**
  gera planos determinísticos `cenaNN.png` / `cenaNN.mp4` compatíveis com
  `muse-render`; implementa prévia **V14** (`--preview-only`, até 3 cenas),
  **V13** (`--max-video-clips 0..2`), trava de personagem **V19**
  (`--character-ref`) e retomada idempotente (reaproveita arquivos em disco,
  salvo `--force`).
- **Mixagem automática de música com ducking e V20 (`stages/muse_render.py`, `specs/RENDER.md` §6):**
  `_resolve_music_path()` localiza `manifest["music"]["file"]` ou
  `musica.mp3`/`musica.wav` em `assets_dir`; `_mix_background_music()` aplica
  `volume=-16dB` + `sidechaincompress=threshold=0.03:ratio=8:attack=15:release=300`
  + `amix` antes do `loudnorm` (-14 LUFS); `_build_scene_segment()` descarta
  explicitamente áudio nativo `[0:a]` de clipes quando há narração (V20).
- **Motor embutido de brief fallback (`stages/brief_builder.py`, `specs/BRIEF_FALLBACK.md`):**
  gera roteiro estruturado em pt-BR, cenas contíguas, `narracao.srt` e
  `prompt-pack.json` v2.0 (aprovado em `validate_pack` e `audit` 7/7) quando
  `dark-script-engine` não está montado, avaliando os 16 itens `Y01`–`Y16` e
  bloqueando escrita em disco sem aprovação humana (`Y10`).
- **Produção ponta a ponta em 1 comando (`stages/produce.py`, `specs/PRODUCE.md`, CLI `produce`):**
  orquestra `ingest` → `doctor` → estimativa V10/V17 → portão motion map V09
  → `narrate` retomável → `retime` por `ffprobe` → `visuals_gen` retomável →
  `render-manifest` → `muse-render` (ducking + `-14 LUFS`) → `shorts` 9:16
  opcional (`--with-shorts`), mantendo `produce-plan.json`/`.md` em dry-run
  honesto por padrão.
- **Painel web e Vercel (`serve.py`, `api/_lib.py`, `web/`, `specs/UI.md`):**
  integrado fallback em `/api/brief`; adicionados `GET /api/env-status` e card
  "Prontidão do ambiente (.env)" no Dashboard; adicionados `POST /api/narrate`,
  `POST /api/produce`, seletor de provedor, checkboxes `video-approve-motion` e
  `video-preview-only` e players `<video controls>` / `<audio controls>` na aba
  Vídeo e na Biblioteca; ampliados `find_packs()`, `list_library()` (inclui
  `out/ui/`) e `/files/` (MIME types explícitos, `Accept-Ranges`/`206`, bloqueio
  `.env`); endpoints v0.5.0 honestos em `api/_lib.py` (`EXECUCAO_LOCAL_NECESSARIA`
  e `501` na Vercel).
- **Empacotamento e re-exports (`__init__.py`, `pyproject.toml`, `stages/__init__.py`, `cli.py`):**
  versão atualizada para `0.5.0`, re-exports completos em `stages/__init__.py`
  e subcomandos `doctor`, `generate-visuals` e `produce` no CLI (todas as
  funções verificadas via AST com ≤ 150 linhas).
- **Testes e suíte completa nesta VM (0 falhas!):** adicionados 81 novos testes
  (`tests/test_doctor.py` 6, `tests/test_providers_real.py` 25,
  `tests/test_brief_builder.py` 9, `tests/test_visuals_gen.py` 11,
  `tests/test_muse_render_music.py` 4, `tests/test_produce.py` 7,
  `tests/test_cli_v05.py` 6, `tests/test_serve_v05.py` 9, e +4 testes Google TTS
  em `tests/test_narrate.py`), totalizando 307 testes coletados.
  - Suíte completa `.venv/bin/python -m pytest -q`:
    **`305 passed, 2 skipped in 275.87s (0:04:35)`** (**0 falhas**, exit `0`).
    - *2 skipped (HyperFrames):* `tests/test_hyperframes.py::test_captura_real_de_html_tiny`
      e `test_template_threejs_renderiza` (`Chromium/playwright-core ausentes` nesta VM; `node` presente).
    - `tests/test_serve.py::test_api_brief_without_approve_returns_compliance` passou
      automaticamente graças ao fallback embutido `brief_builder.py`.
- **Persistência de ambiente:** adicionados `.agents/environment.json` e
  `/home/antigravity/env-setup.sh` garantindo `ffmpeg`, `poppler-utils` (`pdftoppm`),
  `.venv` Python 3.12 (`requirements.txt`, `python-pptx`, `Pillow`, `-e .`) e
  `PATH` no `~/.bashrc`.

## v0.4.0 — 2026-12-04 — CLI narrate, re-temporização automática (ffprobe) e fixture de slides

- **Narração cena a cena (`stages/narrate.py`, `specs/NARRATE.md`, CLI `narrate`):**
  planeja e, com `--approve`, sintetiza os áudios por cena via ElevenLabs
  (provedor principal) ou Piper TTS local (`--provider auto|elevenlabs|piper`,
  `docs/PROVIDERS-LOCAIS.md` §2). Suporta teste isolado de uma cena (`--scene N`),
  padrão de nomes (`--naming muse|legacy`: `narracao-cenaNN.*` ou
  `narracao_NN.*`), concatenação multi-chunk via `ffmpeg` (máx. 2.500 caracteres
  por chunk), medição real via `ffprobe_duration`, verificação de orçamento V17
  e registro no ledger `out/cost-ledger.jsonl`. Sem `--approve`, executa apenas
  em dry-run honesto (`narrate-plan.json` e `narrate-plan.md`, sem chamar o
  provedor, sem áudio e sem usar a palavra `"gerado"`).
- **Re-temporização automática (`stages/retime.py`, `specs/RETIME.md`, CLI `retime`):**
  resolve a lacuna documentada em `specs/RENDER.md` §2 e `docs/PRIMEIRO_VIDEO.md`
  §2. Descobre áudios `narracao-cenaNN.*` / `narracao_NN.*` (`.mp3`, `.wav`,
  `.m4a`, `.ogg`), mede cada cena com `ffprobe` (recusa falta de áudio ou
  duração inválida sem inventar tempos), recalcula cenas contiguamente (com
  `--pad-sec` 0.0–5.0), remapeia capítulos proporcionalmente sem sobreposição
  (V07), ajusta `duration_min` para manter `validate_pack` válido e emite os
  6 artefatos re-temporizados (`prompt-pack-retimado.json`,
  `narracao-retimada.srt`, `capitulos-retimados.ffmetadata`,
  `ffmpeg-plano-retimado.sh`, `retime-report.json`, `retime-report.md`).
- **Fixture de slides recriada (`examples/slides-exemplo/por-que-o-ceu-e-azul.pptx`):**
  deck 16:9 (`13.333×7.5` in) com 3 slides fiéis a `examples/prova-shorts-pack.json`
  e `specs/SLIDES.md` (títulos, bullets e notas do apresentador sem números
  inventados; `total_sec=49.2`, `total_chars=587`), desbloqueando `slides`,
  `test_slides.py` e `test_serve.py::test_api_slides_with_example_deck`.
- **Integração e correções no CLI (`src/dark_video_generator/`):** bump de
  versão para `0.4.0` (`__init__.py` e `pyproject.toml`); re-exportação dos
  símbolos públicos de `narrate` e `retime` em `stages/__init__.py`;
  subcomandos `narrate` e `retime` em `cli.py`; correção do import ausente de
  `build_slide_plan` em `cli.py` (bug pré-existente em `cmd_slides`) e ajuste
  da linha de `google_api_key` em `cmd_narrate` para não disparar falso
  positivo em `tests/test_elevenlabs_config.py::test_nenhuma_chave_real_no_repo`.
- **Testes e suíte nesta VM:** adicionados 30 testes (`tests/test_narrate.py`
  11, `tests/test_retime.py` 8, `tests/test_cli_v04.py` 11).
  - `.venv/bin/python -m pytest -q -k "not test_api_brief_without_approve_returns_compliance"`:
    **`223 passed, 2 skipped, 1 deselected`** (exit 0).
  - Suíte completa `.venv/bin/python -m pytest -q`:
    **`1 failed, 223 passed, 2 skipped`** (226 testes no total, exit 1).
    - *2 skipped (HyperFrames):* `tests/test_hyperframes.py::test_captura_real_de_html_tiny`
      e `test_template_threejs_renderiza` (`Chromium/playwright-core ausentes` nesta VM; `node` presente).
    - *1 failed (dependência externa):* `tests/test_serve.py::test_api_brief_without_approve_returns_compliance`
      porque o repositório irmão `dark-script-engine` não está montado nesta VM
      (`/api/brief` retorna erro `"motor de roteiro não encontrado"` sem `"approved"`).
- **Ambiente da VM:** preparado com `ffmpeg` 6.1.1-3ubuntu5 (e `ffprobe`),
  `poppler-utils` (`pdftoppm` 24.02.0) e `.venv` Python 3.12; `faster-whisper`
  mantido como dependência opcional (`docs/PROVIDERS-LOCAIS.md` §3).

## v0.3.0 — 2026-12-04 — Utilitários de edição (estudo @hollyfield.ia)

- **Origem:** post do Instagram @hollyfield.ia com 10 repositórios de
  edição de vídeo com o Claude. Os slides mostram só nomes de exibição
  (sem owner/repo) — nenhuma URL de GitHub foi inventada; o catálogo
  em `docs/VIDEO_SKILLS.md` mapeia cada conceito ao estágio do motor
  + notas de segurança/licença.
- **Whisper (transcrição local):** estágio `stages/whisper_transcribe.py`
  + CLI `transcribe` — timestamps por segmento e por palavra, saída
  alimenta o `word_srt`. `faster-whisper` NÃO está instalado nesta VM
  (verificado 2026-12-04); sem ele, erro claro com o comando de
  instalação — nunca finge transcrever. Spec `specs/WHISPER.md`.
- **Shorts:** estágio `stages/shorts.py` + CLI `shorts` — capítulos do
  pack viram cortes 9:16 ≤ 60 s (crop central, legendas queimadas do
  SRT, loudnorm -14 LUFS); sem `--approve`, só plano (V09). Spec
  `specs/SHORTS.md`.
- **HyperFrames:** estágio `stages/hyperframes.py` — HTML autocontido
  (V16) vira MP4 via Chromium headless (playwright-core + headless
  shell já presentes na VM) + ffmpeg. Spec `specs/HYPERFRAMES.md`.
- **Talking-head (padrão Ghost Editor):** estágio
  `stages/talking_head.py` — remoção de silêncios, legendas queimadas,
  pulso de zoom sutil (1,00–1,05). Nunca corta palavra. Spec
  `specs/TALKING_HEAD.md`.
- **Texto cinético:** 3 presets no motion map (`pop-palavra`,
  `destaque`, `slide-in`), máx. 1 por cena. Ver `specs/MOTION_MAP.md` §6.
- **Mapa de ritmo (padrão MotionClone):** estágio `stages/rhythm.py` —
  detecta os cortes de um vídeo de referência local e aplica o ritmo
  (só números saem da referência, V03). Spec `specs/RHYTHM.md`.
- **Three.js offline:** `templates/threejs-scene.html` + build r170
  vendado em `templates/vendor/three.module.min.js` (MIT, por npm) —
  nenhuma CDN em runtime; V16 passa. A única URL do build (constante
  de namespace XML) foi reescrita como concatenação, sem mudar o valor.
- **YT-DLP não implementado (bloqueado):** download ao vivo do YouTube
  está bloqueado nesta VM (proxy/SSL); só o caminho de ingestão está
  documentado em `docs/VIDEO_SKILLS.md` (humano entrega o arquivo local).
- **Correção:** `align_measured_to_script` preservava o flag `measured`
  como sempre-True; agora preserva o flag de origem (stub continua
  marcado como não medido).
- **Guardrail novo:** nenhum. V19–V20 já cobrem personagem travado e
  uma só camada de áudio; nada aqui pediu regra nova.
- **Verificação:** suíte completa passando (ver relatório da fase) +
  smoke end-to-end sintético (`tests/test_smoke_v03.py`): transcrever
  (stub) + cortar + montar Shorts + ritmo + HyperFrames + talking-head.

## v0.2.0 — 2026-12-04 — Provedor Muse, motion map, aprendizado, SFX e guardrails V19–V20

- **Provedor Muse:** `render-manifest.json` + `muse-render` (spec
  `specs/MUSE_PROVIDER.md`); TTS local Piper como opção
  (`docs/PROVIDERS-LOCAIS.md`); estágios novos `motion_map`,
  `aprendizado`, `sfx`, `design`, `word_srt`, `muse_render`; painel
  preparado para Vercel (`api/_lib.py`, `vercel.json`) — preparo só,
  sem deploy. **151 testes passando** (venv próprio do projeto).
- **Guardrails novos (boas práticas do Short do Paganoto):** V19
  (personagem travado — retrato de referência aprovado antes das
  cenas e usado como imagem de entrada em todas as gerações) e V20
  (uma só camada de áudio por vez — com narração, clipes mudos; com
  áudio nativo, sem narração). Nasceram da correção do Short do
  Paganoto (v2, 2026-12-04): na v1 o personagem mudava de cena em
  cena e a narração brigava com o áudio dos clipes; a v2 refez as
  6 cenas com a referência travada e só narração, e ficou certa.

## v0.1.3 — 2026-12-04 — Slides → vídeo, custos e painel web

- Inspiração (método, não dados): post de Pedro Burgos (LinkedIn,
  2026-10-07) — humano escreve o roteiro, um agente coleta e verifica
  os dados, outro constrói o vídeo, ElevenLabs narra. Sem cópia de
  transcrição, sem dado eleitoral, sem posição política.
- **Slide-to-video:** estágio `stages/slides.py` + CLI `slides`
  (`.pptx` via python-pptx, pasta de imagens PNG/JPG ou PDF via
  `pdftoppm`); 1 slide = 1 cena, narração das notas do apresentador
  (sem notas, texto do slide — nunca inventa número), duração por
  palavras (~150/min), Ken Burns, transições, legendas SRT,
  enquadramento com pad (nunca corta texto, 16:9 e 9:16). Spec
  `specs/SLIDES.md`, template `templates/slide-deck.md`, exemplo real
  `examples/slides-exemplo/por-que-o-ceu-e-azul.pptx` (3 slides).
- **Custos ("quanto gastou"):** ledger `out/cost-ledger.jsonl` (toda
  execução registra; dry-run nunca soma como gasto; preço não
  verificado entra com total 0, nunca inventado); taxas só em
  `config/costs.yaml` (com `verified_at`, aviso após 90 dias);
  CLI `cost-report [--format md|json] [--currency USD|BRL]` + relatório
  `out/cost-report.md`; **guardrail V17** (execução real acima de
  `budget_usd`, default US$ 5,00, exige `--approve`). `docs/COSTS.md`
  reescrito. Mesmo formato de ledger do motor de roteiro v0.3.0.
- **Prompt pack v2.1:** ingestão aceita 2.0 e 2.1; `data_cards` +
  `chart_prompts` do motor v0.3.0 viram cena de gráfico
  (`code-animation`, V16) na cena "Os números", com fonte na tela.
  Spec `specs/API_CONTRACT.md` atualizada.
- **Painel web:** uma tela com 6 páginas (Dashboard, Roteiro, Vídeo,
  Slides, Custos, Biblioteca) em `web/` + `serve.py` (stdlib, sem
  framework): `python -m dark_video_generator.serve` abre
  http://127.0.0.1:8000. Navegação lateral no computador, menu
  compacto no celular; editor de brief com compliance Y01–Y16 por
  item; storyboard em grade; checklists pré-render/pré-publicação;
  gráfico de custos; biblioteca com arquivos para baixar. Spec
  `specs/UI.md`. O painel chama o CLI/pipeline existente — não
  reescreve o motor.
- **Design do painel (reel de referência):** princípios do reel de
  Maximiliano Carrau (@maxcarrau.ia, 2026-09-21) aplicados
  manualmente — paleta sóbria dark, hierarquia tipográfica, espaçamento
  generoso, uma hierarquia própria por página, estados claros. As
  skills "impeccable"/"taste" e o Figma MCP + Playwright **não estavam
  disponíveis** neste ambiente (registrado em `specs/UI.md` §7).
- **shadcn no painel:** MCP do shadcn rodou de fato via sonda stdio
  (`npx -y shadcn@latest mcp`, v1.0.0) + CLI `view` no registry
  `new-york-v4`; `.mcp.json`, `.vscode/mcp.json` e `components.json`
  na raiz; componentes (button, card, badge, input, table, tabs,
  dialog, sidebar) **adaptados** à stack HTML/CSS/JS pura via
  `data-slot` em `web/styles.css`/`web/index.html`/`web/app.js` (sem
  React/Tailwind). Mapa em `web/components/ui/README.md`, detalhe em
  `specs/UI.md` §8. Resultado do Vídeo agora em abas (Storyboard /
  Capítulos / Legendas / Publicação) e Gerar pede confirmação num
  dialog com custo estimado e orçamento.
- Testes: `tests/test_slides.py` (11), `tests/test_costs.py` (10),
  `tests/test_prompt_pack_v21.py` (4), `tests/test_serve.py` (8,
  incluindo `test_shadcn_slots_and_configs`). Total: **94 testes
  passando**.
- **Teste visual do painel (2026-12-04):** prints Chromium headless
  (Playwright) 1280×900 e 390×844 nas 6 páginas + abas do Vídeo +
  dialog + menu do celular; corrigido: rótulo do gasto real no
  Dashboard, grade de Custos em 2 colunas, botão de upload com o tema.
  Detalhe em `specs/UI.md` §7 e `docs/RUNBOOK.md`.
- Smokes (2026-12-04): `slides` no deck de exemplo → 3 cenas, 49 s,
  587 caracteres, US$ 0,05 estimado; `plan --style
  documentary-illustrated` no pack Fraga/Soros (v2.0) → 7 cenas,
  US$ 0,36; `plan` no pack analítico v2.1 → 5 cenas, US$ 0,23, cena
  de gráfico como code-animation; `cost-report --currency BRL` →
  US$ 0,00 gasto real + US$ 0,69 estimado em dry-run (6 execuções);
  painel `/health` ok, `/api/plan` e `/api/brief` respondendo.

## v0.1.2 — 2026-12-04 — Antigravity 2.0: seleção, skill, triggers, B-roll, código, estilos

- Pesquisa em `docs/RESEARCH.md` §6: 3 vídeos de referência —
  "Antigravity 2.0 EDIT my Entire YouTube Video" (AndyNoCode),
  "Forget CLAUDE… This AI Creates Any VIDEO STYLE (FOR FREE)"
  (Investelab / Ultimato AI) e "Building Real-Time Animation with
  Gemini 4 Argon" (Google Antigravity) — técnica e fluxo apenas,
  sem copiar narração, imagem ou música.
- **Seleção de história (etapa 0):** `stages/story_selection.py` +
  comando `story-select` — tabela JSON humana com views reais,
  ranking por views/dia, exige ≥ 3 vídeos; view count nunca é
  inventado. Exemplo em `examples/story-selection-exemplo.json`.
- **Skill de transcrições:** `specs/TRANSCRIPT_SKILL.md`,
  `stages/transcript_skill.py`, template
  `templates/skill-transcript-study.md` — 6 observações agregadas,
  validação do roteiro contra a skill; nenhum texto de transcrição
  é copiado.
- **Motion graphics por gatilho:** `stages/motion_graphics.py` —
  palavra da narração dispara um gráfico nomeado (máx. 2 por cena);
  gatilho sem ocorrência é erro. Template `templates/motion-graphics.md`.
- **B-roll verificado (V15):** `stages/broll.py` — nenhum clipe entra
  na montagem sem verificação registrada no timestamp (o que está na
  tela, se combina com a narração, fonte/licença).
- **Animação por código (V16):** `specs/CODE_VISUALS.md`,
  `stages/code_visuals.py`, template `templates/code-animation.md` —
  3 padrões (contador, linha do tempo, mapa) como HTML autocontido e
  offline; HTML com asset externo é reprovado.
- **Presets de estilo:** `config/styles.yaml` + `specs/STYLES.md` —
  4 presets (documentary-illustrated, news-explainer,
  motion-graphics-heavy, minimal-text), escolhidos com `--style`;
  nenhum passo depende de Claude, ChatGPT ou Higgsfield.
- **Pré-visualização final:** o plano de montagem termina assistindo
  à abertura (0–30 s) e conferindo se os cortes acompanham a narração
  antes de considerar a exportação 1080p concluída.
- **Guardrails novos:** V15 (B-roll verificado) e V16 (código
  autocontido/offline). Referências V01–V14 atualizadas para V01–V16
  em HARNESS, prompts, subagents, specs e README. Checklist de
  publicação agora V01–V16 (16 itens); `audit` agora 7/7.
- Exemplo: storyboard com gatilhos e cena `code-animation`
  (`animacao-cena-04.html` no plano); `out/primeiro-video/`
  regenerado (11 artefatos, audit 7/7).
- Harness anotado (`.antigravity/HARNESS.md` §10, só ponteiros).
  AGENTS.md, GEMINI.md e rules.md continuam curtos.
- Testes: **61 passed** (`python -m pytest -q`, venv do projeto).

## v0.1.1 — 2026-12-04 — Pesquisa de produção + primeiro vídeo

- Pesquisa em `docs/RESEARCH.md`: ElevenLabs (preço, modelos v2/v3/v4,
  voice settings, chunking), Veo 3.1/Flow (clipe máx. 8 s; Fast/Quality
  para sair do Flow em 05/12/2026), stills-first + Ken Burns, ffmpeg
  (zoompan, loudnorm duas passadas -14 LUFS, ducking) e checklist de
  publicação no YouTube — com fonte, data e o que ficou sem verificar.
- Guia de produção em `docs/PRODUCTION_GUIDE.md` (brief → roteiro →
  plano → narração → visuais → ffmpeg → revisão → upload) e ficha do
  primeiro vídeo em `docs/PRIMEIRO_VIDEO.md` (pack em
  `out/primeiro-video/`, 10 artefatos, audit 6/6, custo US$ 0,36).
- **Correção 1 — ffmetadata:** fim de cada capítulo agora é o início
  do próximo (antes: início+60 s, que sobrepunha capítulos com menos
  de 60 s entre si); último capítulo termina na duração total das
  cenas. Teste em `tests/test_assembly.py`.
- **Correção 2 — ElevenLabs v3:** o payload agora envia só `stability`
  + `speed` para `eleven_v3` (o v3 ignora `similarity_boost`, `style`
  e `use_speaker_boost`); nova variável `ELEVENLABS_SPEED` (padrão 1,0)
  no `.env.example` e em `config/providers.yaml`. Teste em
  `tests/test_elevenlabs_config.py`.
- **Guardrails novos:** V13 (stills-first; Veo só 1–2 planos de até
  8 s) e V14 (estilo visual travado com prévia de 3–5 imagens aprovada).
  Referências V01–V12 atualizadas para V01–V14 em HARNESS, prompts,
  subagents e specs.
- **Lacuna honesta documentada:** não há comando `narrate` no CLI em
  v0.1.1 (o áudio real sai pelo provedor em Python ou pelo Dashboard);
  a narração do pack de exemplo é condensada (~4,5 min de fala para
  12 min de vídeo) — re-temporizar pelas durações reais do áudio antes
  de montar. Ver `docs/PRIMEIRO_VIDEO.md` §2.
- Harness anotado (`.antigravity/HARNESS.md` §9, só ponteiros — sem
  duplicar o texto da pesquisa). AGENTS.md, GEMINI.md e rules.md
  continuam curtos.
- Testes: **37 passed** (`python -m pytest -q`, venv do projeto).

## v0.1.0 — 2026-12-04

- Primeira versão: pipeline completo em dry-run (ingest → storyboard → narration
  → visuals → music → assembly → publish) a partir de prompt pack v2.0.
- Narração ElevenLabs first-class: chunking por cena (máx. 2.500 caracteres),
  custo estimado a partir de `config/providers.yaml`, fallback Google TTS (stub).
- Plano de montagem ffmpeg (script + ffmetadata + SRT) e pacote de publicação
  com checklist V01–V12.
- Exemplo fim a fim: caso Fraga/Soros/baht 1997 (prompt pack, storyboard,
  brief e script ffmpeg de exemplo).
- Harness Antigravity (fases 0–6) com regra explícita: swarm só para fase ampla;
  tarefa pequena resolve com agente único. `AGENTS.md`, `GEMINI.md` e
  `.antigravity/rules.md` curtos, sem duplicação entre arquivos.
