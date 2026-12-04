# REFERÊNCIAS — Edição com IA: Viccari e Lucas Leite

> 2026-12-04. Dois vídeos de referência indicados pelo Alvaro para o
> "motor" (dark-video-generator / dark-script-engine). Método e estrutura
> resumidos com palavras próprias — **nenhum trecho de narração ou
> transcrição foi copiado para este arquivo**. As transcrições foram
> obtidas com `youtube-transcript-api` e estudadas fora do repositório
> (em `/tmp`, não versionadas); o que está aqui é só o método destilado.
> O guia prático de produção continua em `docs/PRODUCTION_GUIDE.md`; a
> pesquisa de produção, em `docs/RESEARCH.md` (§7 aponta para cá).

## Fontes

| # | Vídeo | Autor | Duração | Publicado |
|---|---|---|---|---|
| 1 | "O Curso de Edição de Vídeo com IA MAIS CURTO do Brasil" | Jonny Viccari | 2 min 10 s | 2026-10-19 |
| 2 | "Como eu edito meus vídeos com Claude Code (fluxo completo)" | Lucas Leite | 8 min 46 s | 2026-11-03 |

- Vídeo 1: https://youtu.be/6blxNeyvc-Q
- Vídeo 2: https://youtu.be/W7E7Ln0z6aY

- Vídeo 2 — skill gratuita do autor: https://github.com/LeiteZ/fluxo-de-edicao
  (MIT; entrevista que monta o fluxo de edição do usuário no Claude Code;
  verificado por terceiros em 2026-11-23, commit `703561d`, ~152 stars).
  **Não clonado nem instalado** — só o README e a descrição pública foram
  consultados. A skill não edita vídeo: são arquivos de texto que ensinam
  o agente a escrever os scripts na primeira execução de cada etapa.

## 1. Jonny Viccari — o curso mais curto

### 1.1 O método, em 6 movimentos

1. **Base:** assinatura Claude ou Codex (Pro/Max) + agente instalado na
   máquina; o agente instala as próprias ferramentas; erro vira
   screenshot devolvido ao agente, que resolve sozinho.
2. **Pasta por vídeo** aberta no agente; instalar as ferramentas e skills
   indicadas (Whisper, Video Utils — gratuitas, na descrição do vídeo).
3. **O diferencial: manual estético antes de editar.** Jogar na pasta
   fontes, cores, edições que se admira, referências visuais e prints
   do Pinterest — tudo que define o gosto — e pedir ao agente para
   transformar isso num manual estético (`design.md`), lido toda vez
   que o agente abre o projeto. Sem isso, o resultado tende ao genérico.
4. **Briefing de edição explícito:** gravar, soltar o bruto na pasta e
   dizer exatamente como editar — muitos ou poucos cortes, tirar erros,
   música, efeitos sonoros, gráficos, imagens da internet, trechos
   citados, animações, texto na tela, edição pesada ou leve.
5. **Música licenciada:** conectar ao Epidemic Sound para buscar trilha
   livre de direitos (assinatura).
6. **Pré-visualização + feedback como a um editor humano:** assistir ao
   preview inteiro, apontar tudo o que precisa corrigir e mandar o
   agente **salvar as correções na memória e nas skills de edição** —
   o próximo vídeo já nasce melhor.

### 1.2 A regra de expectativa

O primeiro vídeo não fica bom. Levaram 3–5 vídeos até ficar
"razoavelmente aceitável". **Editar pelo menos 10 vídeos antes de
julgar o método.** Essa regra vale para o motor também: os primeiros
vídeos do canal são treino do fluxo, não o padrão final.

### 1.3 O que difere do que o motor já faz

- O motor já tem presets de estilo (`config/styles.yaml`, 4 presets) e
  trava de estilo (V14: prévia de 3–5 imagens aprovada). O que falta é
  a camada **por canal e gerada a partir de referências**: um
  `design.md` vivo (fontes, cores, ritmo, referências), em vez de um
  preset fixo escolhido no CLI.
- O motor já tem revisão humana (V09), mas não tem o **caderno de
  aprendizado**: correções que viram regra permanente para os próximos
  vídeos. Hoje cada vídeo recomeça do zero em gosto.
