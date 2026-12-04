# HARNESS — Gerador de Vídeo Dark

> Contrato de controle para os agentes do Google Antigravity.
> Se uma instrução deste arquivo conflitar com um palpite do agente, vale este arquivo.
> Detalhe de produto em `specs/`; guardrails em `GUARDRAILS.md` (V01–V16).

## 1. Princípio

**Uma fase por vez. Spec-first. Gate provado. Humano aprova.**

Nenhum agente avança de fase sem: entregar os artefatos da fase, provar o Gate
com evidência (log, teste), atualizar a documentação e receber `APROVADO FASE X`.

## 2. Papéis

| Papel | Quem | Faz | Não faz |
|---|---|---|---|
| Coordinator | Conversa `/swarm` | Divide a fase em lanes sem colisão, julga o retorno, reporta ao humano | Não escreve código |
| Worker | `@nome-da-lane` | Implementa só a sua lane / seus arquivos | Não toca arquivo de outro worker |
| Verifier | `@verifier` (1 a cada 2–4 workers) | Lê o diff real, roda os testes, devolve o problema a quem escreveu | Não corrige o código diretamente |
| Monitor | `@monitor` | Dorme; só fala se todos ficarem em silêncio antes de terminar | Não implementa |
| Docs | `@docs` | Atualiza README / CHANGELOG / specs ao fim da fase | Não inventa endpoint, campo ou fluxo |

Em modo sem `/swarm` (agente único), o mesmo agente executa em sequência:
Implementer → Reviewer → Docs — e declara cada passo.

## 3. Swarm: quando usar (regra explícita)

**`/swarm` só para fase ampla que se divide de forma limpa em lanes sem
colisão de arquivos. Tarefa pequena ou focada resolve com agente único.**
Uma fase = um swarm, no máximo. Nunca duas fases no mesmo `/swarm`.
A decisão rápida (agente único vs `/swarm` vs `/boost`) está em `SWARM.md` §2.

## 4. Spec-first

- Se não está em `specs/`, não implementa.
- Mudança de spec exige aprovação humana **antes** de implementar e entrada
  em `docs/CHANGELOG.md`. Código que diverge da spec é bug, não evolução.

## 5. Padrões de código

- Um módulo por estágio em `src/dark_video_generator/stages/`; máx. **150 linhas
  por função**, uma responsabilidade por função; I/O isolado em `pipeline.py` e `cli.py`.
- Taxas e limites só em `config/providers.yaml` (com `verified_at`) — nunca no código.
- Logs estruturados; envelope de erro do CLI: mensagem em pt-BR + código de saída
  (0 sucesso, 1 validação/bloqueio, 2 uso).

## 6. Definition of Done (global — vale para todas as fases)

- [ ] Artefatos da fase entregues, nos caminhos definidos no prompt
- [ ] Gate técnico provado com evidência anexada na resposta
- [ ] Guardrails V01–V16 revisados, sem violação aberta
- [ ] Testes da fase passando (`python -m pytest -q`)
- [ ] Docs atualizadas: `README.md`, `docs/CHANGELOG.md` + spec afetada
- [ ] Nenhum segredo, token ou dado real em código, docs ou logs
- [ ] Humano aprovou: `APROVADO FASE X`

## 7. Regras de documentação

- Ao concluir qualquer fase, atualizar a documentação **antes** de declarar o Gate.
- Documentar o que foi entregue e provado — nunca o que foi planejado.
- Nenhum arquivo de docs pode conter TODO, placeholder ou chave real.

## 9. Anotações de pesquisa — 2026-12-04

Pesquisa de produção registrada em `docs/RESEARCH.md` (não duplicada
aqui — este arquivo fica enxuto). Guia prático em
`docs/PRODUCTION_GUIDE.md`; ficha do primeiro vídeo em
`docs/PRIMEIRO_VIDEO.md`. Resumo do que mudou por causa da pesquisa:

- **ElevenLabs v3:** só `stability` + `speed` funcionam; os demais
  campos de voice_settings não são enviados para `eleven_v3` (correção
  em `providers/elevenlabs.py`, teste em `test_elevenlabs_config.py`).
  Preço: fontes divergem (US$ 0,08 × US$ 0,10 / 1.000 caracteres) —
  conferir elevenlabs.io/pricing antes de rodar.
- **Visuais:** Veo 3.1 faz no máximo 8 s por clipe; documentário longo
  é stills-first + Ken Burns (guardrail novo **V13**). Estilo visual
  travado com prévia de 3–5 imagens antes de gerar o conjunto
  (guardrail novo **V14**).
- **Montagem:** ffmetadata corrigido (fim do capítulo = início do
  próximo); loudness final em duas passadas para -14 LUFS.
- **Narração condensada:** o pack de exemplo tem ~4,5 min de fala
  para 12 min de vídeo — re-temporizar pelas durações reais do áudio
  antes de montar (ver `docs/PRIMEIRO_VIDEO.md` §2).
