# VISUALS — imagens e B-roll

> v0.1.3: packs v2.1 com `data_cards` viram cenas de gráfico
> (`code-animation`, V16) na cena "Os números". Slides viram cenas
> com Ken Burns e pad — ver `specs/SLIDES.md`.

> v0.1.2 — 2026-12-04. Provedores stub em `providers/image.py` (Imagen) e
> `providers/video.py` (Veo/Flow); plano em `stages/visuals.py`;
> animação por código em `stages/code_visuals.py` (ver `specs/CODE_VISUALS.md`);
> verificação de B-roll em `stages/broll.py` (V15).
> Pesquisa em `docs/RESEARCH.md` §2 e §6; guia em `docs/PRODUCTION_GUIDE.md` §5.

## 1. Regras (V03, V13, V14, V15, V16)

- **Só ativos licenciados:** domínio público (ex.: Wikimedia Commons) ou originais
  do canal. Nunca clipe de TV, filme ou vídeo de terceiros (Y09).
- **Cada visual registra licença e fonte** no manifesto (`out/visuais-plano.md`).
- **Nada de imagem de IA genérica e repetitiva** em vários vídeos (regra anti-spam
  do YouTube: conteúdo genérico/repetitivo não monetiza).
- **Stills-first (V13):** a base do documentário longo são imagens paradas
  com Ken Burns; Veo/Flow entra no máximo em 1–2 planos de 4, 6 ou 8 s
  (abertura ou fecho). Um vídeo de 12 min precisaria de ~90 clipes de
  8 s — inviável em custo e em consistência visual. Veo 3.1 Fast e Quality
  estavam para sair do Flow em 05/12/2026 — conferir no Flow antes de
  planejar qualquer clipe.
- **Estilo travado (V14):** antes de gerar o conjunto de imagens do
  vídeo, gerar 3–5 imagens de prévia (plano geral, personagem, ambiente,
  mapa, cena de ação) e aprovar. Só então gerar o resto, sempre com a
  **mesma frase de estilo** em todos os prompts (mesma paleta, mesmo
  traço, mesmo personagem: roupa e cabelo iguais). Personagens
  estilizados (ilustração 2D) por padrão; evitar humano fotorrealista.
- **B-roll verificado (V15, novo):** nenhum clipe entra na montagem sem
  verificação registrada no timestamp — o que está na tela naquele
  segundo, se combina com a narração e qual a fonte/licença. O
  manifesto marca todo clipe como não verificado; o humano verifica e
  registra (`mark_broll_verified()`); `validate_broll_checks()` reprova
  qualquer item sem verificação.
- **Animação por código (V16, novo):** visuais gerados por código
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