- A instalação automática de ferramentas pelo agente não se aplica ao
  CLI Python (aqui é `requirements.txt` + `.env`); o equivalente no
  motor é `check-providers` / `check-ffmpeg`, que já existem.

## 2. Lucas Leite — o fluxo em 8 passos

### 2.1 O contexto

Vídeo talking-head (pessoa falando para a câmera), editado pelo Claude
Code. O autor é cineasta há 10+ anos e dizia achar fracos os resultados
de edição com IA — até montar este fluxo. A tese: **não existe um prompt
mágico**; existe um sistema com um pouco de tempo e atenção por vídeo,
bem acima da média. O humano define estilo, aprova o mapa e diz o que
está bom — a IA faz o trabalho mecânico.

### 2.2 Os 8 passos (resumo do método)

| Passo | Nome | O que acontece |
|---|---|---|
| 0–1 | Preparação | O agente entrevista o humano (briefing: o que é o vídeo, direção geral, comentários) e identifica os arquivos da pasta. |
| 2 | Transcrição | **WhisperX** (gratuito, roda na máquina) transcreve tudo marcando o tempo exato de **cada palavra**. É a base de toda a edição. O agente instala as ferramentas sozinho. |
| 3 | Cortes | O agente identifica pausas, falas e texto; corta erros e monta a estrutura. Se houver roteiro na pasta, usa como base (não é obrigatório). **Primeira revisão humana**: o arquivo vai para o Premiere; correção volta ao agente ou é feita no Premiere e devolvida. |
| 4 | **Motion map** | **O passo mais importante.** Só planejamento, nenhuma animação ainda: o que aparece, em que momento, ritmo e estilo. Acertar o mapa economiza tokens (menos revisões depois). Aqui se define a densidade de animações (poucas ou muitas). O mapa também define **movimentos de câmera**: a motion conversa com a câmera — se a animação entra com zoom, a câmera dá zoom antes da transição. |
| 5 | Assets | O agente lê o mapa e lista tudo o que falta: ícones, screenshots, gravações de tela, imagens. Busca sozinho o que consegue; o que não consegue, pede ao humano. |
| 6 | Motion graphics | **HyperFrames** (programa que o agente instala) transforma código em vídeo. **Segunda revisão humana** no Premiere, com as motions já no tempo certo. Com o fluxo treinado, 1–2 revisões bastam. |
| 7 | Zooms de câmera | Zoom disfarça cortes, zooms dinâmicos, acompanhamento das animações, zoom de ênfase. Detalhe: a câmera **segue o rosto** (modelo YuNet de tracking facial). |
| 8 | Efeitos sonoros | O agente identifica os movimentos (nas motions e na câmera) e põe um som para cada um. Busca primeiro numa pasta local de SFX; o que falta, baixa do Epidemic Sound (assinatura/API). |

### 2.3 A orquestração

- **Skill mestra:** uma chamada orquestra os 8 passos; cada passo é uma
  skill (arquivo de instrução) que ensina o agente a fazer a tarefa do
  mesmo jeito toda vez.
- **Economia de tokens:** ao concluir cada passo, limpar o chat
  (`/clear`) ou abrir um novo — o histórico não cresce à toa. A skill
  mestra sabe em que passo parou e retoma mesmo em chat novo.
- **Caderno de aprendizado:** cada feedback e correção é anotado num
  arquivo de aprendizado na pasta; o humano escolhe o que vira regra
  permanente e o que sai. Cada vídeo entende melhor o gosto do autor.
- **Referências de estilo antes de tudo:** soltar clipes de animações
  que se admira para o agente analisar estilo, velocidade e ritmo — uma
  vez só, ou quando quiser atualizar o estilo. Sem isso, o resultado
  tende ao genérico mesmo com bom fluxo.
- **Revisão no Premiere é uma escolha:** pode ser qualquer editor, ou
  nenhum — o agente já entrega o vídeo pronto.
- **Custo (relato do autor, verificar na assinatura):** um vídeo
  animado consome ~20–30% do limite semanal do Claude Pro; corrigido
  depois para 5–10 vídeos/mês no fluxo pesado em animações
  (~US$ 2–4 por vídeo). Um editor profissional com essa qualidade
  custaria a partir de R$ 3.000 por vídeo, segundo o autor.

