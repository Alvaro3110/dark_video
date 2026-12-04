# API_CONTRACT — prompt pack v2.0/v2.1 (entrada) e publish pack (saída)

> v0.1.3 — 2026-12-04: v2.1 (`data_cards`, `chart_prompts`); v2.0 segue aceito.
> v0.1.0 — 2026-12-04. Contrato de entrada definido em
> `dark-script-engine/specs/API_CONTRACT.md` (prompt pack v2.0); este arquivo
> registra como este projeto o consome e o que devolve.

## 1. CLI

```bash
python -m dark_video_generator.cli plan --pack <prompt-pack.json> --out out/
python -m dark_video_generator.cli generate --pack <pack> --out out/ --approve
python -m dark_video_generator.cli audit --pack <pack>
python -m dark_video_generator.cli check-providers
python -m dark_video_generator.cli check-ffmpeg
python -m dark_video_generator.cli cost-estimate --pack <pack>
```

Códigos de saída: **0** sucesso · **1** validação/conformidade ou bloqueio
(sem `--approve`) · **2** erro de uso. Mensagens em pt-BR.

## 2. Entrada — prompt pack v2.0

Mesmo formato do motor de roteiro: `version:"2.0"`, `engine:"dark-script-engine"`,
`video_type`, `duration_min`, `aspect` (16:9 long/documentary, 9:16 shorts),
`story_arc:"pessoa-contra-sistema"`, `narration` (sem marcadores `[fonte: ...]`),
`hook`, `chapters[]`, `bibliography[]` (com `tier`), `visual_direction`
(ativos licenciados; nunca TV/terceiros — Y09), `scenes[]` (cobrem a duração
total sem lacunas, começam em 0), `ai_disclosure:true`, `disclosure_text`,
`sources[]`, `compliance{overall_passed:true, variation_score}`.

Regras de recusa (V01): `overall_passed=false` ou `ai_disclosure=false` →
o pack é recusado na ingestão, sem exceções.

## 3. Saída — `out/` (plano, em dry-run)

| Arquivo | Conteúdo |
|---|---|
| `storyboard.md` | 1 plano visual por cena |
| `narracao-plano.md` | chunks ElevenLabs, caracteres, duração estimada |
| `narracao.srt` | legendas da narração planejada |
| `custo.json` | estimativa ElevenLabs (taxa + `verified_at`) |
| `visuais-plano.md` | manifesto de visuais com licença |
| `musica.json` | manifesto de trilha original, alvo -14 LUFS |
| `ffmpeg-plano.sh` | script de montagem ffmpeg (plano, não executado) |
| `capitulos.ffmetadata` | capítulos do vídeo |
| `montagem-plano.md` | resumo da montagem |
| `publish-pack.json` | títulos, descrição, tags, thumbnail, checklist V01–V16 |

## 4. Saída — publish pack

`{title_options[3], description, tags[], thumbnail_brief, ai_disclosure,
disclosure_text, checklist[V01–V16], estimated_cost_usd, video_type, aspect,
duration_min}`. Ver `specs/YOUTUBE_PUBLISH.md`.

## Prompt pack v2.1 (motor v0.3.0 — retrocompatível)

Dois campos novos, ambos opcionais; pack v2.0 sem eles continua válido:

```json
"data_cards": [
  { "id": "chars", "label": "Caracteres de narração", "value": 10000.0,
    "baseline": 4528.0, "unit": "caracteres", "source": "s1",
    "change_abs": 5472.0, "change_pp": 5472.0, "change_pct": 120.8,
    "chart_type": "bar", "chart_prompt": "Gráfico de barras: ...",
    "is_hypothesis": false }
],
"chart_prompts": ["Gráfico de barras: 'Caracteres de narração' — ..."]
```

Consumo no gerador: o storyboard transforma a cena "Os números" em
`code-animation` (V16, HTML autocontido) com um gráfico por card e a
fonte na tela; o Markdown do storyboard lista os cards. Sem `data_cards`,
nada muda.
