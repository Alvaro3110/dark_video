# Gerador de Vídeo Dark — Documentário Longo

Transforma um **prompt pack v2.0** do dark-script-engine no plano completo de
um documentário longo (10–12 min, 16:9) ou Shorts (60 s, 9:16): storyboard,
narração **ElevenLabs** (provedor principal), visuais licenciados, música
original, montagem ffmpeg e pacote de publicação.

> **Status: v0.4.0, dry-run honesto por padrão.** Em dry-run, nada é produzido de fato:
> só planos, manifestos e estimativas. A produção real (`generate`, `narrate`,
> `muse-render`, `shorts`) exige configuração aplicável e aprovação humana (`--approve`).
> Nada aqui afirma que um vídeo foi renderizado sem execução aprovada.

## Formato-alvo

Longo 10–12 min, 1920x1080, narração pt-BR a ~150 palavras/min, capítulos a
cada ~60 s, arco Pessoa contra Sistema. Exemplo incluído: o caso Fraga/Soros/
baht 1997 (estrutura do vídeo de referência — sem copiar narração, imagem ou
música dele). O detalhe do produto está em `specs/PRD.md`; o pipeline, em
`specs/PIPELINE.md`.

## Como rodar

```bash
python3 -m venv .venv && source .venv/bin/activate
pip install -r requirements.txt && pip install -e .
cp .env.example .env   # preencha só no .env — nunca versione chaves reais

# Escolher a história por evidência (tabela humana de views — etapa 0)
python -m dark_video_generator.cli story-select --table examples/story-selection-exemplo.json

# Plano completo em dry-run (sem chave), com preset de estilo
python -m dark_video_generator.cli plan --pack examples/prompt-pack-exemplo.json --out out/ --style documentary-illustrated

# Estimativa de custo ElevenLabs e verificação de ferramentas
python -m dark_video_generator.cli cost-estimate --pack examples/prompt-pack-exemplo.json
python -m dark_video_generator.cli check-providers
python -m dark_video_generator.cli check-ffmpeg

# Auditoria do pack
python -m dark_video_generator.cli audit --pack examples/prompt-pack-exemplo.json

# Pipeline completo — só após revisar o plano e com aprovação humana
python -m dark_video_generator.cli generate --pack examples/prompt-pack-exemplo.json --out out/ --approve

# v0.4.0 — narração cena a cena e re-temporização automática (specs/NARRATE.md, specs/RETIME.md)
# Plano de narração em dry-run (sem chave, nenhum áudio é produzido)
python -m dark_video_generator.cli narrate --pack examples/prompt-pack-exemplo.json --out out/narracao
# Teste de 1 cena e síntese completa (exigem --approve + chave ElevenLabs ou PIPER_VOICE_MODEL)
python -m dark_video_generator.cli narrate --pack examples/prompt-pack-exemplo.json --out out/narracao --scene 1 --approve
python -m dark_video_generator.cli narrate --pack examples/prompt-pack-exemplo.json --out out/narracao --approve
# Re-temporizar cenas, capítulos (V07), SRT e plano ffmpeg pelas durações medidas via ffprobe
python -m dark_video_generator.cli retime --pack examples/prompt-pack-exemplo.json --audio-dir out/narracao --out out/retimado

# v0.2.0 — provedor Muse: manifesto e montagem real (specs/MUSE_PROVIDER.md)
python -m dark_video_generator.cli render-manifest --pack examples/prompt-pack-exemplo.json --out out/muse --style documentary-illustrated
python -m dark_video_generator.cli muse-render --manifest out/muse/render-manifest.json --assets-dir out/muse/assets --out out/muse/final --approve

# v0.3.0 — utilitários de edição (estudo @hollyfield.ia, ver docs/VIDEO_SKILLS.md)
# Transcrição local com timestamps por palavra (precisa de faster-whisper instalado)
python -m dark_video_generator.cli transcribe --audio narracao.mp3 --out out/transcricao --text-file roteiro.txt
# Vídeo longo vira Shorts 9:16 (dry-run = só plano; --approve corta com ffmpeg)
python -m dark_video_generator.cli shorts --video longo.mp4 --pack examples/prompt-pack-exemplo.json --srt out/narracao.srt --out out/shorts --approve

# Testes
python -m pytest -q
```

