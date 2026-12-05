# PRODUCTION_GUIDE — como criar um vídeo com este gerador

> v0.5.0: diagnóstico do `.env` com `doctor` (`docs/ENV_SETUP.md`),
> produção completa em 1 comando com `produce` (`specs/PRODUCE.md`),
> visuais reais via Imagen 3 / Veo 2 com `generate-visuals --preview-only`
> (`specs/VISUALS_GEN.md`), narração com fallback Google Cloud TTS (`specs/NARRATE.md`),
> ducking automático em `muse-render` (`specs/RENDER.md` §6) e motor embutido de
> fallback para roteiros no painel web (`specs/BRIEF_FALLBACK.md`). Prefere tela
> a terminal? Use `python -m dark_video_generator.serve` (`specs/UI.md`). Slides
> viram vídeo com `slides` (`specs/SLIDES.md`); custos e orçamento em `docs/COSTS.md`.

> Guia adaptado a partir da pesquisa em `docs/RESEARCH.md` (2026-12-04).
> Do brief ao upload, com o comando exato, o que conferir em cada portão
> e o que ainda precisa de conferência na hora de rodar. Tempo estimado
> para o primeiro vídeo: 2–3 h de trabalho humano (a maior parte é
> revisão dos visuais e do MP4 final); os comandos do gerador levam minutos.

## 0. Antes de começar — checklist de conta e `doctor`

- [ ] `.env` preenchido (`cp .env.example .env` — passo a passo em `docs/ENV_SETUP.md`; nunca versionar).
- [ ] Conta ElevenLabs com `ELEVENLABS_API_KEY` e **uma** voz por canal em `ELEVENLABS_VOICE_ID` (V04, `docs/ELEVENLABS_SETUP.md`) — ou `GOOGLE_API_KEY` (Google Cloud TTS fallback) / `PIPER_VOICE_MODEL` (Piper local).
- [ ] `GOOGLE_API_KEY` configurada no `.env` para **Google Imagen 3** e **Google Veo 2** (`specs/PROVIDERS_REAL.md`).
- [ ] `ffmpeg` e `ffprobe` instalados (nesta VM: `ffmpeg` 6.1.1-3ubuntu5).
- [ ] **Diagnóstico (`doctor`):** rode antes de gastar qualquer crédito:
  ```bash
  python -m dark_video_generator.cli doctor
  python -m dark_video_generator.cli doctor --strict
  ```
- [ ] Estilo do vídeo escolhido (`--style`, ver `config/styles.yaml`).

## 0b. Escolher a história por evidência (v0.1.2)

Antes do roteiro, compare os uploads recentes do canal de referência
(técnica do vídeo do AndyNoCode — ver `docs/RESEARCH.md` §6.1):

```bash
python -m dark_video_generator.cli story-select --table examples/story-selection-exemplo.json
```

A tabela é **humana**: o humano cola as views reais vistas no
YouTube (`/browser` no Antigravity). O comando ordena por
**views/dia** (não views totais) e diz qual história venceu e por
quê. Sem tabela, a etapa é pulada — o gerador nunca inventa view
count. Exemplo de tabela em `examples/story-selection-exemplo.json`.

## 0c. Skill de transcrições (v0.1.2)

Antes de escrever o roteiro, estude **6 transcrições** do canal/estilo
de referência e destile a skill (template em
`templates/skill-transcript-study.md`, detalhe em
`specs/TRANSCRIPT_SKILL.md`):

1. No Antigravity, peça para estudar as 6 transcrições e preencher a
   tabela de observações (hook, tom, frase média, beat, frases a evitar).
2. Agregue com `distil_skill()` e valide o roteiro com
   `validate_script_against_skill()` — hook nos primeiros 30 s, frase
   média na faixa, nenhuma frase banida, um beat por trecho.
3. **Não copie nenhuma frase de transcrição** — só métricas e padrões.
   A skill mede como se conta; a tese própria continua obrigatória (Y01).

## 1. Roteiro — `dark-script-engine` ou fallback embutido no painel

Se o repositório irmão `dark-script-engine` estiver montado na máquina:

```bash
cd ~/workspace/dark-script-engine
python -m dark_engine.cli generate --brief examples/brief-pessoa-contra-sistema.yaml --out out/ --approve
# Saída esperada: APROVADO 15/15, com roteiro.md, roteiro.json,
# narracao.srt e prompt-pack.json (v2.0).
```

Sem o `dark-script-engine` montado, abra o painel web
(`python -m dark_video_generator.serve`), vá à aba **Roteiro**, preencha o
brief e aprove (`Y10`): o motor embutido de fallback (`stages/brief_builder.py`,
`specs/BRIEF_FALLBACK.md`) avalia `Y01`–`Y16` e exporta `roteiro.md`,
`roteiro.json`, `narracao.srt` e `prompt-pack.json` v2.0 válido.

**Portão:** sem `overall_passed=true` e sem `ai_disclosure=true`, o
gerador de vídeo recusa o pack (V01/V06). Não existe "usar mesmo assim".

## 2. Plano e estimativa — dry-run (sem gastar nada)