### 2.4 O que difere do que o motor já faz

- O motor é **narração-primeiro e documentário** (stills + narração
  gerada), não talking-head com bruto gravado. Por isso: não há "corte
  de erros" de fala nem tracking de rosto num apresentador — mas o
  **motion map, os assets, os zooms, os SFX e o caderno de aprendizado
  se aplicam do mesmo jeito**, adaptados a cenas e narração.
- O motor já tem gatilhos de motion por palavra da narração (máx. 2 por
  cena) e animação por código (V16, 3 padrões). O que falta é o **mapa
  como artefato próprio de planejamento com aprovação antes de
  renderizar** — hoje o gatilho nasce junto com o storyboard, sem
  densidade, ritmo ou movimento de câmera.
- O motor já re-temporiza cenas com ffprobe depois do áudio real, mas o
  SRT é **estimado por frase**; não há transcrição por palavra
  (WhisperX) como base de corte e sincronia.

## 3. Mapeamento — método → estágio do motor → status

| Método (fonte) | Estágio do motor | Status |
|---|---|---|
| Motion map: planejar o que aparece, quando, ritmo, densidade, movimento de câmera — antes de animar (Leite, passo 4) | 2 Storyboard / 4 Visuais (`motion_graphics.py`: gatilho por palavra, máx. 2/cena) | **Adaptar** — criar o mapa como artefato próprio (`motion-map.md`) com aprovação humana antes da renderização |
| Transcrição por palavra como base de corte e sincronia (Leite, passo 2; Viccari: Whisper) | 3 Narração (SRT estimado por frase; re-temporização com ffprobe após áudio real) | **Adaptar** — WhisperX (ou equivalente) para timings por palavra no áudio real, SRT final a partir deles |
| Assets: lista do que falta a partir do mapa, buscar ou pedir ao humano (Leite, passo 5) | 4 Visuais (manifesto de imagens/B-roll com licença, V15) | **Adaptar** — lista de assets pendentes derivada do motion map, com loop buscar-ou-pedir |
| Motion graphics por código, código → vídeo (Leite, passo 6, HyperFrames) | 4 Visuais (`code_visuals.py`, V16: HTML autocontido, 3 padrões) | **Adaptar** — falta a captura determinística do HTML para vídeo (hoje é gravação de tela manual, `PRODUCTION_GUIDE.md` §5) |
| Zooms de câmera: disfarçar cortes, ênfase, seguir animação; face tracking YuNet (Leite, passo 7) | 6 Montagem (Ken Burns `zoompan` em stills) | **Novo** — zooms dinâmicos e punch-ins no plano de montagem; face tracking só se houver apresentador/B-roll com rosto |
| Efeitos sonoros sincronizados a cada movimento (Leite, passo 8) | 5 Música (trilha original/licenciada + ducking, -14 LUFS) | **Novo** — plano de SFX por evento (motion/câmera), pasta local primeiro, fonte licenciada |
| Caderno de aprendizado: feedback vira regra permanente (Leite; Viccari: salvar na memória/skills) | 7 Publicação / V09 (revisão humana antes de montar e publicar) | **Novo** — arquivo de aprendizado por projeto + promoção humana de correção a regra |
| Manual estético `design.md` a partir de referências (Viccari) | Estilo (`config/styles.yaml`, 4 presets; V14: prévia de 3–5 imagens) | **Adaptar** — `design.md` por canal gerado de referências, lido em toda execução, acima dos presets |
| Revisão humana por etapa (cortes, mapa, motions) com retorno ao agente (Leite, passos 3 e 6) | V09 (revisão antes de montar e publicar) | **Adaptar** — gates de revisão por etapa (mapa e motions), não só no fim |
| Limpar o chat por passo para economizar tokens; skill mestra retoma onde parou (Leite) | Harness Antigravity (`/swarm` 1× por fase; tarefa pequena = 1 agente) | **Já existe** — o harness já é token-lean por desenho; registrar a equivalência, sem mudança |
| Instalação automática de ferramentas pelo agente (Viccari; Leite) | `check-providers` / `check-ffmpeg` | **Já existe** (equivalente CLI) — sem mudança |
| Música licenciada via Epidemic Sound (Viccari; Leite, passo 8) | 5 Música (trilha original ou licenciada, V08) | **Já existe** — Epidemic Sound só com assinatura; registrar como fonte opcional, sem dependência |

