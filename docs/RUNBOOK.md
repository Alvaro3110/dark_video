# RUNBOOK — operação e smoke check

> Como rodar, testar e verificar o projeto. Detalhe de cada área em `specs/`.

## 1. Setup

```bash
python3 -m venv .venv && source .venv/bin/activate
pip install -r requirements.txt && pip install -e .
cp .env.example .env   # preencha só no .env — nunca versione chaves reais
```

## 2. Testes

```bash
python -m pytest -q
```

## 3. Comandos do dia a dia

```bash
python -m dark_video_generator.cli doctor
python -m dark_video_generator.cli doctor --strict
python -m dark_video_generator.cli plan --pack examples/prompt-pack-exemplo.json --out out/
python -m dark_video_generator.cli audit --pack examples/prompt-pack-exemplo.json
python -m dark_video_generator.cli cost-estimate --pack examples/prompt-pack-exemplo.json
python -m dark_video_generator.cli narrate --pack examples/prompt-pack-exemplo.json --out out/narracao
python -m dark_video_generator.cli narrate --pack examples/prompt-pack-exemplo.json --out out/narracao --scene 1 --approve
python -m dark_video_generator.cli narrate --pack examples/prompt-pack-exemplo.json --out out/narracao --approve
python -m dark_video_generator.cli retime --pack examples/prompt-pack-exemplo.json --audio-dir out/narracao --out out/retimado
python -m dark_video_generator.cli generate-visuals --pack examples/prompt-pack-exemplo.json --out out/visuais --preview-only
python -m dark_video_generator.cli generate-visuals --pack examples/prompt-pack-exemplo.json --out out/visuais --preview-only --approve
python -m dark_video_generator.cli produce --pack examples/prompt-pack-exemplo.json --out out/producao
python -m dark_video_generator.cli produce --pack examples/prompt-pack-exemplo.json --out out/producao --approve --approve-motion-map
python -m dark_video_generator.cli slides --deck examples/slides-exemplo/por-que-o-ceu-e-azul.pptx --out out/slides-exemplo
python -m dark_video_generator.cli cost-report --currency BRL
python -m dark_video_generator.cli check-providers
python -m dark_video_generator.cli check-ffmpeg
# só após revisar o plano:
python -m dark_video_generator.cli generate --pack examples/prompt-pack-exemplo.json --out out/ --approve
```

Painel web (v0.5.0 — inclui Prontidão `.env`, Narrar, Produzir MP4 e fallback de roteiro):

```bash
python -m dark_video_generator.serve   # abre http://127.0.0.1:8000
```

## 4. Smoke check (2026-12-04, VM — ffmpeg 6.1.1, dry-run, sem chave)

### v0.5.0 — prontidão .env, provedores reais e produce (2026-12-04)

Ambiente desta VM: `.venv` Python 3.12, `ffmpeg` 6.1.1-3ubuntu5, `poppler-utils`
(`pdftoppm` 24.02.0), `node` presente; `faster-whisper`, `Chromium` e
`playwright-core` opcionais ausentes; `dark-script-engine` ausente (motor
embutido `brief_builder.py` ativo como fallback); `.env` ausente (dry-run honesto).
Diretórios temporários `/tmp/v05-doc-*` foram removidos ao final dos smokes.

