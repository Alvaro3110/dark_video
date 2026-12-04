# RESEARCH — pesquisa de produção (2026-12-04)

> Síntese da pesquisa feita em 2026-12-04 para tornar o Gerador de Vídeo
> Dark pronto para produzir vídeos de verdade. Cada seção traz: o que foi
> encontrado, a fonte com data, o que muda neste projeto e o que ainda
> precisa ser conferido na hora de rodar. **Nenhum preço, limite ou campo
> de API aqui é garantido** — os valores são referências datadas; a fonte
> oficial decide na hora da produção. O guia prático está em
> `docs/PRODUCTION_GUIDE.md`; a ficha do primeiro vídeo, em
> `docs/PRIMEIRO_VIDEO.md`.

## 1. ElevenLabs — narração pt-BR longa

### 1.1 Preço por 1.000 caracteres (API)

- **Encontrado:** as leituras mais recentes da página oficial de preços da
  API (out–nov/2026, via resumos de terceiros) convergem para **US$ 0,08 /
  1.000 caracteres** em Multilingual v2, v3 e v4, e **US$ 0,04 / 1.000** em
  Flash / Turbo / v4 Turbo. Fontes: ModelsLab, verificado 15/10/2026
  (https://modelslab.com/elevenlabs-api-pricing); AssemblyAI, nov/2026
  (https://www.assemblyai.com/blog/tts-api-pricing); AI Tools Optimizer,
  24/10/2026 (https://aitoolsoptimizer.com/blog/elevenlabs-api-pricing-explained-2026/).
- **Divergência registrada:** fontes de jun–ago/2026 reportam US$ 0,10 /
  US$ 0,05 para os mesmos modelos (ex.: Puter, 23/06/2026). A diferença
  pode ser mudança de preço ou leitura de aba diferente (API × créditos).
  **O projeto mantém US$ 0,08 / US$ 0,04** (a leitura mais recente) e o
  CLI sempre imprime "conferir elevenlabs.io/pricing antes de rodar".
- **O que muda:** nada no código de custo — `config/providers.yaml` já
  usa 0,08 / 0,04 com `verified_at: 2026-12-04`. A divergência passa a
  ser documentada aqui e em `docs/COSTS.md`.
- **Ainda não verificado:** o preço vigente no dia da produção; se a
  conta do Alvaro usa créditos de assinatura (Starter US$ 6/mês etc.)
  em vez da tarifa de API — nesse caso o custo real pode ser menor que
  a estimativa. Conferir em elevenlabs.io/pricing e
  elevenlabs.io/pricing/api.

### 1.2 Qual modelo usar para narração

| Modelo | Quando usar | Limite por requisição | Observações |
|---|---|---|---|
| Multilingual v2 (`eleven_multilingual_v2`) | **Padrão do projeto.** Narração neutra, consistente, 29 idiomas | 10.000 caracteres | O mais previsível para documentário longo |
| Eleven v3 (`eleven_v3`) | Narração com atuação (emoção, pausas, sussurro) | 5.000 caracteres | Audio tags; ver §1.3 |
| Eleven v4 (`eleven_multilingual_v4`) | Lançado set/2026; sucessor do v3 | 10.000 caracteres | Não testado neste projeto — verificar na doc antes de usar |
| Flash v2.5 (`eleven_flash_v2_5`) | Rascunho/teste rápido, metade do preço | 40.000 caracteres | Menos nuance; não usar na versão final sem comparar |

Fontes: Cartesia (limites por requisição)
(https://www.cartesia.ai/migrate/elevenlabs); The Prompt Buddy, guia do
v3 (https://www.thepromptbuddy.com/prompts/elevenlabs-voice-engine-v3-the-complete-guide-to-more-human-ai-voices);
Zooop, v3 (https://zooop.ai/models/elevenlabs/elevenlabs-multilingual-v3).

**Decisão do projeto (v0.1.1): o padrão continua Multilingual v2.**
O v3 é mais expressivo, mas a expressividade varia entre takes — ruim
para uma narração de 12 min que precisa soar como uma só voz. Use v3
só para o hook (primeiros 30 s), se quiser, e compare com v2 na mesma
voz antes de adotar.

### 1.3 Voice settings — e a correção do v3

- **v2/v4 (padrão recomendado para narração longa):** stability 0,5 ·
  similarity_boost 0,75 · style 0,0 · use_speaker_boost true. Faixas
  usuais na literatura: stability 0,4–0,6 (equilíbrio), similarity
  0,5–0,75 (fidelidade natural), style 0,0–0,3 (narração). Fontes:
  video-toolkit SKILL (https://github.com/martinpirate/video-toolkit/blob/HEAD/.claude/skills/elevenlabs/SKILL.md);
  my-skills (https://github.com/joshuashepherd/my-skills/blob/HEAD/asset-generation/elevenlabs.md).
- **v3 — achado que virou correção de código (v0.1.1):** o v3 **ignora**
  `similarity_boost`, `style` e `use_speaker_boost`; só respeita
  `stability` e `speed`. O projeto enviava os 4 campos para qualquer
  modelo. Agora `build_request_payload()` envia só `stability` + `speed`
  quando o modelo é `eleven_v3` (teste em
  `tests/test_elevenlabs_config.py`). `ELEVENLABS_SPEED` (padrão 1,0)
  foi adicionado ao `.env.example` e a `config/providers.yaml`.
- **Audio tags (só v3):** marcas como `[whispers]`, `[sad]`, `[laughs]`
  no texto viram direção de performance. **Não usar por padrão** neste
  projeto: uma tag lida em voz alta por engano estraga a tomada, e a
  entrega muda entre takes. Testar em 1 cena antes de adotar.
- **Concorrência:** por plano, 2 requisições simultâneas (Free) a 15
  (Scale/Business) em Multilingual v2; o dobro em Flash. O pipeline
  deste projeto é sequencial por cena — não há risco de estourar o
  limite, e não há retry em loop (429 = aguardar).
- **Pronúncia pt-BR:** escrever números por extenso quando a leitura
  importa ("dois de julho de mil novecentos e noventa e sete"),
  siglas com pontos ou por extenso ("B-C-B" ou "Banco Central"),
  nomes estrangeiros com grafia fonética entre parênteses na primeira
  ocorrência. Revisar a narração ouvindo 1 cena antes de gerar tudo.

### 1.4 Chunking — confirmado

O limite do projeto (2.500 caracteres por chunk, corte em frase, nunca
misturar cenas) continua válido: está abaixo do menor limite de modelo
(v3: 5.000) e dá ~2,5 min de fala por chunk, o que facilita regravar
uma cena sem refazer o vídeo. Nenhuma mudança de código aqui.

## 2. Visuais — Veo/Flow e a decisão stills-first

### 2.1 Veo 3.1 / Google Flow — o que cabe e o que não cabe

- **Encontrado:** Veo 3.1 gera clipes de **4, 6 ou 8 segundos** por
  geração (1080p, com som). Não existe "vídeo de 12 minutos" em uma
  chamada. Fontes: Aliteq, 18/11/2026
  (https://aliteq.com/veo-3-1); Predis, 28/11/2026
  (https://predis.ai/resources/veo-3-pricing/).
- **Custo (referência, conferir na fonte):** no Google Cloud, Veo 3.1
  Standard ≈ US$ 0,40/s (8 s ≈ US$ 3,20); Lite ≈ US$ 0,05/s (8 s ≈
  US$ 0,40); Fast ≈ US$ 0,10–0,12/s. No Flow, por créditos: Lite 10
  créditos, Fast 20, Quality 100 por clipe de 8 s; todo Google account
  recebe 50 créditos Flow por dia. Um documentário de 12 min precisaria
  de ~90 clipes de 8 s — inviável em custo e em consistência visual.
- **Mudança iminente — anotada:** segundo as fontes, **Veo 3.1 Fast e
  Quality saem do Flow em 05/12/2026**, restando o Lite (e o Omni
  Flash). Ou seja: na semana da produção, o único Veo no Flow pode ser
  o Lite. **Conferir no Flow antes de planejar qualquer clipe.**
- **Decisão do projeto (inalterada, agora fundamentada): stills-first.**
  A base do vídeo são imagens paradas (ilustração, mapa, linha do
  tempo, gráfico, foto licenciada) com movimento Ken Burns no ffmpeg.
  Veo entra, no máximo, em 1–2 planos (abertura ou fecho, 8 s cada),
  nunca como espinha dorsal. Novo guardrail **V13** (ver
  `.antigravity/GUARDRAILS.md`).

### 2.2 Imagens paradas — consistência é o produto

- **Encontrado:** em documentário, o fluxo que funciona é
  narração → stills → movimento restrito. Gerar o vídeo primeiro
  falha: rostos mudam, detalhe de época dissolve, clipes longos
  derivam. Travar o estilo antes de gerar em massa: 3–5 imagens de
  prévia (plano geral, personagem, ambiente, mapa, cena de ação),
  aprovar, e só então gerar o conjunto. Personagens estilizados
  (ilustração 2D) por padrão; evitar humano fotorrealista. Fontes:
  documentary-video SKILL
  (https://github.com/kimtung/test/blob/HEAD/.claude/skills/documentary-video/SKILL.md);
  ManifoldGen, 11/08/2026
  (https://manifoldgen.com/blog/documentary-videos-with-ai);
  Naravid (https://www.naravid.com/blog/how-to-make-faceless-videos-with-ai-images).
- **O que muda:** novo guardrail **V14** — estilo visual travado
  (prévia de 3–5 imagens aprovada) antes de gerar o conjunto de
  imagens do vídeo; e `specs/VISUALS.md` ganha a regra de
  consistência (mesma frase de estilo em todos os prompts, mesma
  paleta, mesma roupa/cabelo do personagem, foto real primeiro
  quando existir — Wikimedia Commons — e ilustração rotulada como
  ilustração quando não houver foto real).
- **O que evitar (risco YouTube):** imagem de IA genérica e repetitiva
  em vários vídeos = conteúdo genérico/repetitivo, que não monetiza.
  Cada cena precisa de um visual próprio, ligado à narração daquele
  trecho — nunca o mesmo fundo para cenas diferentes.

### 2.3 Música

Trilha original ou licenciada (YouTube Audio Library é a rota sem
custo e sem risco). Nada de música com direitos. O projeto já prevê
ducking e alvo -14 LUFS — ver §3.

## 3. ffmpeg — montagem e áudio (confirmado + 1 correção)

### 3.1 Montagem de stills

- **Encontrado:** padrão consagrado — `-loop 1` por imagem,
  `zoompan` com zoom lento (ex.: `z='min(zoom+0.0015,1.5)'`,
  `d=150` para 5 s a 30 fps), `scale` com
  `force_original_aspect_ratio=decrease` + `pad` para 1920x1080,
  `format=yuv420p`, `-crf 18–23`, xfade 0,7 s entre cenas. Fonte:
  Cloudinary (https://cloudinary.com/blog/questions/how-to-create-videos-from-images-using-ffmpeg).
  O projeto já usa essa gramática; **nenhuma mudança de código** —
  só a documentação em `specs/RENDER.md` ganha os valores de
  referência.
- **Dica de qualidade encontrada:** escalar a imagem para o dobro
  antes do zoompan evita tremor/pixelação no zoom. Como o projeto
  gera o plano (não executa), isso fica como nota no plano de
  montagem — aplicar na hora de gerar as imagens (exportar em
  3840x2160 quando possível).

### 3.2 Capítulos (ffmetadata) — correção de código (v0.1.1)

- **Encontrado:** formato `;FFMETADATA1` com `[CHAPTER]`,
  `TIMEBASE=1/1000`, `START`/`END` em milissegundos. Fonte: B2Kedits
  CLAUDE.md
  (https://github.com/efepius/b2kedits/blob/HEAD/CLAUDE.md).
- **Bug corrigido:** `build_ffmetadata()` usava fim fixo de
  início+60 s. Capítulos com menos de 60 s entre si (ex.: no exemplo,
  "A aposta de Fraga" 03:12 → "As crises gêmeas" 03:28, 16 s) se
  sobrepunham. Agora o fim de cada capítulo é o início do próximo e
  o último termina na duração total das cenas (690 s no exemplo).
  Teste em `tests/test_assembly.py`.

### 3.3 Áudio — loudness e ducking (confirmado)

- **Encontrado:** alvo YouTube **-14 LUFS, true peak -1 dBFS,
  LRA 11**; `loudnorm` em duas passadas (medir, depois aplicar com
  os valores medidos e `linear=true`) é o padrão para o entregável
  final; single-pass é aproximado e bombeia em fala real.
  Ducking com `sidechaincompress` (música comprimida pela voz):
  threshold 0,02–0,05, ratio 8, attack 5–20 ms, release 200–500 ms;
  música a 15–20% do nível da narração quando não há ducking.
  Fontes: ffmpeg-audio-mastering SKILL
  (https://github.com/craftos-dev/craftbot-agent-bundles/blob/HEAD/agents/video-creator/skills/ffmpeg-audio-mastering/SKILL.md);
  audio-mixing-patterns
  (https://github.com/vito-halo/orchestkit/blob/HEAD/src/skills/audio-mixing-patterns/SKILL.md);
  offload-harness (medição em ffmpeg 8.1.2)
  (https://github.com/dmmdea/offload-harness/blob/HEAD/skill/ffmpeg/reference/06-audio.md).
- **O que muda:** `specs/RENDER.md` passa a registrar a receita de
  duas passadas do `loudnorm` como passo final obrigatório antes do
  upload (o plano de montagem atual não a inclui — aplicar na
  montagem real, ver `docs/PRODUCTION_GUIDE.md` §5). O alvo -14 LUFS
  já estava no projeto e foi confirmado.

### 3.4 Legendas (SRT) — divergência honesta encontrada no exemplo

- **Encontrado no pack do primeiro vídeo:** a narração do pack de
  exemplo tem 4.528 caracteres ≈ 4,5 min de fala, mas as cenas
  somam 690 s (11,5 min). O SRT gerado termina a última fala aos
  ~10:31, e há trechos longos de cena sem fala (ex.: cena 3, 120 s
  de cena para ~40 s de fala). **Isso não é bug do gerador — é o
  pack de exemplo, cuja narração é condensada.** O roteiro completo
  do dark-script-engine para o mesmo caso tem ~1.650 palavras
  (≈ 10.000 caracteres ≈ 10 min de fala) e preencheria o vídeo.
- **Regra de produção (nova, em `docs/PRODUCTION_GUIDE.md` §4):**
  depois de gerar o áudio real, medir cada MP3 com `ffprobe` e
  **re-temporizar** as cenas pela duração real do áudio; regenerar
  SRT e ffmetadata a partir das durações medidas e re-conferir V07.
  Nunca subir um vídeo com cenas longas em silêncio.

## 4. YouTube — checklist de publicação (confirmado)

- **Capítulos:** primeiro timestamp 00:00, no mínimo 3, em ordem
  crescente, cada capítulo com ao menos 10 s. Os capítulos manuais
  da descrição substituem os automáticos. Escrever a partir do
  arquivo final exportado, não do roteiro. Fontes: Sprizzy
  (https://sprizzy.com/blog/youtube-studio-upload-tools-how-to-use-them-effectively/);
  Cutroom (https://cutroom.editorialdeskmedia.com/guides/youtube-upload-checklist).
- **Descrição:** limite 5.000 caracteres; as 2 primeiras linhas
  carregam o resumo (só elas aparecem antes de "Mostrar mais");
  depois capítulos, bibliografia e links. Título: limite de 100
  caracteres. Tags importam pouco (título, thumbnail e descrição
  importam mais) — não encher a descrição de tags (spam).
- **Divulgação de IA:** marcar "Conteúdo alterado ou sintético" no
  upload do YouTube Studio para conteúdo realista gerado/alterado
  por IA. A divulgação é no Studio, não só no texto da descrição.
  Falhas repetidas arriscam remoção ou suspensão do YPP. O projeto
  já exige `ai_disclosure=true` (V06) — confirmado, sem mudança.
- **Thumbnail:** imagem personalizada 1280x720, nunca frame
  automático; precisa de conta verificada por telefone.
- **Revisão final:** assistir ao vídeo inteiro após a renderização
  (V09) e re-conferir capítulos contra o arquivo final (V07).

## 5. O que NÃO foi verificado (ficar para a hora de rodar)

- Preço vigente do ElevenLabs e do Veo no dia da produção.
- Se o Veo 3.1 Fast/Quality realmente saiu do Flow em 05/12/2026.
- Se a conta do Alvaro no ElevenLabs é plano por assinatura ou
  tarifa de API (muda o custo real).
- Disponibilidade do modelo `eleven_multilingual_v4` e da voz
  escolhida em pt-BR no dia da produção.
- Preço do Google Cloud TTS (fallback) e do Imagen — sem taxa
  definida neste projeto.

## 6. Antigravity 2.0 — três vídeos de referência (2026-12-04)

> Segunda rodada de pesquisa: 3 vídeos sobre fazer vídeos com o
> Antigravity 2.0, usados como inspiração de técnica e fluxo — nunca
> como fonte de narração, imagem ou música (nada foi copiado deles).
> O que mudou por causa deles está em `docs/CHANGELOG.md` (v0.1.2).

### 6.1 "Antigravity 2.0 EDIT my Entire YouTube Video" — AndyNoCode

- **Fonte:** https://youtu.be/bSDchFpCffk — descrição pública verificada
  em 2026-12-04. O autor deu ao Antigravity 2.0 uma semana de notícias
  de IA e pediu um episódio de YouTube; do primeiro prompt de pesquisa
  ao corte final, com o resultado exibido aos 10:50 e os cortes
  alinhados à narração. Modelos citados: Neon, Hydrogen e Orchestrator.
- **O que foi encontrado (técnicas mostradas):**
  - **(a)** Usar `/browser` para achar uma história e comparar as
    visualizações dela com os uploads recentes do mesmo canal.
  - **(b)** Usar `/swarm` para estudar seis transcrições e transformar
    o aprendizado numa skill de roteiro.
  - **(c)** Dar ao Neon uma palavra específica da narração para
    disparar um motion graphic.
  - **(d)** Conferir o que está na tela em cada timestamp de B-roll
    antes de usar o clipe.
  - **(e)** Montar o episódio, assistir à abertura e exportar um
    MP4 em 1080p.
- **O que muda neste projeto:**
  - **(a)** → etapa 0, seleção de história por evidência
    (`stages/story_selection.py`, comando `story-select`): tabela
    JSON humana com views reais; ranking por views/dia (não views
    totais, para não favorecer vídeo antigo); exige ≥ 3 vídeos.
    View count nunca é inventado pelo gerador.
  - **(b)** → skill de transcrições (`specs/TRANSCRIPT_SKILL.md`,
    `stages/transcript_skill.py`, template
    `templates/skill-transcript-study.md`): 6 observações agregadas
    (hook, tom, frase média, beat, frases banidas); validação do
    roteiro contra a skill. Nenhum texto de transcrição é copiado.
  - **(c)** → gatilhos de motion graphics (`stages/motion_graphics.py`):
    palavra da narração dispara um gráfico nomeado (máx. 2 por cena);
    gatilho que não ocorre na narração é erro.
  - **(d)** → guardrail novo **V15** (verificação de B-roll no
    timestamp: o que está na tela, se combina com a narração,
    fonte/licença; `stages/broll.py`).
  - **(e)** → passo final de pré-visualização no plano de montagem
    (assistir à abertura 0–30 s e conferir se os cortes acompanham
    a narração antes de considerar a exportação 1080p concluída).
- **Ainda não verificado:** o pack de prompts do vídeo (comunidade
  AndyNoCode) não foi consultado — as técnicas acima vêm só da
  descrição pública; os modelos Neon/Hydrogen/Orchestrator são do
  Antigravity e não têm equivalente neste CLI Python.

### 6.2 "Forget CLAUDE… This AI Creates Any VIDEO STYLE (FOR FREE)" — Investelab / Ultimato AI

- **Fonte:** https://youtu.be/tmgwfcIcD0w — descrição pública verificada
  em 2026-12-04. "In this video, I show you how to create videos
  using Google Antigravity, without needing Claude, ChatGPT, or
  Higgsfield." Motion graphics via link de artefato do Claude.
- **O que foi encontrado:** o Antigravity sozinho produz vídeos em
  qualquer estilo — o gerador não pode depender de Claude, ChatGPT
  ou Higgsfield para funcionar.
- **O que muda neste projeto:** presets de estilo em
  `config/styles.yaml` (`specs/STYLES.md`, `--style` no CLI): 4
  presets — `documentary-illustrated` (padrão, estilo Fraga/Soros),
  `news-explainer`, `motion-graphics-heavy`, `minimal-text` — cada
  um com paleta, tipografia, mix visual, música e ritmo. O estilo é
  validado antes do pipeline; estilo desconhecido = erro.
- **Ainda não verificado:** o conteúdo do vídeo em si (só a descrição
  foi lida); o link de artefato do Claude citado na descrição não foi
  aberto nem usado — este projeto não depende dele.

### 6.3 "Building Real-Time Animation with Gemini 4 Argon" — Google Antigravity

- **Fonte:** https://youtu.be/T2Wfds62ZjM — descrição pública verificada
  em 2026-12-04 (canal oficial Google Antigravity). "Using Gemini 4
  Argon inside Antigravity to create real-time animation, generative
  audio, and custom tool-building powered exclusively by code,
  without external media assets."
- **O que foi encontrado:** animação em tempo real, áudio generativo
  e ferramentas criadas por código, sem nenhum asset de mídia externo.
- **O que muda neste projeto:** visuais por código
  (`specs/CODE_VISUALS.md`, `stages/code_visuals.py`, template
  `templates/code-animation.md`): 3 padrões — `number-counter`,
  `timeline-sweep`, `map-highlight` — como arquivos HTML autocontidos
  (CSS + JS inline, offline). Guardrail novo **V16**: HTML que
  referencia asset externo é reprovado (`is_self_contained()`).
- **O que NÃO foi adotado:** áudio generativo por código (a trilha
  continua original/licenciada, V08) e ferramenta interativa em
  tempo real (fora do escopo: o gerador produz planos e arquivos,
  não um app).
- **Ainda não verificado:** detalhes da API do Gemini 4 Argon (só a
  descrição foi lida); a animação por código aqui é HTML estático
  gerado pelo pipeline, não renderização em tempo real no Antigravity.

## 7. Edição com IA — Viccari e Lucas Leite (2026-12-04)

> Terceira rodada de referências: dois vídeos sobre editar com IA
> indicados pelo Alvaro. O método destilado — sem copiar narração —
> está em `docs/REFERENCIAS-EDICAO-IA.md`; aqui fica só o resumo.

- **Jonny Viccari** ("O Curso de Edição de Vídeo com IA MAIS CURTO do
  Brasil", 2 min 10 s, https://youtu.be/6blxNeyvc-Q): antes de editar,
  montar um manual estético (`design.md`) a partir de fontes, cores e
  referências visuais; briefing de edição explícito; preview assistido
  por inteiro com feedback salvo na memória/skills; editar pelo menos
  10 vídeos antes de julgar o método.
- **Lucas Leite** ("Como eu edito meus vídeos com Claude Code", 8 min
  46 s, https://youtu.be/W7E7Ln0z6aY): fluxo em 8 passos — preparação,
  transcrição por palavra (WhisperX), cortes, **motion map** (o passo
  mais importante: planejar tudo antes de animar, incluindo câmera),
  assets, motion graphics por código (HyperFrames), zooms com face
  tracking (YuNet), efeitos sonoros por movimento — com skill mestra,
  limpeza de chat por passo e caderno de aprendizado que vira regra
  permanente. Skill gratuita: https://github.com/LeiteZ/fluxo-de-edicao.
- **O que muda neste projeto:** nada de código nesta rodada — só o
  backlog priorizado de 8 specs no arquivo de referência (§4): motion
  map como artefato com aprovação (P1), caderno de aprendizado (P1),
  plano de SFX por evento (P1), SRT por palavra via WhisperX (P2),
  zooms dinâmicos (P2), `design.md` por canal (P2), lista de assets
  pendentes (P3) e captura determinística do HTML para vídeo (P3).
- **Ainda não verificado:** o conteúdo da skill `fluxo-de-edicao` além
  do README/descrição pública (não clonada); os valores de custo do
  Claude Pro relatados no vídeo são relato do autor, não tarifa
  oficial.
