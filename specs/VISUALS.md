# VISUALS — imagens e B-roll

> v0.5.0 — 2026-12-04. Provedores Google reais em `providers/image.py`
> (**Google Imagen 3**, `imagen-3.0-generate-002`) e `providers/video.py`
> (**Google Veo 2**, `veo-2.0-generate-001` com V13/V19 — ver
> `specs/PROVIDERS_REAL.md`), além da produção cena a cena via
> `stages/visuals_gen.py` e CLI `generate-visuals` (`specs/VISUALS_GEN.md`).
> Mantém `dry_run=True` honesto por padrão (V09).

> v0.1.3: packs v2.1 com `data_cards` viram cenas de gráfico
> (`code-animation`, V16) na cena "Os números". Slides viram cenas
> com Ken Burns e pad — ver `specs/SLIDES.md`.

> v0.1.2 — 2026-12-04. Plano em `stages/visuals.py`; animação por código em
> `stages/code_visuals.py` (ver `specs/CODE_VISUALS.md`); verificação de B-roll
> em `stages/broll.py` (V15). Pesquisa em `docs/RESEARCH.md` §2 e §6; guia em
> `docs/PRODUCTION_GUIDE.md` §5.

## 1. Regras (V03, V13, V14, V15, V16, V19)

- **Só ativos licenciados:** domínio público (ex.: Wikimedia Commons) ou originais
  do canal. Nunca clipe de TV, filme ou vídeo de terceiros (Y09).
- **Cada visual registra licença e fonte** no manifesto (`out/visuais-plano.md`).
- **Nada de imagem de IA genérica e repetitiva** em vários vídeos (regra anti-spam
  do YouTube: conteúdo genérico/repetitivo não monetiza).
- **Stills-first (V13):** a base do documentário longo são imagens paradas
  com Ken Burns; Veo/Flow entra no máximo em 1–2 planos de 1–8 s
  (abertura ou fecho; `VideoProvider` valida `1 <= duration_sec <= 8` e
  `build_visuals_plan` limita `0 <= max_video_clips <= 2`). Um vídeo de 12 min
  precisaria de ~90 clipes de 8 s — inviável em custo e em consistência visual.
- **Estilo travado (V14):** antes de gerar o conjunto completo de imagens do
  vídeo, gerar até 3 imagens de prévia (`generate-visuals --preview-only --approve`)
  e aprovar paleta, traço e personagem. Só então gerar o resto, sempre com a
  **mesma frase de estilo** em todos os prompts. Personagens estilizados
  (ilustração 2D) por padrão; evitar humano fotorrealista.
- **Personagem travado (V19):** quando houver personagem recorrente, informar
  `--character-ref <retrato.png>` em `generate-visuals` / `produce`: o prefixo de
  consistência entra em todos os prompts e os bytes da referência são enviados em
  `image_bytes` ao `VideoProvider` (Veo 2).
- **B-roll verificado (V15):** nenhum clipe entra na montagem sem
  verificação registrada no timestamp — o que está na tela naquele
  segundo, se combina com a narração e qual a fonte/licença. O
  manifesto marca todo clipe como não verificado; o humano verifica e
  registra (`mark_broll_verified()`); `validate_broll_checks()` reprova
  qualquer item sem verificação.
- **Animação por código (V16):** visuais produzidos por código
  (HTML autocontido, offline) são licença-free por construção. Ver
  `specs/CODE_VISUALS.md`.

## 2. Tipos visuais (um por cena)

`illustration` (ilustração original) · `map` (mapa) · `timeline` (linha do tempo) ·
`graph` (gráfico com fonte na tela) · `text-on-screen` (citação/data) ·
`licensed-photo` (foto de arquivo em domínio público) · `code-animation`
(animação por código — contador, linha do tempo, destaque de mapa). A classificação é
determinística, pela direção visual da cena (`stages/storyboard.py`).

## 3. Motion graphics por gatilho

Cada cena pode ter até 2 gatilhos: uma palavra da narração dispara um
motion graphic (ex.: "2 de julho" → destaque na linha do tempo).
Banco de gatilhos em `stages/motion_graphics.py`; template em
`templates/motion-graphics.md`. O gatilho precisa existir na narração.

## 4. Imagens paradas e Ken Burns

Stills usam pan/zoom (zoompan) na montagem para não parecerem estáticas
(ver `specs/RENDER.md`). B-roll de vídeo só quando for clipe original do canal
ou imagem licenciada animada — nunca material reutilizado.

## 5. Provedores reais e `generate-visuals` (v0.5.0)

- **`providers/image.py` (`ImageProvider`):** integra Google Imagen 3
  (`POST .../models/{model_id}:predict`, padrão `imagen-3.0-generate-002`) com
  `GOOGLE_API_KEY` do `.env` nos aspectos `16:9` e `9:16`. Sem chave ou em
  `dry_run=True`, nunca faz chamadas HTTP e devolve plano determinístico.
- **`providers/video.py` (`VideoProvider`):** integra Google Veo 2
  (`POST .../models/{model_id}:predictLongRunning` + polling até `done: true`,
  padrão `veo-2.0-generate-001`) com validação prévia **V13** (`1..8` s) e
  suporte **V19** (`image_bytes`).
- **`stages/visuals_gen.py` + CLI `generate-visuals`:** constrói tarefas
  `cenaNN.png` / `cenaNN.mp4` compatíveis com `muse-render`, suporta
  `--preview-only` (V14), `--max-video-clips 0..2` (V13), `--character-ref`
  (V19) e retomada idempotente (arquivos já existentes são reaproveitados sem
  gastar API, salvo `--force`). Detalhe completo em `specs/VISUALS_GEN.md` e
  `specs/PROVIDERS_REAL.md`.