```text
$ .venv/bin/python -m dark_video_generator.cli --version
dark-video-generator 0.5.0
exit=0

$ .venv/bin/python -m dark_video_generator.cli doctor
Diagnóstico de ambiente — Gerador de Vídeo Dark
Arquivo .env: ausente (copie com: cp .env.example .env)

Provedores:
  - [FALTA] ElevenLabs (modelo: eleven_multilingual_v2, voz configurada: não)
  - [FALTA] Google TTS (voz: pt-BR-Neural2-B)
  - [FALTA] Google Imagen (modelo: imagen-3.0-generate-002)
  - [FALTA] Google Veo (modelo: veo-2.0-generate-001)
  - [OPCIONAL] Piper TTS local (sem chave; defina PIPER_VOICE_MODEL)

Ferramentas externas:
  - [OK] ffmpeg
  - [OK] ffprobe
  - [OK] pdftoppm
  - [OK] node
  - [OPCIONAL] playwright_core
  - [OPCIONAL] chromium
  - [OPCIONAL] faster_whisper

Pacotes Python:
  - [OK] pyyaml
  - [OK] python_pptx
  - [OK] pillow

Motor de roteiro (brief):
  - dark-script-engine externo: não encontrado
  - motor embutido (fallback): disponível

Veredito de prontidão:
  - Narração: PENDENTE
  - Visuais: PENDENTE
  - Renderização (ffmpeg + ffprobe): PRONTO
  - Produção completa: INCOMPLETO
Pendências para produção completa: ELEVENLABS_API_KEY, ELEVENLABS_VOICE_ID, GOOGLE_API_KEY
Variáveis recomendadas no .env: ELEVENLABS_API_KEY, ELEVENLABS_VOICE_ID, GOOGLE_API_KEY

Como configurar o .env (nunca versione nem exponha chaves no código):
  1. cp .env.example .env
  2. Preencha no arquivo .env as variáveis: ELEVENLABS_API_KEY, ELEVENLABS_VOICE_ID e GOOGLE_API_KEY.
  3. Rode novamente o diagnóstico para confirmar a prontidão.
exit=0

$ .venv/bin/python -m dark_video_generator.cli doctor --strict
(...)
Veredito de prontidão:
  - Narração: PENDENTE
  - Visuais: PENDENTE
  - Renderização (ffmpeg + ffprobe): PRONTO
  - Produção completa: INCOMPLETO
Pendências para produção completa: ELEVENLABS_API_KEY, ELEVENLABS_VOICE_ID, GOOGLE_API_KEY
exit=1

$ .venv/bin/python -m dark_video_generator.cli generate-visuals --pack examples/prompt-pack-exemplo.json --out /tmp/v05-doc-visuals
Plano de visuais pronto (dry-run): Como Armínio Fraga e George Soros apostaram contra o baht da Tailândia em 1997
  Estilo: documentary-illustrated · Proporção: 16:9
  Ativos planejados: 7 (7 imagem(ns), 0 vídeo(s))
  Plano JSON: /tmp/v05-doc-visuals/visuals-gen-plan.json
  Plano Markdown: /tmp/v05-doc-visuals/visuals-gen-plan.md
Nenhuma imagem ou vídeo foi produzido (dry-run).
exit=0

$ .venv/bin/python -m dark_video_generator.cli generate-visuals --pack examples/prompt-pack-exemplo.json --out /tmp/v05-doc-visuals-preview --preview-only
Plano de visuais pronto (dry-run): Como Armínio Fraga e George Soros apostaram contra o baht da Tailândia em 1997
  Estilo: documentary-illustrated · Proporção: 16:9
  Modo prévia (V14): até 3 cenas (3 tarefa(s))
  Ativos planejados: 3 (3 imagem(ns), 0 vídeo(s))
  Plano JSON: /tmp/v05-doc-visuals-preview/visuals-gen-plan.json
  Plano Markdown: /tmp/v05-doc-visuals-preview/visuals-gen-plan.md
Nenhuma imagem ou vídeo foi produzido (dry-run).
exit=0

$ .venv/bin/python -m dark_video_generator.cli produce --pack examples/prompt-pack-exemplo.json --out /tmp/v05-doc-produce
Plano de produção completa (dry-run): Como Armínio Fraga e George Soros apostaram contra o baht da Tailândia em 1997
  Estilo: documentary-illustrated · Provedor pedido: auto
  Custo estimado de narração: US$ 0.36 (orçamento V17: US$ 5.00)
  Prontidão (.env): narração=PENDENTE, visuais=PENDENTE, render=OK, produção completa=INCOMPLETO
  Pendências no .env / ambiente: ELEVENLABS_API_KEY, ELEVENLABS_VOICE_ID, GOOGLE_API_KEY
  Plano JSON: /tmp/v05-doc-produce/produce-plan.json
  Plano Markdown: /tmp/v05-doc-produce/produce-plan.md
Nenhum áudio, imagem ou vídeo foi produzido (dry-run).
exit=0
```

