# NARRATE — síntese de narração cena a cena (v0.5.0)

> v0.4.0 — 2026-12-04. Fecha a lacuna registrada em `specs/ELEVENLABS.md` §4 e
> `.antigravity/HARNESS.md` §9: planeja e, com `--approve`, sintetiza os áudios
> de narração por cena via ElevenLabs (provedor principal), Google Cloud TTS
> (`google-tts`, fallback automático) ou Piper TTS local (opcional, gratuito —
> ver `docs/PROVIDERS-LOCAIS.md` §2).
> v0.5.0 — 2026-12-04. Adiciona suporte completo ao provedor `google-tts`
> (`--provider google-tts` e fallback automático `elevenlabs → google-tts →
> piper`). Código em `src/dark_video_generator/stages/narrate.py`.

## 1. Propósito

Transformar a narração de cada cena de um `prompt-pack.json` (v2.0/v2.1) em um
arquivo de áudio por cena — nunca um único áudio para o vídeo inteiro — para que
regravar uma cena não obrigue refazer o vídeo e para alimentar o estágio `retime`
com durações reais medidas por `ffprobe`.

## 2. Contrato do CLI e flags

```bash
python -m dark_video_generator.cli narrate \
  --pack <prompt-pack.json> \
  --out <dir> \
  [--provider auto|elevenlabs|google-tts|piper] \
  [--scene <N>] \
  [--naming muse|legacy] \
  [--approve]
```

| Flag | Padrão | Descrição |
|---|---|---|
| `--pack` | obrigatório | Caminho do `prompt-pack.json` v2.0/v2.1 (validado na ingestão — V01/V06). |
| `--out` | obrigatório | Diretório de saída para planos, relatório e áudios por cena. |
| `--provider` | `auto` | `auto` tenta `elevenlabs` (se disponível) → `google-tts` (se disponível) → `piper-tts` (se disponível) → `none` (dry-run); `elevenlabs`, `google-tts` e `piper` forçam o provedor escolhido. |
| `--scene` | omitido | Número da cena (1-based: `1..len(pack.scenes)`). Quando informado, planeja/sintetiza apenas essa cena (útil para validar 1 cena antes do pack inteiro — V10). |
| `--naming` | `muse` | `muse` produz `narracao-cenaNN.ext` (padrão do `render-manifest.json` e `muse-render`); `legacy` produz `narracao_NN.ext` (`ffmpeg-plano.sh`). `ext` é `wav` para `piper-tts` e `mp3` para `elevenlabs`, `google-tts` e demais casos. |
| `--approve` | `false` | Aprovação humana explícita (V09/V17). Sem `--approve`, executa somente em dry-run. |

Códigos de saída esperados no CLI:
- `0`: sucesso (dry-run concluído ou síntese aprovada concluída).
- `1`: pack reprovado na validação (V01/V06), ou `--approve` sem provedor disponível.
- `2`: erro de uso (pack inexistente, flag inválida, `--scene` fora do intervalo).

## 3. Dry-run honesto (V09)

Sem `--approve`:
- Sempre cria `--out` e escreve `narrate-plan.json` e `narrate-plan.md`.
- O Markdown contém explicitamente: `"Plano de narração (dry-run): nenhum áudio foi produzido."`
- **Nunca** chama o provedor de TTS e **nunca** produz arquivo de áudio.
- **Nunca** usa a palavra `"gerado"` para saídas de dry-run (usa `"planejado"`, `"pronto (dry-run)"`, `"nenhum áudio foi produzido"`).
- Se o ledger for informado (`out/cost-ledger.jsonl`), registra `LedgerEntry` com `dry_run=true` — custo estimado nunca soma como gasto real.

## 4. Execução real (`--approve`)

Com `--approve`:
1. Exige provedor disponível (`provider is not None and provider.is_available()`). Caso contrário, levanta `RuntimeError` em pt-BR instruindo configurar `.env` (`ELEVENLABS_API_KEY` e `ELEVENLABS_VOICE_ID`, ou `GOOGLE_API_KEY` para Google TTS, ou `PIPER_VOICE_MODEL` para Piper local) — nunca finge produzir áudio.
2. Usa os chunks de `chunk_narration` (`stages/narration.py`: máx. 2.500 caracteres por chunk em fronteira de frase/palavra; um chunk nunca mistura cenas).
3. Por cena do plano:
   - **`piper-tts`:** 1 chunk chama `provider.synthesize(chunk.text, out_path=final_path)`; >1 chunk sintetiza WAVs temporários em `tempfile.TemporaryDirectory()` e concatena com `ffmpeg -y -v error -f concat -safe 0 -i list.txt -c copy <final_path>`.
   - **`elevenlabs` e `google-tts` (ou stub compatível):** chama `provider.synthesize(chunk.text, dry_run=False)` e extrai `audio_bytes`; 1 chunk grava diretamente (`.mp3`); >1 chunk grava arquivos temporários em `TemporaryDirectory()` e concatena via `ffmpeg -y -v error -f concat -safe 0 -i list.txt -c copy <final_path>`.