```bash
python -m dark_video_generator.cli audit --pack <pack>.json
python -m dark_video_generator.cli cost-estimate --pack <pack>.json
python -m dark_video_generator.cli plan --pack <pack>.json --out out/<video>/ --style documentary-illustrated
# Ou planeje tudo em dry-run para o fluxo completo:
python -m dark_video_generator.cli produce --pack <pack>.json --out out/<video>/ --style documentary-illustrated
```

**Portão:** `audit` precisa dar 7/7. `cost-estimate` mostra o custo
da narração — conferir a taxa vigente em elevenlabs.io/pricing antes
de rodar (a estimativa usa a taxa de `config/providers.yaml`,
verificada em 2026-12-04; fontes divergem entre US$ 0,08 e US$ 0,10
por 1.000 caracteres — ver `docs/RESEARCH.md` §1.1).
Revise os artefatos do plano (`produce-plan.md`, `storyboard.md`,
`narracao.srt`, `visuais-plano.md`, `publish-pack.json` e `custo.json`).
O estilo é escolhido com `--style` (4 presets em `config/styles.yaml` —
`specs/STYLES.md`); estilo desconhecido = erro.

## 3. Travar o estilo visual (V14) e o personagem (V19)

Antes de produzir o conjunto completo de visuais do vídeo:

1. Rode a **prévia visual de até 3 cenas (V14)** — direto pelo `generate-visuals`
   ou pelo `produce` (ou marcando **"Só prévia 3 cenas (V14)"** na aba **Vídeo** do painel):
   ```bash
   python -m dark_video_generator.cli generate-visuals \
     --pack <pack>.json --out out/<video>/assets \
     --style documentary-illustrated --preview-only --approve
   # Ou já preparando narração + retime + prévia das 3 imagens:
   python -m dark_video_generator.cli produce \
     --pack <pack>.json --out out/<video>/ --preview-only --approve
   ```
2. Confira as até 3 imagens (`cena01.png`–`cena03.png`): mesma paleta, mesmo
   traço, mesmo personagem (roupa e cabelo iguais), nada de rosto
   fotorrealista de pessoa real.
3. **Personagem travado (V19):** se houver personagem recorrente, salve o
   retrato aprovado e passe `--character-ref <retrato.png>` ao rodar o
   restante (o prefixo de consistência entra em todos os prompts e os bytes da
   referência vão como `image_bytes` para o `VideoProvider` Veo 2).
4. Não aprovou a prévia? Ajuste `--style` / `--design` e refaça com `--force`.
   Só avance para o vídeo completo depois de aprovar a prévia (V14).

## 4. Caminho rápido (v0.5.0): `produce` ponta a ponta em 1 comando

Com `.env` validado no `doctor` e a prévia V14 aprovada, o `produce` executa
de forma **retomável** (reaproveita áudios e imagens já existentes em
`assets/`, salvo `--force`):

```bash
python -m dark_video_generator.cli produce \
  --pack <pack>.json \
  --out out/<video>/ \
  --style documentary-illustrated \
  --provider auto \
  --music assets/musica-original.mp3 \
  --character-ref assets/personagem.png \
  --max-video-clips 0 \
  --approve \
  --approve-motion-map \
  --with-shorts
```

O que o `produce` faz em sequência (`specs/PRODUCE.md`):
1. `narrate` retomável (`elevenlabs → google-tts → piper`, ou `--provider` específico).
2. `retime` automático via `ffprobe` (recalcula cenas, capítulos V07 e `narracao.srt` sem sobreposição).
3. `visuals_gen` retomável (`cenaNN.png` via Imagen 3 e até 2 clipes `cenaNN.mp4` ≤ 8 s via Veo 2 se `--max-video-clips 1..2`, V13).
4. Emite `motion-map.json` (aprovado), `sfx-plan.json` e `render-manifest.json`.
5. `muse-render --approve`: monta segmentos (V20 descarta áudio nativo de clipes), aplica **ducking automático** da música (`sidechaincompress`), normaliza para **-14 LUFS** (duas passadas), queima legendas e grava `final/video_final.mp4` + `final/publish-pack.json`.
6. Se `--with-shorts`, recorta Shorts 9:16 em `shorts/`.

No painel web (`python -m dark_video_generator.serve`), a aba **Vídeo** expõe o
mesmo fluxo pelos botões **Narrar (áudio)** e **Produzir vídeo (MP4)** com
player embutido e listagem automática na **Biblioteca**.

## 5. Passo a passo modular (se preferir rodar cada estágio separado)

### 5a. Narração (`narrate`) e re-temporização (`retime`)

```bash
# 0) Verificar provedores disponíveis
python -m dark_video_generator.cli doctor

# 1) Plano em dry-run (sem chave, sem gasto — emite narrate-plan.json e narrate-plan.md)
python -m dark_video_generator.cli narrate --pack <pack>.json --out out/<video>/assets

# 2) Teste barato de 1 cena com aprovação (V10 — ouvir antes de produzir o vídeo inteiro)
python -m dark_video_generator.cli narrate --pack <pack>.json --out out/<video>/assets --scene 1 --approve

# 3) Produção cena a cena de todo o pack (gera narracao-cenaNN.mp3 e narrate-report.json)
python -m dark_video_generator.cli narrate --pack <pack>.json --out out/<video>/assets --approve
# Opções: --provider elevenlabs|google-tts|piper; --naming legacy (narracao_NN.mp3)
```