Suíte pytest completa nesta VM (v0.5.0, 2026-12-04 — **0 falhas**):

```text
$ .venv/bin/python -m pytest -q
........................................................................ [ 23%]
.....................ss................................................. [ 46%]
........................................................................ [ 70%]
........................................................................ [ 93%]
...................                                                      [100%]
305 passed, 2 skipped in 275.87s (0:04:35)
exit=0
```

Nota da suíte completa (307 testes coletados):
- `305 passed`: todos os testes do motor, CLI (`v0.2`–`v0.5`), `doctor`, provedores reais Google (`google-tts`, `image`, `video`), `brief_builder`, `narrate`, `retime`, `visuals_gen`, `muse_render` (incluindo ducking de música e V20), `produce`, `slides`, `shorts`, painel web (`serve.py` / `api/_lib.py`) e configuração/segurança (V02) passaram.
- `2 skipped`: `tests/test_hyperframes.py::test_captura_real_de_html_tiny` e `test_template_threejs_renderiza` (`Chromium/playwright-core ausentes` nesta VM; `node` presente).

### v0.4.0 — narrate, retime e slides (2026-12-04, histórico)

Ambiente desta VM: `.venv` Python 3.12, `ffmpeg` 6.1.1-3ubuntu5, `poppler-utils`
(`pdftoppm` 24.02.0); `faster-whisper` opcional não instalado; `Chromium`/`playwright-core`
ausentes; `dark-script-engine` não montado nesta VM. Diretórios temporários
`/tmp/v04-doc-*` foram removidos ao final dos smokes.

