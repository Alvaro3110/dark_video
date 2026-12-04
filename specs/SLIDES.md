# SLIDES — Slide-to-video (v0.1.3)

> Implementado em `src/dark_video_generator/stages/slides.py`.
> Template de preparo: `templates/slide-deck.md`.
> Exemplo: `examples/slides-exemplo/por-que-o-ceu-e-azul.pptx` (3 slides).

## 1. Entradas

| Formato | Leitura | Requisito |
|---|---|---|
| `.pptx` | python-pptx | `pip install python-pptx` (em `requirements.txt`) |
| Pasta de imagens | PNG/JPG, ordem alfabética | 1 imagem = 1 slide; título = nome do arquivo |
| `.pdf` | `pdftoppm` (poppler), 150 dpi | sem poppler: exporte o deck como imagens |

## 2. Mapeamento slide → cena

| Elemento do slide | Vira |
|---|---|
| Título | Título da cena + primeira frase (sem notas) |
| Bullets | Texto na tela, um a um, sincronizado com a narração |
| Notas do apresentador | Narração da cena (fala, não texto corrido) |
| Gráfico/imagem do slide | Visual da cena (Ken Burns suave) |
| Rodapé com fonte | Fonte exibida na cena (nunca some) |

**Sem notas**, a narração é o texto do slide (título + bullets).
**Regra de ouro:** nenhum número entra na narração se não estiver no
slide — nem na nota, nem no bullet, nem no título.

## 3. Duração e ritmo

- Duração por slide = palavras da narração ÷ 150 palavras/min, mínimo 3 s.
- Transição entre cenas: `fade` (primeira cena: `fade-in`).
- Ken Burns: zoom suave até 1,10× na imagem do slide (filtro `zoompan`).

## 4. Enquadramento (nunca corta texto)

- **16:9** (1920×1080): o slide já é 16:9; escala + pad para o quadro.
- **9:16** (1080×1920): escala com `force_original_aspect_ratio=decrease`
  e preenche com `pad` (letterbox). O slide aparece inteiro, com barras
  em cima e embaixo — o texto nunca é cortado.
- Filtro usado (ver `FRAMING_FILTERS` em `stages/slides.py`):
  `scale=1080:1920:force_original_aspect_ratio=decrease,pad=1080:1920:(ow-iw)/2:(oh-ih)/2`

## 5. Legendas

- `legendas.srt`: uma entrada por cena, no máximo 2 linhas, com o
  tempo da cena. Queima com `subtitles=legendas.srt:force_style='FontSize=12,Alignment=2,MarginV=40'`
  — FontSize 12, lição do vídeo do consórcio (34 renderizava gigante).

## 6. Saída do comando `slides`

```
slide-plan.md           # plano legível (cenas, narração, duração)
slide-plan.json         # plano em JSON (scenes compatíveis com o pack)
legendas.srt            # legendas por cena
ffmpeg-plano-slides.sh  # plano ffmpeg (zoompan + pad + legendas)
```

Tudo é plano (dry-run): nenhum áudio, imagem ou vídeo é produzido.
A estimativa de custo da narração (ElevenLabs) é impressa e registrada
no ledger como `dry_run=true` — estimativa, não gasto.

## 7. O que NÃO é suportado

- Animações/transições do PowerPoint; áudio embutido no deck.
- Gráficos do PowerPoint como dados (o gráfico vira imagem; os números
  precisam estar escritos no slide para entrar na narração).
- Deck vazio, slide sem texto e sem imagem, ou formato fora da lista.
