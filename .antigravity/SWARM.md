# /swarm — quando usar, e quando NÃO usar

> Pesquisa de 2026-12-03 (Porto Bank) a partir da documentação oficial do
> Google Antigravity: https://antigravity.google/docs/swarm
> O `/swarm` executa uma equipe de agentes nomeados que dividem a tarefa,
> trabalham em paralelo e coordenam num quadro compartilhado.

## 1. Regra deste projeto (vale para todas as fases)

**`/swarm` só para fase ampla que se divide de forma limpa em lanes sem
colisão de arquivos. Tarefa pequena ou focada resolve com agente único —
sem swarm.** Uma fase = no máximo um swarm. Nunca duas fases no mesmo `/swarm`.

## 2. Decisão rápida

| Situação | Modo | Por quê |
|---|---|---|
| Pergunta rápida, tarefa focada, poucos arquivos | **Agente único** | Mais rápido, sem custo de coordenação |
| Problema difícil, não amplo (bug duro, algoritmo) | **`/boost`** | Profundidade, não paralelismo |
| Fase ampla, divisível em lanes sem colisão | **`/swarm`** | Paralelismo real, com verifier |
| Projeto multi-marco, de horas a dias | **`/teamwork`** | Fora do escopo deste harness |

## 3. Como funciona (resumo oficial)

1. O **coordinator** divide a tarefa em lanes e dá um brief público a cada worker.
2. Cada **worker** implementa só os seus arquivos, na sua própria conversa.
3. Um **`@verifier`** (1 a cada 2–4 workers, em **modelo diferente** dos workers)
   lê o diff real, roda os testes e devolve o problema ao autor.
4. Todos falam no **board**; `@monitor` só fala se todos ficarem em silêncio.
5. O coordinator **não escreve código**; ele distribui, julga e reporta ao humano.

## 4. Custo — leia antes de rodar

Todo worker é um agente próprio: **um swarm consome quota muito mais rápido
que uma única conversa**. Mitigações: no máximo 4 workers + 1 verifier + 1 docs
por fase; workers com modelo mais leve; lanes sem colisão; se a quota acabar,
pause — o swarm pausa, não reinicia sozinho.

## 5. Como rodar (App e CLI)

No Antigravity App: digite `/swarm`, cole o prompt da fase (em
`.antigravity/prompts/fase-XX.md`) e acompanhe em **Board / Members / Graph**.
No CLI (`agy`): mesmo fluxo; `/swarm board` (ou `Alt+S`) abre o board.

## 6. Checklist antes de cada /swarm

- [ ] A fase é ampla e se divide em lanes sem colisão (se não, use agente único)
- [ ] Fase anterior com `APROVADO FASE X` em `docs/CHANGELOG.md`
- [ ] Prompt da fase copiado integralmente de `.antigravity/prompts/fase-XX.md`
- [ ] Verifier em modelo diferente dos workers (diga isso no prompt)
- [ ] Branch Git limpa — swarm parte de um estado conhecido