```text
$ /home/antigravity/Alvaro3110/dark_video/.venv/bin/python -m dark_video_generator.cli --version
dark-video-generator 0.4.0
exit=0

$ /home/antigravity/Alvaro3110/dark_video/.venv/bin/python -m dark_video_generator.cli check-ffmpeg
ffmpeg disponível: ffmpeg version 6.1.1-3ubuntu5 Copyright (c) 2000-2023 the FFmpeg developers
exit=0

$ /home/antigravity/Alvaro3110/dark_video/.venv/bin/python -m dark_video_generator.cli check-providers
Provedores:
  - elevenlabs: indisponível (sem chave)
  - google-tts: indisponível (sem chave)
  - piper-tts: indisponível (sem chave)
  - image: indisponível (sem chave)
  - video: indisponível (sem chave)
ElevenLabs — modelo: eleven_multilingual_v2 · voz configurada: não
ElevenLabs — taxas verificadas em: 2026-12-04 (conferir elevenlabs.io/pricing)
Sem chave ElevenLabs configurada: o pipeline segue em dry-run (plano apenas).
  - faster-whisper (transcrição por palavra): NÃO instalado — SRT por palavra será estimado (ver docs/PROVIDERS-LOCAIS.md §3)
Piper (TTS local): sem modelo configurado — defina PIPER_VOICE_MODEL com o caminho do .onnx (ver docs/PROVIDERS-LOCAIS.md §2).
exit=0

$ /home/antigravity/Alvaro3110/dark_video/.venv/bin/python -m dark_video_generator.cli audit --pack examples/prompt-pack-exemplo.json
Auditoria: Como Armínio Fraga e George Soros apostaram contra o baht da Tailândia em 1997
  [OK] V01 pack aprovado (overall_passed=true)
  [OK] V06 divulgação de IA (ai_disclosure=true)
  [OK] V07 capítulos presentes e ordenados
  [OK] Y14 bibliografia com fonte academic/official
  [OK] Cenas cobrem a duração sem lacunas
  [OK] Narração sem marcadores [fonte: ...]
  [OK] V15 B-roll planejado em cada cena (a verificar no timestamp)
Resultado: 7/7 verificações aprovadas.
exit=0

$ /home/antigravity/Alvaro3110/dark_video/.venv/bin/python -m dark_video_generator.cli narrate --pack examples/prompt-pack-exemplo.json --out /tmp/v04-doc-narrate
Plano de narração pronto (dry-run): Como Armínio Fraga e George Soros apostaram contra o baht da Tailândia em 1997
  Provedor: nenhum configurado (dry-run sem chave) · modelo: eleven_multilingual_v2
  Cenas: 7 · Chunks: 7 · Caracteres: 4522
  Duração estimada: 271.3 s (4.5 min)
  Custo estimado: US$ 0.36 (orçamento V17: US$ 5.00)
  Plano JSON: /tmp/v04-doc-narrate/narrate-plan.json
  Plano Markdown: /tmp/v04-doc-narrate/narrate-plan.md
Nenhum áudio foi produzido (dry-run).
exit=0

$ /home/antigravity/Alvaro3110/dark_video/.venv/bin/python -m dark_video_generator.cli slides --deck examples/slides-exemplo/por-que-o-ceu-e-azul.pptx --out /tmp/v04-doc-slides
Plano slide-to-video pronto (dry-run): Por que o céu é azul
  Fonte: pptx · Aspecto: 16:9 · Slides: 3 (1 cena por slide)
  Duração total: 49s (0.8 min, ~150 palavras/min)
  Caracteres de narração: 587 · Custo estimado (ElevenLabs): US$ 0.05
  Enquadramento: pad/letterbox — o texto do slide nunca é cortado (16:9)
  Artefatos em: /tmp/v04-doc-slides/ (slide-plan.md, slide-plan.json, legendas.srt, ffmpeg-plano-slides.sh)
Nenhum áudio, imagem ou vídeo foi produzido (dry-run).
exit=0

$ # 7 áudios sintéticos reais criados em /tmp/v04-doc-audio via ffmpeg (durações 10, 12, 18, 20, 22, 18, 20s)
$ /home/antigravity/Alvaro3110/dark_video/.venv/bin/python -m dark_video_generator.cli retime --pack examples/prompt-pack-exemplo.json --audio-dir /tmp/v04-doc-audio --out /tmp/v04-doc-retime
Re-temporização concluída (planos atualizados por ffprobe): Como Armínio Fraga e George Soros apostaram contra o baht da Tailândia em 1997
  Duração planejada vs medida: 690.000s → 120.294s (total re-temporizado: 120.294s, pad: 0.0s)
  Cenas: 7 · Capítulos: 15 → 15 · Estilo: documentary-illustrated
    Cena 01 (narracao-cena01.mp3): 32.00s → 10.03s [0.00s–10.03s, -21.97s]
    Cena 02 (narracao-cena02.mp3): 40.00s → 12.04s [10.03s–22.07s, -27.96s]
    Cena 03 (narracao-cena03.mp3): 120.00s → 18.05s [22.07s–40.12s, -101.95s]
    Cena 04 (narracao-cena04.mp3): 117.00s → 20.04s [40.12s–60.16s, -96.96s]
    Cena 05 (narracao-cena05.mp3): 154.00s → 22.05s [60.16s–82.21s, -131.95s]
    Cena 06 (narracao-cena06.mp3): 115.00s → 18.05s [82.21s–100.26s, -96.95s]
    Cena 07 (narracao-cena07.mp3): 112.00s → 20.04s [100.26s–120.29s, -91.96s]
  Aviso: cena 1: duração medida (10.03s) diverge -68.7% da planejada (32.00s)
  Aviso: cena 2: duração medida (12.04s) diverge -69.9% da planejada (40.00s)
  Aviso: cena 3: duração medida (18.05s) diverge -85.0% da planejada (120.00s)
  Aviso: cena 4: duração medida (20.04s) diverge -82.9% da planejada (117.00s)
  Aviso: cena 5: duração medida (22.05s) diverge -85.7% da planejada (154.00s)
  Aviso: cena 6: duração medida (18.05s) diverge -84.3% da planejada (115.00s)
  Aviso: cena 7: duração medida (20.04s) diverge -82.1% da planejada (112.00s)
  Artefatos em: /tmp/v04-doc-retime/
    - capitulos-retimados.ffmetadata
    - ffmpeg-plano-retimado.sh
    - narracao-retimada.srt
    - prompt-pack-retimado.json
    - retime-report.json
    - retime-report.md
Nota: ffmpeg-plano-retimado.sh é um plano para revisão humana — nenhum vídeo foi montado (V09).
exit=0
```

