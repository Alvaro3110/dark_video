# PIPELINE — ordem dos estágios

> v0.1.3: o pipeline registra toda execução no ledger de custos
> (`out/cost-ledger.jsonl`) e aplica o guardrail V17 (orçamento).
> Detalhe em `docs/COSTS.md`.

> v0.1.2 — 2026-12-04. Ordem fixa; um estágio só começa com o anterior concluído.
> Pesquisa em `docs/RESEARCH.md` (§6: Antigravity 2.0, 3 vídeos); guia em `docs/PRODUCTION_GUIDE.md`.

| # | Estágio | Módulo | Entrada → Saída (plano, em dry-run) |
|---|---|---|---|
| 0 | Seleção de história (opcional) | `stages/story_selection.py` | tabela JSON humana (views reais) → história vencedora por views/dia (`story-select`) |
| 1 | Ingestão e validação | `stages/ingest.py` | prompt-pack.json → PromptPack validado (recusa pack reprovado — V01) |
| 2 | Storyboard | `stages/storyboard.py` | cenas → 1 plano visual por cena + gatilhos de motion graphics (`out/storyboard.md`) |
| 3 | Narração | `stages/narration.py` | narração → chunks ElevenLabs + SRT (`out/narracao-plano.md`, `out/narracao.srt`) |
| 4 | Visuais | `stages/visuals.py` + `stages/code_visuals.py` + `stages/broll.py` | storyboard → manifesto de imagens/B-roll com licença + animações por código + checks V15 (`out/visuais-plano.md`, `animacao-cena-XX.html`) |
| 5 | Música e mix | `stages/music.py` | pack → manifesto de trilha original, alvo -14 LUFS |
| 6 | Montagem | `stages/assembly.py` | storyboard → script ffmpeg + ffmetadata + pré-visualização da abertura (plano, não executado) |
| 7 | Publicação | `stages/publish.py` | pack → publish-pack.json (títulos, descrição, checklist V01–V16) |

## Regras

- **Dry-run (padrão):** nenhum estágio chama API real; os artefatos são planos,
  manifestos e estimativas. A palavra "gerado" nunca é usada para saídas de dry-run.
- **Estilo (`--style`):** o preset de `config/styles.yaml` (padrão
  `documentary-illustrated`) é validado antes do pipeline e prefixado aos
  prompts de imagem (ver `specs/STYLES.md`). Estilo desconhecido = erro (saída 2).
- **Skill de transcrições:** antes do roteiro, estudar 6 transcrições e destilar
  a skill (`specs/TRANSCRIPT_SKILL.md`); o roteiro é validado contra ela no
  motor de roteiro, não aqui — este gerador só recebe packs aprovados.
- **Narração real não é feita pelo CLI em v0.1.2:** o estágio 3 produz o
  plano (chunks, SRT estimado); o áudio real sai pelo provedor em Python
  ou pelo Dashboard da ElevenLabs (ver `docs/PRODUCTION_GUIDE.md` §4).
  Depois do áudio real, **re-temporizar** as cenas com ffprobe e regenerar
  SRT e ffmetadata antes de montar (V07).
- **B-roll (V15):** o manifesto marca todo clipe como não verificado; a
  verificação humana no timestamp é obrigatória antes da montagem.
- **Sem `--approve`, montagem e publicação ficam bloqueadas** (V09) e o CLI sai com 1.
- **Códigos de saída:** 0 sucesso · 1 validação/conformidade ou bloqueio · 2 erro de uso.
- **Custo** é estimado no estágio 3 a partir de `config/providers.yaml` e registrado
  em `out/custo.json` (ver `docs/COSTS.md`).
