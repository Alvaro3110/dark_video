# Template — como preparar um deck para virar vídeo

> v0.1.3 — ver `specs/SLIDES.md` para o contrato completo.

## Regras do deck

1. **Uma ideia por slide.** Se o slide precisa de dois parágrafos para
   explicar, são dois slides.
2. **No máximo 6 linhas por slide** (título + até 5 bullets). Slide
   lotado vira narração longa demais e texto ilegível no vídeo.
3. **Títulos de gráfico como afirmações**, não como rótulos: escreva
   "A narração completa custa mais que o pack condensado", não "Gráfico 1".
4. **Fonte no rodapé de todo slide com dado** (ex.: "Fonte: NASA").
   Slide com número sem fonte não entra no vídeo — a narração nunca
   inventa número que não esteja no slide.
5. **Notas do apresentador = narração da cena.** Escreva as notas como
   fala (frases curtas, uma ideia por frase). Sem notas, a narração é o
   texto do slide — e fica robótica.
6. **Texto grande e com contraste.** O vídeo nunca corta o texto do
   slide (letterbox/pad), mas texto pequeno some em 9:16. Título com
   32 pt ou mais; bullets com 20 pt ou mais.

## Formatos aceitos

| Entrada | Como funciona |
|---|---|
| `.pptx` | Título, bullets e notas lidos com python-pptx |
| Pasta de imagens (PNG/JPG) | Uma imagem por slide, em ordem alfabética; título = nome do arquivo |
| `.pdf` | Uma página por slide, via `pdftoppm` (poppler); sem poppler, exporte como imagens |

## Comando

```bash
dark-video-generator slides --deck examples/slides-exemplo/por-que-o-ceu-e-azul.pptx \
  --out out/slides-exemplo --aspect 16:9
```

Saída (dry-run, plano apenas): `slide-plan.md`, `slide-plan.json`,
`legendas.srt`, `ffmpeg-plano-slides.sh`.

## O que NÃO é suportado

- Animações e transições do PowerPoint (o vídeo usa fade + Ken Burns).
- Áudio embutido no deck (a narração é gerada por cena, via ElevenLabs).
- Gráficos do PowerPoint como dados: o gráfico vira imagem; os números
  precisam estar escritos no slide (título, bullet ou nota) para entrar
  na narração.
