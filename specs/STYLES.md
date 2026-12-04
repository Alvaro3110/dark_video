# STYLES — presets de estilo (só Antigravity)

> v0.1.2 — 2026-12-04. Lição do vídeo "Forget CLAUDE… This AI Creates
> Any VIDEO STYLE (FOR FREE)" (Investelab / Ultimato AI): o Antigravity
> sozinho produz vídeos em qualquer estilo, sem Claude, ChatGPT ou
> Higgsfield. Os presets vivem em `config/styles.yaml` e são validados
> pelo CLI (`--style`). Nenhuma etapa do pipeline depende de outra IA.

## Os 4 presets

| Preset | Quando usar | Mix visual (stills / código / Veo) | Ritmo |
|---|---|---|---|
| `documentary-illustrated` (padrão) | Documentário longo, estilo Fraga/Soros | 70 / 20 / 10 | calma, ~150 palavras/min |
| `news-explainer` | Explicador de notícia, tema quente | 40 / 40 / 20 | direta, ~170 palavras/min |
| `motion-graphics-heavy` | Vídeo carregado de gráficos e contadores | 30 / 60 / 10 | energética, ~160 palavras/min |
| `minimal-text` | Imagem e narração carregam o vídeo | 80 / 10 / 10 | pausada, ~140 palavras/min |

Cada preset define: paleta, tipografia, mix visual, humor da música
e ritmo da narração. O `image_prompt_prefix` do preset é prefixado
aos prompts de imagem do storyboard — é assim que o estilo atravessa
todas as cenas sem reescrever o roteiro.

## Regras

- **Um estilo por vídeo.** Trocar de estilo no meio do vídeo quebra
  a consistência (V14) — a prévia de 3–5 imagens é aprovada DENTRO
  do preset escolhido.
- **Estilo desconhecido = erro (saída 2).** O CLI valida o nome
  contra `config/styles.yaml` antes de rodar o pipeline.
- **Estilo não é tema.** Dois vídeos com o mesmo preset precisam ter
  tese, estrutura e visuais diferentes (Y01/Y02 do motor de roteiro;
  V05 aqui). Preset repetido não é template repetido — desde que o
  conteúdo varie.
- Novos presets: adicionar em `config/styles.yaml` com os 6 campos
  obrigatórios (`palette`, `typography`, `visual_mix`, `music_mood`,
  `narration_pace`, `image_prompt_prefix`) e um teste em
  `tests/test_styles.py`.

## design.md por canal (v0.2.0)

> Lição do vídeo de Jonny Viccari ("O Curso de Edição de Vídeo com IA
> MAIS CURTO do Brasil"): antes de editar, montar um manual estético
> (`design.md`) a partir de fontes, cores e referências visuais, lido
> toda vez que o agente abre o projeto. Código em `stages/design.py`;
> template em `templates/design-exemplo.md`.

- **Um `design.md` por canal** (fontes, cores, ritmo, referências,
  prefixo de prompt de imagem, regras). O arquivo vive na pasta do
  canal e é passado com `--design <design.md>` ao `plan`, `generate`
  ou `render-manifest`.
- **O design está acima do preset.** Quando há `design.md` com prefixo
  de prompt de imagem, o prefixo do design substitui o
  `image_prompt_prefix` do preset nas cenas — o preset continua como
  ponto de partida, não como teto. Sem `--design`, vale o preset.
- **O design é validado:** precisa de ao menos uma fonte (## Fontes) e
  uma cor (## Cores); sem isso, o CLI recusa com erro (saída 2).
- **Exemplo incluído:** `templates/design-exemplo.md` — canal Isabela
  (cores quentes de sítio: verde/madeira/âmbar, tipografia legível,
  cartoon consistente, cabritinho só na cena 4).
- O design não substitui a trava de estilo (V14): a prévia de 3–5
  imagens continua sendo aprovada DENTRO do manual do canal.