Suíte pytest nesta VM (v0.4.0, 2026-12-04):

```text
$ /home/antigravity/Alvaro3110/dark_video/.venv/bin/python -m pytest -q -k "not test_api_brief_without_approve_returns_compliance"
........................................................................ [ 32%]
ss...................................................................... [ 64%]
........................................................................ [ 96%]
.........                                                                [100%]
223 passed, 2 skipped, 1 deselected in 184.58s (0:03:04)
exit=0

$ /home/antigravity/Alvaro3110/dark_video/.venv/bin/python -m pytest -q
........................................................................ [ 31%]
ss...................................................................... [ 63%]
.................F...................................................... [ 95%]
..........                                                               [100%]
FAILED tests/test_serve.py::test_api_brief_without_approve_returns_compliance
1 failed, 223 passed, 2 skipped in 182.37s (0:03:02)
exit=1
```

Nota honesta da suíte completa (226 testes):
- `223 passed`: todos os testes do motor, CLI, `narrate`, `retime`, `slides`, `shorts`, `talking_head`, `rhythm`, `muse_render` e configuração passaram.
- `2 skipped`: `tests/test_hyperframes.py::test_captura_real_de_html_tiny` e `test_template_threejs_renderiza` pulam nesta VM porque `Chromium`/`playwright-core` não estão instalados (`node` está disponível).
- `1 failed`: `tests/test_serve.py::test_api_brief_without_approve_returns_compliance` falha externamente nesta VM porque o repositório irmão `dark-script-engine` não está montado no caminho esperado por `serve.py` (`DARK_ENGINE_ROOT`), fazendo `POST /api/brief` responder sem o campo `"approved"`.

### v0.1.3 — slides, custos, pack v2.1 e painel (2026-12-04, histórico — VM com ffmpeg 8.1.2)

Testes: `94 passed` (`python -m pytest -q`, venv do projeto).