- **Lacuna conhecida:** não há comando `narrate` no CLI em v0.1.1;
  o áudio real sai pelo provedor em Python ou pelo Dashboard (ver
  `docs/PRODUCTION_GUIDE.md` §4).

## 10. Anotações de pesquisa — Antigravity 2.0 (2026-12-04)

Três vídeos de referência, análise em `docs/RESEARCH.md` §6 (não
duplicada aqui — este arquivo fica enxuto):

- **"Antigravity 2.0 EDIT my Entire YouTube Video" (AndyNoCode):**
  escolher a história comparando views de uploads recentes do mesmo
  canal (`story-select`, etapa 0); estudar 6 transcrições e destilar
  uma skill de roteiro (`specs/TRANSCRIPT_SKILL.md`); palavra da
  narração dispara motion graphic (gatilhos, máx. 2 por cena);
  conferir o que está na tela em cada timestamp de B-roll antes de
  usar o clipe (**V15**); montar, assistir à abertura e exportar
  1080p (passo final de pré-visualização no plano de montagem).
- **"Forget CLAUDE… This AI Creates Any VIDEO STYLE (FOR FREE)"
  (Investelab / Ultimato AI):** o Antigravity sozinho produz vídeos
  em qualquer estilo — nenhuma etapa do pipeline depende de Claude,
  ChatGPT ou Higgsfield. Presets de estilo em `config/styles.yaml`
  (`specs/STYLES.md`), escolhidos com `--style`.
- **"Building Real-Time Animation with Gemini 4 Argon" (Google
  Antigravity):** animação por código, sem asset de mídia externo —
  visuais `code-animation` (contador, linha do tempo, destaque de
  mapa), HTML autocontido e offline (**V16**, ver
  `specs/CODE_VISUALS.md`).

## 10b. Anotações — v0.1.3 Slides, custos e UI (2026-12-04)

Detalhe em `specs/SLIDES.md`, `docs/COSTS.md` e `specs/UI.md` (este
arquivo fica enxuto).

- **Slides → vídeo:** estágio `stages/slides.py` + CLI `slides`
  (.pptx, pasta de imagens ou PDF; 1 slide = 1 cena; narração das
  notas; enquadramento com pad, nunca corta texto).
- **Custos:** ledger `out/cost-ledger.jsonl` (toda execução registra;
  dry-run nunca soma como gasto); `cost-report`; guardrail V17.
- **Prompt pack v2.1:** `data_cards` + `chart_prompts` do motor v0.3.0;
  a cena "Os números" vira code-animation (V16). v2.0 segue aceito.
- **UI web:** uma tela em `web/` + `serve.py` (`python -m
  dark_video_generator.serve`); chama o CLI/pipeline existente, não
  reescreve o motor. Ver `specs/UI.md`.

## 10c. Anotações — v0.2.0 Provedor Muse + backlog P1 (2026-12-04)

Detalhe em `specs/MUSE_PROVIDER.md`, `specs/MOTION_MAP.md`,
`specs/APRENDIZADO.md`, `specs/SFX.md`, `specs/RENDER.md` §5–§6 e
`docs/PROVIDERS-LOCAIS.md` (este arquivo fica enxuto).

- **Provedor Muse:** o motor emite `render-manifest.json` por vídeo
  (prompts exatos, narração, motion map, SFX, design) e o CLI
  `muse-render` valida os assets devolvidos pelo agente, monta com
  ffmpeg, queima legendas, normaliza loudness (-14 LUFS, duas passadas)
  e audita. O CLI Python NUNCA chama os modelos do Muse diretamente.
  Sem `--approve`, só valida. Motion map não aprovado bloqueia a render.
- **Backlog P1 do estudo Viccari/Leite:** motion map como artefato
  próprio com gate de aprovação; caderno de aprendizado por canal
  (`aprendizado.md`, candidato a V18 — proposta, não regra ativa);
  plano de SFX por evento (pasta local primeiro, −18 dB, nunca sobre a
  narração); `design.md` por canal acima dos presets; SRT por palavra
  (medido com faster-whisper quando instalado, estimado por divisão
  proporcional quando não — sempre rotulado).
- **Provedores locais verificados de fato:** Piper TTS pt-BR funciona
  (`pt_BR-faber-medium`, voz neural, US$ 0,00 — ouvir 1 cena antes de
  adotar como narração final); faster-whisper funciona com o fix
  `av==13.1.0` (o `av` 19 padrão quebra); espeak não é voz aceitável
  para YouTube. ElevenLabs continua sendo a primeira opção de narração.

## 11. O que o agente nunca faz sem pedir

- Montar ou publicar sem `--approve` e revisão humana (V09).
- Publicar automaticamente no YouTube ou baixar o MP4 final.
- Mudar `specs/API_CONTRACT.md`, `specs/DATA_MODEL.md` ou taxas em `config/`.
- Usar chave real, dado real ou voz clonada sem direitos.
- Avançar de fase, mesmo que "só falte um detalhe".
