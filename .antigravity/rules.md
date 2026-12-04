# rules.md — regras always-on (mínimas)

> Só o essencial. O detalhe vive em `specs/` e `docs/` — leia quando a fase
> precisar. Não duplique regras aqui: aponte para o arquivo-fonte.

1. **Uma fase por vez, spec-first, Gate provado, humano aprova.** Ver `HARNESS.md`.
2. **Swarm só para fase ampla** em lanes sem colisão; tarefa pequena = agente único. Ver `SWARM.md`.
3. **Pack reprovado ou sem divulgação de IA é recusado** (V01/V06). Ver `GUARDRAILS.md`.
4. **Chave só no `.env`** (nunca no código, docs ou chat); uma voz por canal (V02/V04).
5. **Só visuais licenciados e só música original/licenciada** (V03/V08).
6. **Dry-run honesto:** nada produzido de fato; nunca "gerado" para saídas de dry-run.
7. **Sem `--approve`, sem montar nem publicar** (V09). Custo estimado antes (V10).
8. **Máx. 150 linhas por função**; taxas e limites só em `config/providers.yaml`.
9. **Testes verdes antes do Gate** (`python -m pytest -q`); docs atualizadas ao fim da fase.
10. **Nunca** modificar `dark-script-engine` ou `ai-video-factory`; nunca publicar no YouTube automaticamente.
