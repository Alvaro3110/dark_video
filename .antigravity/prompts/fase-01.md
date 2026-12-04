# /swarm — Fase 1 — Ingestão e validação

> Copie este prompt integralmente no `/swarm`. Uma fase por vez; Gate provado;
> humano aprova (`APROVADO FASE 1`). **Swarm só porque esta fase é ampla e se
> divide em lanes sem colisão** — se o escopo encolher, use agente único (ver `SWARM.md`).

## Objetivo

Implementar ingest.py: carregar e validar o prompt pack v2.0, recusando pack reprovado.

## Lanes (sem colisão de arquivos)

| Worker | Possui | Não toca |
|---|---|---|
| `@worker-1` | Arquivos da fase (ver spec afetada em `specs/`) | Arquivos de outro worker |
| `@worker-2` | Testes da fase em `tests/` | Código de outro worker |
| `@verifier` | Lê todos os diffs; roda `python -m pytest -q` e o CLI | Não edita código (devolve ao autor) |
| `@docs` | `README.md`, `docs/CHANGELOG.md`, spec afetada | Código |

**Verifier em modelo diferente dos workers.** Coordinator não escreve código.

## Gate de saída (provar com evidência)

- [ ] Artefatos da fase entregues nos caminhos definidos
- [ ] `python -m pytest -q` verde (log anexado)
- [ ] Guardrails V01–V16 revisados, sem violação aberta
- [ ] Docs atualizadas (README, CHANGELOG, spec afetada)
- [ ] Nenhum segredo, chave ou dado real no diff
- [ ] Humano aprovou: `APROVADO FASE 1`
