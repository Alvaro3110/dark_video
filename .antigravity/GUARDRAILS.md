# GUARDRAILS — V01–V17 (+ V18 proposta)

> Regras que viram verificação do `@verifier` em cada fase.
> Violação aberta = Gate reprovado, mesmo que o resto passe.
> V13–V14 nasceram da pesquisa de produção de 2026-12-04
> (ver `docs/RESEARCH.md` §2); V15–V16, da pesquisa Antigravity 2.0
> v0.1.3: V17 (orçamento — custo estimado acima de `budget_usd` exige --approve).
> de 2026-12-04 (ver `docs/RESEARCH.md` §6). **V18 é proposta da v0.2.0**
> (caderno de aprendizado — ver `specs/APRENDIZADO.md`): enquanto for
> proposta, o verifier não a cobra.

| ID | Regra | Como o verifier comprova |
|---|---|---|
| V01 | Só prompt pack aprovado (`overall_passed=true`); cenas sem lacunas | `audit --pack` + `tests/test_ingest.py` |
| V02 | Nenhuma chave de API no código, nos docs, nos testes ou nos logs | `grep` por chave/placeholder; `tests/test_elevenlabs_config.py` |
| V03 | Só visuais licenciados (domínio público ou originais); nunca TV/terceiros | Revisar `visuais-plano.md` e `specs/VISUALS.md` |
| V04 | Uma só voz de narrador por canal; nunca voz clonada sem direitos | Conferir `ELEVENLABS_VOICE_ID` e `templates/narracao-elevenlabs.md` |
| V05 | Sem produção em massa; tese e estrutura próprias por vídeo | Revisar tese/estrutura do pack |
| V06 | Divulgação de IA no texto e marcada no upload | `audit --pack`; checklist de publicação |
| V07 | Capítulos e SRT conferem com a narração (tempos e títulos) | Comparar `narracao.srt` com capítulos do pack |
| V08 | Só música original ou licenciada; alvo -14 LUFS | Revisar `musica.json` |
| V09 | Revisão humana antes de montar e de publicar (`--approve`) | `generate` sem `--approve` sai com 1; checklist assinado |
| V10 | Estimativa de custo conferida antes da produção real | `cost-estimate --pack`; taxas com `verified_at` |
| V11 | Nenhuma persona de IA como especialista em tema sensível | Revisar narração e disclaimer |
| V12 | ffmpeg e plano de montagem verificados | `check-ffmpeg`; revisar `ffmpeg-plano.sh` |
| V13 | Stills-first: Veo só para 1–2 planos de no máximo 8 s por clipe; a base do vídeo longo são stills + Ken Burns | Revisar `visuais-plano.md`: contar clipes de vídeo, cada um ≤ 8 s; o resto são stills |
| V14 | Estilo visual travado antes de gerar o conjunto: prévia de 3–5 imagens aprovada (mesma paleta, traço e personagem) | Exigir registro da prévia aprovada antes da produção das imagens; revisar consistência das imagens |
| V15 | B-roll verificado no timestamp: todo clipe precisa de registro do que está na tela naquele segundo, se combina com a narração e qual a fonte/licença | `validate_broll_checks()` — nenhum item sem verificação passa; `tests/test_broll_verification.py` |
| V16 | Animação por código autocontida e offline: HTML sem URL externa, sem `<script src>`, sem `<link>`, sem `<img>` | `is_self_contained()` — HTML que referencia asset externo é reprovado; `tests/test_code_visuals.py` |
| V17 | **Orçamento.** Execução real com custo estimado acima de `budget_usd` (`config/costs.yaml`, default US$ 5,00) exige `--approve` e imprime a estimativa antes; dry-run sempre imprime a estimativa | `cost_ledger.check_budget()`; acima do orçamento sem `--approve` = montagem e publicação bloqueadas; `tests/test_costs.py` |
| V18 (proposta) | **Caderno de aprendizado (PROPOSTA — não é regra ativa).** Toda correção humana de um vídeo é registrada em `aprendizado.md` (data, cena, o que mudou); correção só vira regra permanente por decisão humana explícita (`aprendizado --promote`); o pipeline lê as regras ativas na próxima execução e as lista. Enquanto for proposta, o verifier não a cobra. | `specs/APRENDIZADO.md`; `tests/test_aprendizado.py` |

Base de políticas do YouTube: `dark-script-engine/specs/YOUTUBE_POLICIES.md`
(verificar valores oficiais antes de se inscrever no YPP).