```text
$ python -m dark_video_generator.cli slides --deck examples/slides-exemplo/por-que-o-ceu-e-azul.pptx --out out/slides-exemplo --aspect 16:9
Plano slide-to-video pronto (dry-run): Por que o céu é azul
  Fonte: pptx · Aspecto: 16:9 · Slides: 3 (1 cena por slide)
  Duração total: 49s (0.8 min, ~150 palavras/min)
  Caracteres de narração: 587 · Custo estimado (ElevenLabs): US$ 0.05
  Enquadramento: pad/letterbox — o texto do slide nunca é cortado (16:9)
  Artefatos em: out/slides-exemplo/ (slide-plan.md, slide-plan.json, legendas.srt, ffmpeg-plano-slides.sh)
Nenhum áudio, imagem ou vídeo foi produzido (dry-run).
exit=0

$ python -m dark_video_generator.cli plan --pack examples/prompt-pack-exemplo.json --out out/plano-smoke --style documentary-illustrated
Plano pronto (dry-run): Como Armínio Fraga e George Soros apostaram contra o baht da Tailândia em 1997
  Estilo: documentary-illustrated
  Vídeo: long · 16:9 · 12 min · 7 cenas
  Capítulos: 15 · Caracteres de narração: 4528
  Provedor de narração: nenhum configurado (dry-run sem chave)
  Custo estimado (ElevenLabs): US$ 0.36 (estimativa — conferir docs/COSTS.md)
  Estágios: ingest, storyboard, narration, visuals, music, assembly, publish
Nenhum áudio, imagem ou vídeo foi produzido (dry-run).
exit=0

$ python -m dark_video_generator.cli plan --pack /tmp/dse-analitico/prompt-pack.json --out out/plano-analitico --style documentary-illustrated
Plano pronto (dry-run): Quanto custa narrar um vídeo dark com ElevenLabs (...)
  Estilo: documentary-illustrated
  Vídeo: long · 16:9 · 4 min · 5 cenas
  Capítulos: 6 · Caracteres de narração: 2855
  Custo estimado (ElevenLabs): US$ 0.23
  Artefatos: animacao-cena-05.html (code-animation dos data cards, V16), storyboard.md, ...
Nenhum áudio, imagem ou vídeo foi produzido (dry-run).
exit=0

$ python -m dark_video_generator.cli cost-report --currency BRL
# Relatório de custos — Gerador de Vídeo Dark
**Total gasto (real): US$ 0.00**
**Total gasto (real): R$ 0.00** (taxa US$ 1 = R$ 5.40, 2026-12-04 — conferir antes de gastar).
Estimado em dry-run (não gasto): US$ 0.46
Execuções: 4 (0 reais, 4 dry-run)
Este projeto gastou ~US$ 0.00 em 0 execução(ões) real(is) (+ US$ 0.46 estimados em dry-run, não gastos).
Relatório em: out/cost-report.md
exit=0
```

Nota: o ledger (`out/cost-ledger.jsonl`) é cumulativo — cada execução
registra mais linhas, então os totais do `cost-report` crescem a cada
smoke. O valor acima (US$ 0,46, 4 execuções) é o do momento do smoke;
o total gasto real continua US$ 0,00 (tudo dry-run).

Painel web (v0.1.3):

```text
$ python -m dark_video_generator.serve --port 8124 --no-open
Painel do Gerador de Vídeo Dark em: http://127.0.0.1:8124/
$ curl http://127.0.0.1:8124/health
{"status": "ok", "version": "0.1.3", "dry_run_default": true}
$ curl -X POST http://127.0.0.1:8124/api/plan -d '{"pack":"examples/prompt-pack-exemplo.json","style":"documentary-illustrated"}'
{"ok": true, "title": "Como Armínio Fraga e George Soros...", "scenes": 7, "estimated_cost_usd": 0.36, "budget_usd": 5.0}
$ curl -X POST http://127.0.0.1:8124/api/brief -d '{"niche":"desenvolvimento","topic":"Quanto custa narrar um video dark",...,"approve":false}'
{"ok": false, "approved": false, "compliance": [16 itens Y01-Y16], "note": "Sem aprovação humana (Y10), a exportação fica bloqueada..."}
$ curl -X POST http://127.0.0.1:8124/api/brief -d '{...,"approve":true}'
{"ok": true, "approved": true, "word_count": 472, "artifacts": ["roteiro.md", "prompt-pack.json", ...]}
```

Teste visual do painel (2026-12-04): prints com Chromium headless do
Playwright (o Chromium Hatch não inicia fora do navegador do usuário),
1280×900 e 390×844, nas 6 páginas + abas do Vídeo (Storyboard /
Legendas / Publicação) + dialog de confirmação da execução + menu do
celular. Conferido: legibilidade, overflow horizontal (nenhum), botões
e estados. Corrigido após o teste: rótulo do gasto real no Dashboard,
grade de Custos em 2 colunas no desktop, botão de upload de arquivo
com o tema. Prints em `/tmp/shots/` (não entram no repo). Detalhe em
`specs/UI.md` §7.

