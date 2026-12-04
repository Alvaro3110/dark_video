# CODE_VISUALS — animação por código (sem mídia externa)

> v0.1.2 — 2026-12-04. Lição do vídeo "Building Real-Time Animation
> with Gemini 4 Argon" (Google Antigravity): animação em tempo real,
> áudio generativo e ferramentas criadas por código, sem nenhum asset
> de mídia externo. Código em `stages/code_visuals.py`; template em
> `templates/code-animation.md`.

## 1. A ideia

Nem todo visual precisa ser imagem ou vídeo. Um contador, uma linha
do tempo varrendo e um destaque de mapa podem ser **código**: um
arquivo HTML autocontido (CSS + JS inline) que roda offline. É
licença-free por construção — não há foto, clipe ou música de
terceiros dentro dele — e é consistente por construção: o mesmo
código, a mesma paleta, em todos os vídeos do canal.

## 2. Os 3 padrões

| Padrão | Uso | Dados de entrada |
|---|---|---|
| `number-counter` | Número que sobe até o valor final | `label`, `start`, `end`, `suffix` |
| `timeline-sweep` | Linha do tempo com varredura animada | `events: [{year, label}]` |
| `map-highlight` | Mapa esquemático (SVG) com ponto pulsante | `region` |

O padrão é escolhido pela cena: `timeline-sweep` é o padrão do
pipeline para cenas `code-animation` (o storyboard marca a cena e o
pipeline escreve `animacao-cena-XX.html` no `out/`).

## 3. Regras (V16)

- **Autocontido e offline:** sem `http://`, `https://`, `<script src>`,
  `<link>`, `<img>`, `url()` ou `@import`. `is_self_contained()` prova
  isso em teste — HTML que referencia asset externo é reprovado.
- **1 por cena, no máximo.** O resto da cena continua still + Ken
  Burns (V13). Animação por código não substitui a imagem da cena.
- **Número sem fonte não entra:** o contador mostra o número que a
  narração cita, com a fonte na tela junto (Y14).
- **Mapa esquemático ≠ mapa real:** o `map-highlight` é um retângulo
  estilizado com ponto pulsante — nunca apresente como mapa
  geográfico preciso.
- Para usar na montagem, capture a animação em vídeo (gravação de
  tela do HTML) — o plano não executa isso; ver
  `docs/PRODUCTION_GUIDE.md` §5.

## 4. O que NÃO é visual por código

- Áudio generativo (o vídeo do Argon cita, mas este projeto não gera
  música por código — a trilha continua original/licenciada, V08).
- Ferramenta customizada em tempo real (fora do escopo: o gerador
  produz planos e arquivos, não um app interativo).
