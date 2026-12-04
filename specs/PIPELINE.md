# PIPELINE — ordem dos estágios

> v0.3.0 — 2026-12-04. Novos estágios utilitários do estudo
> @hollyfield.ia: transcrição local (Whisper), Shorts a partir do longo,
> HyperFrames (HTML → MP4), polimento de talking-head e mapa de ritmo.
> Detalhe em `specs/WHISPER.md`, `specs/SHORTS.md`,
> `specs/HYPERFRAMES.md`, `specs/TALKING_HEAD.md`, `specs/RHYTHM.md`
> e `docs/VIDEO_SKILLS.md`.
>
> v0.2.0 — 2026-12-04. O pipeline emite o motion map, o plano de SFX
> e o render manifest (contrato do provedor Muse) em todo `plan`, e o
> SRT por palavra (estimado por padrão). Detalhe em `specs/MUSE_PROVIDER.md`,
> `specs/MOTION_MAP.md`, `specs/SFX.md` e `specs/RENDER.md` §5.

> v0.1.3: o pipeline registra toda execução no ledger de custos
> (`out/cost-ledger.jsonl`) e aplica o guardrail V17 (orçamento).
> Detalhe em `docs/COSTS.md`.

> v0.1.2 — 2026-12-04. Ordem fixa; um estágio só começa com o anterior concluído.
> Pesquisa em `docs/RESEARCH.md` (§6: Antigravity 2.0, 3 vídeos); guia em `docs/PRODUCTION_GUIDE.md`.

| # | Estágio | Módulo | Entrada → Saída (plano, em dry-run) |
|---|---|---|---|
| 0 | Seleção de história (opcional) | `stages/story_selection.py` | tabela JSON humana (views reais) → história vencedora por views/dia (`story-select`) |
| 1 | Ingestão e validação | `stages/ingest.py` | prompt-pack.json → PromptPack validado (recusa pack reprovado — V01); lê o caderno de aprendizado do canal e lista as regras ativas |
| 2 | Storyboard | `stages/storyboard.py` | cenas → 1 plano visual por cena + gatilhos de motion graphics (`out/storyboard.md`) |
| 2b | Motion map | `stages/motion_map.py` | storyboard → mapa de motion por cena, com câmera (`out/motion-map.md`, `out/motion-map.json` — sempre NÃO aprovado; aprovação humana com `motion-map --approve`) |
| 3 | Narração | `stages/narration.py` + `stages/word_srt.py` | narração → chunks ElevenLabs + SRT por frase + SRT por palavra ESTIMADO (`out/narracao.srt`, `out/narracao-palavras.srt` + `.NOTA.md`) |
| 4 | Visuais | `stages/visuals.py` + `stages/code_visuals.py` + `stages/broll.py` | storyboard → manifesto de imagens/B-roll com licença + animações por código + checks V15 (`out/visuais-plano.md`, `animacao-cena-XX.html`) |
| 5 | Música e mix | `stages/music.py` | pack → manifesto de trilha original, alvo -14 LUFS |
| 5b | SFX | `stages/sfx.py` | motion map → plano de SFX por evento, pasta local primeiro (`out/sfx-plan.json`; nível −18 dB, nunca sobre a narração) |
| 5c | Render manifest | `stages/muse_render.py` | pack + storyboard + mapa + SFX + design → contrato do provedor Muse (`out/render-manifest.json`) |
| 6 | Montagem | `stages/assembly.py` | storyboard → script ffmpeg + ffmetadata + pré-visualização da abertura (plano, não executado) |
| 7 | Publicação | `stages/publish.py` | pack → publish-pack.json (títulos, descrição, checklist V01–V17) |
| 3b | Transcrição local | `stages/whisper_transcribe.py` | áudio real → transcrição com timestamps por palavra (CLI `transcribe`); alimenta o SRT por palavra medido (sem faster-whisper, erro claro — nunca finge) |
| 4b | HyperFrames | `stages/hyperframes.py` | HTML autocontido (V16) → MP4 via Chromium headless + ffmpeg (captura de frames) |
| 6a | Talking-head | `stages/talking_head.py` | gravação bruta → plano de polimento (silêncios, legendas, pulso de zoom) |
| 6b | Ritmo | `stages/rhythm.py` | vídeo de referência local → mapa de cortes (só números) aplicado à montagem |
| 8 | Shorts | `stages/shorts.py` | vídeo longo + pack + SRT → Shorts 9:16 ≤ 60 s (CLI `shorts`, `--approve` executa) |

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
  SRT e ffmetadata antes de montar (V07). **Em v0.2.0, a montagem real
  é o `muse-render`** (ver `specs/MUSE_PROVIDER.md`): o agente gera a
  mídia com as ferramentas do Muse a partir do `render-manifest.json`,
  e o motor valida, monta com ffmpeg, queima legendas, normaliza loudness
  e audita — com `--approve`. O `plan` continua sendo dry-run (só planos).
- **SRT por palavra (v0.2.0):** o `plan` emite `narracao-palavras.srt`
  com tempos **estimados** por divisão proporcional + `.NOTA.md` que
  registra a origem. O SRT **medido** sai do CLI `word-srt` com o áudio
  real e o faster-whisper instalado (ver `specs/RENDER.md` §5 e
  `docs/PROVIDERS-LOCAIS.md` §3). Nunca apresentar o estimado como medido.
- **Design do canal (v0.2.0):** `plan`/`generate`/`render-manifest`
  aceitam `--design <design.md>`; o design está acima do preset de
  estilo (ver `specs/STYLES.md` § design.md). Sem `--design`, vale o preset.
- **Aprendizado (v0.2.0):** o pipeline lê `aprendizado.md` do diretório
  de saída (ou `--aprendizado <arquivo>`) e lista as regras ativas do
  canal no estágio de ingestão (ver `specs/APRENDIZADO.md`).
- **B-roll (V15):** o manifesto marca todo clipe como não verificado; a
  verificação humana no timestamp é obrigatória antes da montagem.
- **Sem `--approve`, montagem e publicação ficam bloqueadas** (V09) e o CLI sai com 1.
- **Códigos de saída:** 0 sucesso · 1 validação/conformidade ou bloqueio · 2 erro de uso.
- **Custo** é estimado no estágio 3 a partir de `config/providers.yaml` e registrado
  em `out/custo.json` (ver `docs/COSTS.md`).
