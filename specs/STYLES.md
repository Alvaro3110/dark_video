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