### v0.1.2 — primeiro vídeo (`out/primeiro-video/`, Fraga/Soros, 12 min)

```text
$ python -m dark_video_generator.cli audit --pack examples/prompt-pack-exemplo.json
Resultado: 7/7 verificações aprovadas.
exit=0

$ python -m dark_video_generator.cli story-select --table examples/story-selection-exemplo.json
  1. A crise que ninguém viu chegando — 210,000 views em 7 dias (30,000 views/dia, score 1.00)
  2. Como um fundo quebrou uma moeda — 480,000 views em 21 dias (22,857 views/dia, score 0.76)
Selecionada: 'A crise que ninguém viu chegando' vence com 30,000 views/dia, 1.3x o segundo colocado.
exit=0

$ python -m dark_video_generator.cli plan --pack examples/prompt-pack-exemplo.json --out out/primeiro-video --style documentary-illustrated
Plano pronto (dry-run) · Vídeo: long · 16:9 · 12 min · 7 cenas · Estilo: documentary-illustrated
  Capítulos: 15 · Custo estimado (ElevenLabs): US$ 0.36
  Artefatos em out/primeiro-video/ (11): animacao-cena-04.html, capitulos.ffmetadata,
  custo.json, ffmpeg-plano.sh, montagem-plano.md, musica.json, narracao-plano.md,
  narracao.srt, publish-pack.json, storyboard.md, visuais-plano.md
Nenhum áudio, imagem ou vídeo foi produzido (dry-run).
exit=0

$ python -m dark_video_generator.cli generate --pack examples/prompt-pack-exemplo.json --out out/primeiro-video --approve
Pipeline executado com aprovação · Artefatos em: out/primeiro-video/
Atenção: os provedores de imagem/vídeo são stubs — confira o plano antes de publicar (V09).
exit=0
```

Verificação da animação por código (v0.1.2): `animacao-cena-04.html`
não contém nenhuma ocorrência de `http` (0) — HTML autocontido e
offline (V16). O plano de montagem termina com o passo de
pré-visualização da abertura (`ffplay -ss 0 -t 30`).

### v0.1.1 (histórico)

```text
$ python -m dark_video_generator.cli audit --pack examples/prompt-pack-exemplo.json
Resultado: 6/6 verificações aprovadas.
exit=0

$ python -m dark_video_generator.cli cost-estimate --pack examples/prompt-pack-exemplo.json
  Caracteres de narração: 4528 · Taxa: US$ 0.08 / 1.000 caracteres
  Custo estimado: US$ 0.36
exit=0

$ python -m dark_video_generator.cli plan --pack examples/prompt-pack-exemplo.json --out out/primeiro-video
Plano pronto (dry-run) · Vídeo: long · 16:9 · 12 min · 7 cenas
  Capítulos: 15 · Custo estimado (ElevenLabs): US$ 0.36
  Artefatos em out/primeiro-video/ (10): capitulos.ffmetadata, custo.json,
  ffmpeg-plano.sh, montagem-plano.md, musica.json, narracao-plano.md,
  narracao.srt, publish-pack.json, storyboard.md, visuais-plano.md
Nenhum áudio, imagem ou vídeo foi produzido (dry-run).
exit=0

$ python -m dark_video_generator.cli generate --pack examples/prompt-pack-exemplo.json --out out/primeiro-video --approve
Pipeline executado com aprovação · Artefatos em: out/primeiro-video/
Atenção: os provedores de imagem/vídeo são stubs — confira o plano antes de publicar (V09).
exit=0
```

Verificação do ffmetadata corrigido (v0.1.1): capítulos terminam no
início do próximo — `START=0 END=32000`, `START=32000 END=72000`, …,
último `START=682000 END=690000` (duração total das cenas).
Ficha completa do primeiro vídeo em `docs/PRIMEIRO_VIDEO.md`.

### v0.1.0 (histórico)

