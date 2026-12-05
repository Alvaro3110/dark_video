# RETIME — re-temporização pelas durações reais do áudio

> v0.4.0 — 2026-12-05. Resolve a lacuna documentada em `specs/RENDER.md` §2 e
> `docs/PRIMEIRO_VIDEO.md` §2: depois de produzir os áudios reais por cena,
> medir cada arquivo com `ffprobe`, recalcular cenas e capítulos sem
> sobreposição (V07) e re-emitir o pack, o SRT, o `ffmetadata` e o plano
> `ffmpeg`. Código em `stages/retime.py`; CLI `retime`.

## 1. O que é

Os planos emitidos em dry-run estimam a duração da narração em ~1.000
caracteres ≈ 1 min (`docs/PRIMEIRO_VIDEO.md` §2). Quando os áudios reais
(ElevenLabs, Piper ou Muse) são produzidos cena a cena, a duração real
pode divergir bastante da planejada. O estágio `retime`:

1. Descobre os áudios por cena em `--audio-dir`.
2. Mede a duração real de cada arquivo com `ffprobe` (nunca inventa duração).
3. Recalcula cenas contiguamente a partir de `0.0` (com `pad_sec` opcional).
4. Remapeia proporcionalmente os capítulos e re-formata seus tempos (V07).
5. Gera o SRT re-temporizado e os artefatos de montagem atualizados.

**Honestidade total:** o comando apenas recalcula planos e metadados a
partir de durações medidas por `ffprobe` — nenhum vídeo é renderizado
nem áudio é produzido por este estágio, e a palavra `"gerado"` nunca é
usada para saídas de plano.

## 2. Descoberta e medição de áudios

- Extensões aceitas, em ordem de prioridade:
  `AUDIO_EXTENSIONS = (".mp3", ".wav", ".m4a", ".ogg")`.
- Para cada cena `NN` de `1` até `len(pack.scenes)` (`01`, `02`, …):
  1. Procura primeiro `narracao-cena{NN}{ext}` (padrão Muse) percorrendo
     `AUDIO_EXTENSIONS` em ordem.
  2. Se não encontrar, procura `narracao_{NN}{ext}` (padrão ElevenLabs /
     guia de produção) percorrendo `AUDIO_EXTENSIONS` em ordem.
- `measure_scene_audios(pack, audio_dir, *, measure_fn=ffprobe_duration)`
  mede **todas** as cenas. Se faltar áudio de qualquer cena, se `measure_fn`
  levantar `RuntimeError`, ou se a duração medida for `<= 0` (ou não finita),
  levanta `ValueError` listando **todas** as cenas faltantes ou inválidas —
  nunca inventa nem preenche duração faltante.

## 3. Recálculo de cenas, capítulos (V07) e `duration_min`

- **Validação de entrada:** `0.0 <= pad_sec <= 5.0` e
  `len(measured_durations) == len(pack.scenes)` (caso contrário, `ValueError`).
- **Cenas contíguas:** a partir de `cursor = 0.0`, para cada cena:
  - `new_start = round(cursor, 3)`
  - `cursor += measured_sec + pad_sec`
  - `new_end = round(cursor, 3)`
  - `delta_sec = round(measured_sec - planned_sec, 3)`
- **Avisos de divergência (> 30%):** se `planned_sec > 0` e
  `abs(delta_sec) > 0.30 * planned_sec`, registra um aviso em
  `RetimeReport.warnings` informando cena, duração medida, planejada e
  percentual de divergência.
- **Remapeamento proporcional de capítulos (V07):**
  - O primeiro capítulo (`index == 0`) é sempre fixado em `0.0` (`00:00`).
  - Cada capítulo seguinte tem seu `start_sec` original localizado na cena
    original em que caía (`orig_start <= ch.start_sec < orig_end`, ou última
    cena se `>= orig_total`), calculando a fração relativa dentro da cena
    original e aplicando-a à nova janela `[new_start, new_end]` da mesma cena.
  - Os tempos são mantidos em ordem não-decrescente dentro de
    `[0.0, new_total_sec]` (ajustados monotonicamente se algum cair invertido
    ou acima do limite) e formatados com `format_chapter_time`: `MM:SS`
    quando `< 3600` s e `H:MM:SS` quando `>= 3600` s.
  - Em `capitulos-retimados.ffmetadata` (`build_ffmetadata`), cada capítulo
    termina exatamente no início do próximo e o último termina na duração
    total re-temporizada (sem sobreposição e sem o fallback de +60 s).