Códigos de saída: 0 sucesso · 1 validação/conformidade ou bloqueio (sem
`--approve`) · 2 erro de uso. Mensagens em pt-BR.

## ElevenLabs (resumo)

Narração principal: chunking por cena (máx. 2.500 caracteres por chunk, corte
em fronteira de frase), voz única por canal, custo estimado antes de produzir
(`narrate`), fallback Google TTS e Piper TTS local opcional (`docs/PROVIDERS-LOCAIS.md`).
Setup em `docs/ELEVENLABS_SETUP.md`, detalhe em `specs/ELEVENLABS.md` e
`specs/NARRATE.md`, custos em `docs/COSTS.md`. Pesquisa de produção em
`docs/RESEARCH.md`, guia passo a passo em `docs/PRODUCTION_GUIDE.md`, painel
web em `specs/UI.md` e ficha do primeiro vídeo em `docs/PRIMEIRO_VIDEO.md`
(pack em `out/primeiro-video/`).

## Painel web (introduzido em v0.1.3) — prefere tela a terminal?

```bash
python -m dark_video_generator.serve   # abre http://127.0.0.1:8000 no navegador
```

Uma tela com 6 páginas: **Dashboard** (visão geral, custos do mês, bloqueados),
**Roteiro** (editor do brief + compliance Y01–Y16 por item), **Vídeo** (pack,
estilo, storyboard em grade, capítulos, legendas, checklists), **Slides**
(deck → vídeo com prévia), **Custos** (por vídeo/provedor, orçamento, gráfico)
e **Biblioteca** (projetos feitos, arquivos para baixar). No computador a
navegação é lateral; no celular, menu compacto (☰) e páginas em uma coluna.
Detalhe em `specs/UI.md`. O painel chama o CLI/pipeline existente — não
reescreve o motor. Dry-run por padrão; nada é gasto sem aprovação explícita.

## Estrutura

```
dark-video-generator/
├── AGENTS.md / GEMINI.md / COMO_ABRIR_NO_ANTIGRAVITY.md
├── .antigravity/        # HARNESS, GUARDRAILS (V01–V20 + V18 proposta), SWARM, rules, prompts, subagents
├── specs/               # fonte da verdade (PRD, PIPELINE, ELEVENLABS, NARRATE, RETIME, MUSE_PROVIDER, ...)
├── config/styles.yaml   # 4 presets de estilo (só Antigravity, sem Claude/ChatGPT/Higgsfield)
├── src/dark_video_generator/
│   ├── pipeline.py / cli.py / config.py / models.py / serve.py
│   ├── providers/       # elevenlabs, piper_tts (local opcional), google_tts (fallback), image, video (stubs)
│   ├── stages/          # ingest → storyboard → narration → visuals → music → assembly → publish (+ narrate, retime, muse_render, slides, shorts)
│   └── observability/   # logging, cost, cost_ledger, metrics
├── config/providers.yaml  # taxas e limites (com verified_at)
├── examples/ / templates/ / docs/ / tests/
```

## Projetos relacionados (só leitura — não modificar)

- `~/workspace/dark-script-engine/` — motor de roteiro (origem do prompt pack v2.0).
- `~/workspace/ai-video-factory/` — padrão híbrido de provedores espelhado aqui.

## O que NÃO fazer

- Não colocar chaves reais no código, nos docs, nos testes ou no chat.
- Não afirmar produção em dry-run; não usar "gerado" para saídas de dry-run.
- Não publicar automaticamente no YouTube nem montar sem revisão humana (V09).