```text
$ python -m dark_video_generator.cli plan --pack examples/prompt-pack-exemplo.json --out out/
Plano pronto (dry-run): Como Armínio Fraga e George Soros apostaram contra o baht da Tailândia em 1997
  Vídeo: long · 16:9 · 12 min · 7 cenas
  Capítulos: 15 · Caracteres de narração: 4528
  Provedor de narração: nenhum configurado (dry-run sem chave)
  Custo estimado (ElevenLabs): US$ 0.36 (estimativa — conferir docs/COSTS.md)
  Estágios: ingest, storyboard, narration, visuals, music, assembly, publish
  Artefatos do plano em: out/
    - capitulos.ffmetadata, custo.json, ffmpeg-plano.sh, montagem-plano.md,
      musica.json, narracao-plano.md, narracao.srt, publish-pack.json,
      storyboard.md, visuais-plano.md
Nenhum áudio, imagem ou vídeo foi produzido (dry-run).
exit=0

$ python -m dark_video_generator.cli cost-estimate --pack examples/prompt-pack-exemplo.json
Estimativa de custo — Como Armínio Fraga e George Soros apostaram contra o baht da Tailândia em 1997
  Provedor: ElevenLabs · modelo: eleven_multilingual_v2
  Caracteres de narração: 4528
  Duração estimada da narração: 4.5 min (~1.000 caracteres ≈ 1 min)
  Taxa: US$ 0.08 / 1.000 caracteres
  Custo estimado: US$ 0.36
  Taxas verificadas em: 2026-12-04 — conferir elevenlabs.io/pricing antes de rodar.
Estimativa apenas: nada foi cobrado.
exit=0

$ python -m dark_video_generator.cli check-ffmpeg
ffmpeg disponível: ffmpeg version 8.1.2 Copyright (c) 2000-2026 the FFmpeg developers
exit=0

$ python -m dark_video_generator.cli audit --pack examples/prompt-pack-exemplo.json
Auditoria: Como Armínio Fraga e George Soros apostaram contra o baht da Tailândia em 1997
  [OK] V01 pack aprovado (overall_passed=true)
  [OK] V06 divulgação de IA (ai_disclosure=true)
  [OK] V07 capítulos presentes e ordenados
  [OK] Y14 bibliografia com fonte academic/official
  [OK] Cenas cobrem a duração sem lacunas
  [OK] Narração sem marcadores [fonte: ...]
Resultado: 6/6 verificações aprovadas.
exit=0

$ python -m dark_video_generator.cli check-providers
Provedores:
  - elevenlabs: indisponível (sem chave)
  - google-tts: indisponível (sem chave)
  - image: indisponível (sem chave)
  - video: indisponível (sem chave)
ElevenLabs — modelo: eleven_multilingual_v2 · voz configurada: não
ElevenLabs — taxas verificadas em: 2026-12-04 (conferir elevenlabs.io/pricing)
Sem chave ElevenLabs configurada: o pipeline segue em dry-run (plano apenas).
exit=0

$ python -m dark_video_generator.cli generate --pack examples/prompt-pack-exemplo.json --out out/
Montagem e publicação bloqueadas: rode com --approve após revisar o plano (V09).
Rode primeiro: plan --pack <pack> --out <dir> e revise os artefatos do plano.
exit=1

$ python -m dark_video_generator.cli generate --pack examples/prompt-pack-exemplo.json --out out/ --approve
Pipeline executado com aprovação: Como Armínio Fraga e George Soros apostaram contra o baht da Tailândia em 1997
  Provedor de narração: nenhum configurado
  Custo estimado (ElevenLabs): US$ 0.36 (estimativa)
  Artefatos em: out/
Atenção: os provedores de imagem/vídeo são stubs — confira o plano antes de publicar (V09).
exit=0
```

Nota: a narração do pack de exemplo é condensada (4.528 caracteres, ~4,5 min
estimados de fala) em relação à duração do vídeo (12 min); o custo estimado
reflete o pack real, não um roteiro completo (ver `docs/COSTS.md` §3).