1. Rode primeiro o dry-run e depois **1 cena** com `--scene 1 --approve`.
   Ouça a cena inteira: tom, ritmo, nomes próprios, números e datas. Ajuste
   `ELEVENLABS_STABILITY` (0,5 é o padrão) e lembre que `eleven_v3` aceita só
   `stability` e `speed` (`docs/RESEARCH.md` §1.3).
2. Escreva números e datas por extenso quando a leitura importar.
3. Depois de produzir todos os áudios, rode `retime` (`specs/RETIME.md`):
   ```bash
   python -m dark_video_generator.cli retime \
     --pack <pack>.json --audio-dir out/<video>/assets --out out/<video>/retime \
     --pad-sec 0.0 --style documentary-illustrated
   ```

**Custo de referência:** pack de exemplo, 4.528 caracteres → US$ 0,36 no
Multilingual v2. Um roteiro completo de ~10.000 caracteres fica perto de
US$ 0,80 na mesma taxa — conferir a taxa vigente antes de rodar.

### 5b. Visuais (`generate-visuals` ou fluxo Muse)

1. Para produzir os visuais fora do `produce`, use `generate-visuals`
   (`specs/VISUALS_GEN.md`):
   ```bash
   python -m dark_video_generator.cli generate-visuals \
     --pack out/<video>/retime/prompt-pack-retimado.json \
     --out out/<video>/assets --style documentary-illustrated --approve
   ```
   (Ou gere os visuais manualmente / pelo agente Muse seguindo `render-manifest.json`,
   respeitando `3840x2160` ou mínimo `1280x720` em `long` e `720x1280` em `shorts`.)
2. **Animação por código (V16):** cenas `code-animation` emitem
   `animacao-cena-XX.html` autocontido e offline (`stages/hyperframes.py` ou
   gravação de tela).
3. **B-roll verificado (V15):** confira cada clipe no timestamp e registre fonte/licença.
4. **Veo 2 (V13, opcional):** no máximo 1–2 planos de até 8 s (`--max-video-clips 1..2`).
5. **Música (V08):** trilha original ou YouTube Audio Library. Salve como
   `out/<video>/assets/musica.mp3` (ou `musica.wav`, ou passe `--music`).

## 6. Montagem — `muse-render` (com ducking automático) ou ffmpeg manual

Pelo `muse-render` (ou dentro de `produce`):

```bash
python -m dark_video_generator.cli motion-map --approve --map out/<video>/motion-map.json
python -m dark_video_generator.cli render-manifest \
  --pack out/<video>/retime/prompt-pack-retimado.json \
  --out out/<video>/ --motion-map out/<video>/motion-map.json
python -m dark_video_generator.cli muse-render \
  --manifest out/<video>/render-manifest.json \
  --assets-dir out/<video>/assets --out out/<video>/final --approve
```

Quando encontra `manifest["music"]["file"]` ou `musica.mp3`/`musica.wav` em
`assets/`, o `muse-render` aplica automaticamente o **ducking da música**
(`volume=-16dB` + `sidechaincompress=threshold=0.03:ratio=8:attack=15:release=300`)
**antes** do **loudness em duas passadas (-14 LUFS / -1 dBTP / LRA 11)**,
queima legendas e muxa os capítulos (`specs/RENDER.md` §6).

Se usar o script manual `bash out/<video>/ffmpeg-plano.sh`, aplique os 2 passos
manuais equivalentes (`sidechaincompress` antes do `loudnorm` em duas passadas).

Confira o MP4 final com `ffprobe` (1920x1080, 30 fps, H.264 + AAC) e
**assista à abertura (0–30 s) e ao vídeo inteiro** antes de subir (V09).

## 7. Publicação — YouTube Studio (manual)

1. Use o `publish-pack.json` do plano: 3 títulos honestos, descrição
   (2 primeiras linhas = resumo), capítulos (primeiro 00:00, no
   mínimo 3, cada um com ao menos 10 s — escritos a partir do arquivo
   final, não do roteiro), bibliografia com tiers e divulgação de IA.
2. No upload do Studio: marcar **"Conteúdo alterado ou sintético"**
   (a divulgação é no Studio, não só no texto). Responder
   "Made for kids" (não, salvo vídeo infantil). Thumbnail
   personalizada 1280x720.
3. Subir o SRT como legenda e conferir os capítulos no player.
4. Finanças: manter o disclaimer educacional ("não é recomendação
   de investimento") na descrição e na narração final.

## 8. Depois de publicar

- Anotar no `history.json` do vídeo: voz usada, modelo ElevenLabs,
  custo real (fatura), taxa vigente conferida e o que deu errado.
- Não reutilizar o mesmo visual nem a mesma estrutura no próximo
  vídeo sem variar (Y01/Y02 do motor de roteiro; V05 aqui).