- **`duration_min` e preservação:**
  - `duration_min = max(1, math.ceil(new_total_sec / 60.0))` para garantir
    o invariante de `ingest.validate_pack` (`total <= duration_min * 60 < total + 60`)
    para qualquer duração positiva.
  - Todos os demais campos do `PromptPack` (`compliance`, `ai_disclosure`,
    `disclosure_text`, `bibliography`, `sources`, `data_cards`,
    `chart_prompts`, `style`, `visual_direction`, etc.) são preservados
    integralmente para manter V01/V06 válidos (`validate_pack(retimed_pack) == []`).

## 4. SRT re-temporizado

`generate_retimed_srt(retimed_pack, config=None)` divide a narração de
cada cena com `split_into_chunks(scene.narration, cfg.max_chars_per_chunk)`
e distribui a duração real da cena `[scene.start_sec, scene.end_sec]`
proporcionalmente ao número de caracteres de cada chunk, formatando os
timestamps com `format_srt_timestamp` (`HH:MM:SS,mmm`).

## 5. Artefatos produzidos em `--out`

`write_retime_artifacts(...)` cria `out_dir` e escreve os 6 artefatos:

| Arquivo | Conteúdo |
|---|---|
| `prompt-pack-retimado.json` | Snapshot JSON do `PromptPack` re-temporizado (passa em `validate_pack`) |
| `narracao-retimada.srt` | Legendas com timestamps alinhados às durações reais das cenas |
| `capitulos-retimados.ffmetadata` | Capítulos `ffmetadata` sem sobreposição, terminando na duração total |
| `ffmpeg-plano-retimado.sh` | Script bash de montagem `ffmpeg` (plano, não executado — V09) |
| `retime-report.json` | Relatório estruturado (`RetimeReport`) com tempos planejados, medidos, deltas e avisos |
| `retime-report.md` | Relatório legível em Markdown registrando medição via `ffprobe` |

## 6. Contrato Python (`stages/retime.py`)

- Constante: `AUDIO_EXTENSIONS = (".mp3", ".wav", ".m4a", ".ogg")`
- Dataclasses:
  - `SceneTiming(scene_index, scene_number, audio_file, planned_sec, measured_sec, new_start_sec, new_end_sec, delta_sec)`
  - `RetimeReport(title, planned_total_sec, measured_total_sec, pad_sec, scenes, chapters_before, chapters_after, warnings)`
- Funções públicas:
  1. `format_chapter_time(seconds: float) -> str`
  2. `discover_scene_audio(audio_dir: str, scene_count: int) -> list[str | None]`
  3. `measure_scene_audios(pack: PromptPack, audio_dir: str, *, measure_fn=ffprobe_duration) -> list[tuple[str, float]]`
  4. `retime_pack(pack: PromptPack, measured_durations: list[tuple[str, float]], *, pad_sec: float = 0.0) -> tuple[PromptPack, RetimeReport]`
  5. `generate_retimed_srt(retimed_pack: PromptPack, config: ElevenLabsConfig | None = None) -> str`
  6. `retime_report_to_dict(report: RetimeReport) -> dict`
  7. `retime_report_to_markdown(report: RetimeReport) -> str`
  8. `write_retime_artifacts(pack: PromptPack, audio_dir: str, out_dir: str, *, pad_sec: float = 0.0, style_prefix: str = "", config: ElevenLabsConfig | None = None, measure_fn=ffprobe_duration) -> dict`

## 7. CLI (`retime`)

```bash
python -m dark_video_generator.cli retime \
  --pack <prompt-pack.json> \
  --audio-dir <pasta-dos-audios> \
  --out <dir-saida> \
  [--pad-sec 0.0] \
  [--style documentary-illustrated]
```

| Flag | Obrigatória | Padrão | Descrição |
|---|---|---|---|
| `--pack` | Sim | — | Caminho do `prompt-pack.json` v2.0/v2.1 aprovado (V01/V06) |
| `--audio-dir` | Sim | — | Pasta contendo `narracao-cenaNN.*` ou `narracao_NN.*` |
| `--out` | Sim | — | Diretório de saída para os 6 artefatos re-temporizados |
| `--pad-sec` | Não | `0.0` | Pausa em segundos adicionada ao fim de cada cena (`0.0`–`5.0`) |
| `--style` | Não | `documentary-illustrated` | Preset de `config/styles.yaml` aplicado ao storyboard do plano |

Códigos de saída: **0** sucesso · **1** pack reprovado ou áudio faltante/inválido · **2** erro de uso (`--pad-sec` fora da faixa, `--style` desconhecido, arquivo inexistente).

## 8. Guardrails relacionados

- **V01 / V06:** pack de entrada e pack re-temporizado precisam passar em `validate_pack`.
- **V07:** capítulos e SRT refletem exatamente as durações medidas com `ffprobe`.
- **V09:** o script `ffmpeg-plano-retimado.sh` é um plano para revisão humana — nunca é executado automaticamente.
- **V12:** depende de `ffprobe` disponível para medir os áudios reais.