## 4. Backlog priorizado (só specs, sem código)

1. **P1 — `specs/MOTION_MAP.md` (novo).** Artefato `motion-map.md`
   entre storyboard e visuais: por cena, o que aparece, quando (tempo
   da narração), ritmo, densidade (poucas/muitas animações) e movimento
   de câmera associado. Gate de aprovação humana antes de renderizar
   qualquer motion. Reaproveita os gatilhos de `motion_graphics.py`.
2. **P1 — `specs/APRENDIZADO.md` (novo) + candidato a V18.** Caderno
   de aprendizado por projeto (`aprendizado.md` no `out/` do vídeo):
   cada correção humana registrada com data e cena; o humano promove
   correção a regra permanente. O pipeline lê o caderno no próximo
   vídeo do mesmo canal. Começa como arquivo manual, sem automação.
3. **P1 — `specs/SFX.md` (novo).** Plano de efeitos sonoros por evento:
   cada motion e cada zoom do mapa ganha um SFX (pasta local primeiro;
   Epidemic Sound só com assinatura; fallback gratuito: SFX da YouTube
   Audio Library). SFX nunca cobre a narração; nível abaixo da voz.
   Estende o estágio 5 (música e mix).
4. **P2 — Atualizar `specs/PIPELINE.md` §3 + `specs/RENDER.md`: SRT por
   palavra.** Depois do áudio real, transcrever com WhisperX (local,
   gratuito) e regenerar o SRT final a partir dos timings por palavra;
   o SRT estimado por frase vira rascunho. A re-temporização de cenas
   com ffprobe (regra atual) passa a usar os mesmos timings.
5. **P2 — `specs/ZOOMS.md` (novo).** Zooms de câmera no plano de
   montagem: punch-in para disfarçar corte de cena, zoom de ênfase na
   palavra-chave, zoom que acompanha a motion (câmera e motion
   conversam, como no passo 4 do Leite). Ken Burns em stills continua;
   zooms dinâmicos entram como eventos com tempo e amplitude. Face
   tracking (YuNet) só quando houver rosto em tela — fora do padrão
   dark, que é stills sem apresentador.
6. **P2 — `specs/STYLES.md` + V14: `design.md` por canal (adaptar).**
   Manual estético gerado a partir de referências do canal (fontes,
   cores, ritmo, prints, clipes admirados), lido em toda execução;
   os 4 presets continuam como ponto de partida, não como teto.
7. **P3 — Atualizar `specs/VISUALS.md`: lista de assets pendentes.**
   A partir do motion map, o manifesto de visuais passa a listar o que
   falta (ícone, screenshot, gravação) com origem (buscar / pedir ao
   humano) — o loop buscar-ou-pedir do passo 5 do Leite, adaptado a
   documentário.
8. **P3 — Atualizar `specs/CODE_VISUALS.md` §4: captura do HTML para
   vídeo.** Receita determinística (Chromium headless gravando o HTML
   autocontido) para transformar a animação por código em clipe de
   vídeo — substituindo a gravação de tela manual. Sem mudar V16.

## 5. O que NÃO adotar

- **Corte de erros de fala / jump cuts de talking-head:** o motor não
  tem bruto gravado — a narração é gerada a partir do roteiro. Não há
  o que cortar; o equivalente é re-temporizar cenas pelo áudio real.
- **Face tracking como padrão:** só faz sentido com apresentador em
  tela. No documentário dark (stills, sem rosto), é exceção, não regra.
- **Dependência de Claude Code / HyperFrames / Epidemic Sound:** o
  motor é um CLI Python independente; essas ferramentas são referências
  de método, não dependências. HyperFrames vira "captura de HTML" (item
  8); Epidemic Sound vira "fonte opcional com assinatura" (item 3).
- **Prompt mágico único:** os dois vídeos concordam que não existe.
  O motor já trabalha por estágios com gates — o backlog acima reforça
  isso, não o contrário.