4. Mede a duração real de cada arquivo com `ffprobe_duration` (se levantar `RuntimeError`, grava `measured_sec: null` sem inventar duração).
5. Registra entrada no ledger (`out/cost-ledger.jsonl`) com `dry_run=false`:
   - `piper-tts`: `total_usd=0.0`, `unit_price_usd=0.0`, `source="local (piper-tts)"`.
   - `google-tts`: `provider="google-tts"`, `total_usd=estimated_cost_usd` (via `GoogleTTSProvider().estimate_cost_usd(total_chars)`), `unit_price_usd=round(total_usd / total_chars, 6)` (ou `0.0` se `total_chars <= 0`), `source="cloud.google.com/text-to-speech/pricing"`.
   - `elevenlabs`: `total_usd=estimated_cost_usd`, `source="elevenlabs.io/pricing"`.
6. Emite `narrate-report.json` em `--out` com `ok`, `dry_run: false`, `produced: true` e `files[]`.

## 5. Arquivos de saída (`--out`)

| Arquivo | Quando | Conteúdo |
|---|---|---|
| `narrate-plan.json` | Sempre (dry-run e `--approve`) | Plano completo serializado (`NarrationExecutionPlan`). |
| `narrate-plan.md` | Sempre (dry-run e `--approve`) | Resumo legível por cena e chunk (sem a palavra "gerado" em dry-run). |
| `narracao-cenaNN.mp3` / `.wav` (ou `narracao_NN.*`) | Somente com `--approve` | Áudio sintetizado por cena (`NN` com 2 dígitos). `.wav` apenas para `piper-tts`; `.mp3` para `elevenlabs` e `google-tts`. |
| `narrate-report.json` | Somente com `--approve` | Relatório da execução com `files[]`, provedor, custo e `measured_sec`. |

## 6. Guardrails aplicados

- **V01 / V06:** pack reprovado (`overall_passed=false`) ou sem divulgação de IA (`ai_disclosure=false`) é recusado na ingestão antes de planejar ou sintetizar.
- **V02:** nenhuma chave real no código, nos docs, nos testes ou nos logs; credenciais lidas apenas do `.env`/ambiente (`ELEVENLABS_API_KEY`, `GOOGLE_API_KEY`).
- **V04:** uma só voz de narrador por canal (`ELEVENLABS_VOICE_ID`, `GOOGLE_TTS_VOICE` com padrão `pt-BR-Neural2-B`, ou modelo único em `PIPER_VOICE_MODEL`).
- **V09:** sem `--approve`, nenhum provedor é chamado e nenhum áudio é produzido.
- **V10:** estimativa calculada antes de produzir a partir das taxas de `config/providers.yaml` (ElevenLabs, com `verified_at`, nunca fixas no código) ou `GoogleTTSProvider().estimate_cost_usd()` (Google TTS, com `model_id="google-cloud-tts"` e `verified_at=""`), permitindo teste barato de 1 cena via `--scene`.
- **V17:** orçamento (`budget_usd` de `config/costs.yaml`, padrão US$ 5,00) avaliado em `budget_exceeded = estimated_cost_usd > budget_usd`; acima do orçamento exige `--approve` explícito, enquanto dry-run sempre emite a estimativa.

## 7. API Python (`stages/narrate.py`)

- Constantes: `VALID_NAMINGS = ("muse", "legacy")`, `VALID_PROVIDERS = ("auto", "elevenlabs", "google-tts", "piper")`.
- Dataclasses: `SceneNarrationPlan`, `NarrationExecutionPlan`.
- Funções públicas:
  - `scene_audio_filename(scene_number, *, provider_name, naming="muse") -> str`
  - `resolve_narration_provider(requested, registry) -> tuple[str, object | None]` (`auto` resolve `elevenlabs` → `google-tts` → `piper-tts` → `("none", None)`)
  - `build_narration_plan(pack, *, provider_name, elevenlabs_config, budget_usd=5.0, scene_number=None, naming="muse") -> NarrationExecutionPlan`
  - `narration_plan_to_dict(plan) -> dict`
  - `narration_plan_to_markdown(plan, *, dry_run=True) -> str`
  - `synthesize_narration(plan, out_dir, *, provider, approve=False, ledger_path=None, measure_fn=ffprobe_duration) -> dict`
