# PRODUCE — produção completa ponta a ponta (v0.5.0)

> v0.5.0 — 2026-12-05. Orquestra todo o fluxo real de ponta a ponta a partir
> de um `PromptPack` v2.0/v2.1 aprovado até o vídeo final (`video_final.mp4`),
> `publish-pack.json` e Shorts verticais 9:16 opcionais, mantendo dry-run
> honesto por padrão (V09) e execução retomável por cena. Código em
> `src/dark_video_generator/stages/produce.py`.

## 1. Propósito

Unificar em uma única entrada (`run_production`) os estágios do projeto:
validação de conformidade (`ingest`), verificação de ambiente (`doctor`),
orçamento e estimativa de custo (`narrate` + `visuals_gen` + `costs`),
narração retomável por cena (`narrate`), re-temporização real com `ffprobe`
(`retime`), geração retomável de visuais com prévia V14 e trava de personagem
V19 (`visuals_gen`), mapa de motion e SFX (`motion_map` + `sfx`), contrato
do provedor Muse (`render-manifest.json`), montagem final (`muse_render`) e
recorte opcional de Shorts 9:16 (`shorts`).

## 2. Guardrails aplicados

| Guardrail | Regra aplicada em `stages/produce.py` |
|---|---|
| **V01 / V06** | `validate_or_raise(pack)` recusa pack reprovado ou sem divulgação de IA antes de qualquer plano ou gasto. |
| **V02** | Nenhuma chave de API no código, nos docs, nos planos ou no retorno (`check_environment` sem segredos; leitura exclusiva de `.env`/ambiente). |
| **V03** | Visuais seguem exclusivamente a direção licenciada/original do storyboard. |
| **V04** | Uma só voz de narrador por canal (`ELEVENLABS_VOICE_ID`, `GOOGLE_TTS_VOICE` ou `PIPER_VOICE_MODEL`). |
| **V07** | Re-temporização por `ffprobe` (`retime`) alinha cenas, capítulos e `narracao.srt` às durações reais medidas antes de montar. |
| **V08** | Quando `music_path` é informado, valida existência do arquivo e registra em `manifest["music"]["file"]` para mixagem com ducking e alvo `-14 LUFS`. |
| **V09 (`approve`)** | Sem `approve=True`, grava apenas `produce-plan.json` e `produce-plan.md` (sem usar `"gerado"`) e nunca chama provedores. Com `approve=True` e `not preview_only`, exige motion map aprovado (`motion_map_path` já aprovado ou `approve_motion_map=True`) antes de chamar qualquer API. |
| **V10 / V17** | Planos de narração e visuais calculam estimativas e checam `CostsConfig.budget_usd` antes da execução; dry-run registra estimativa sem somar gasto real. |
| **V13** | `0 <= max_video_clips <= 2` validado via `build_visuals_plan` (stills-first, máximo 2 clipes de até 8 s). |
| **V14** | `preview_only=True` sintetiza apenas até 3 imagens de cena e interrompe antes de renderizar o vídeo final para revisão humana de estilo. |
| **V19** | `character_ref` é repassado ao `build_visuals_plan` e registrado em `manifest["channel"]["character_ref"]`. |
| **V20** | Montagem final via `run_muse_render` descarta áudio nativo de clipes quando há narração (uma só camada de áudio). |

## 3. Fluxo de execução e portões

1. **Validações iniciais:**
   - `validate_or_raise(pack)` (V01/V06).
   - Valida `style` contra `config/styles.yaml` (`validate_style_name`).
   - Se `design_path` for informado, carrega e valida com `load_design` / `validate_design`; `design.image_prompt_prefix` prevalece sobre o preset.
   - Valida V13 (`0 <= max_video_clips <= 2`) via `build_visuals_plan`.
   - Executa `readiness = check_environment(project_root)` (sem vazar chaves) e carrega `CostsConfig` (`budget_usd`, `ledger_rel_path`).
   - Constrói `registry` (quando `None`, via `.env` + `GoogleConfig.from_env` + `ElevenLabsConfig` + `PIPER_VOICE_MODEL`).
   - Calcula `build_narration_plan` e `build_visuals_plan` para obter estimativas antes de gastar (V10/V17).
2. **Sem `approve` (dry-run honesto):**
   - Cria `out_dir` e grava `produce-plan.json` e `produce-plan.md` (sem usar a palavra `"gerado"`).
   - Nunca chama provedores de áudio, imagem ou vídeo.
   - Devolve `{"ok": True, "dry_run": True, "produced": False, "rendered": False, "video_file": None, "readiness": ..., "estimated_cost_usd": ..., "budget_usd": ..., "budget_exceeded": ..., "plan_json": ..., "plan_md": ...}`.
3. **Com `approve=True`:**
   - **Portão do Motion Map (V09):** se `not preview_only`, verifica aprovação do mapa:
     - Se `motion_map_path` foi passado, carrega com `motion_map_from_dict` e valida com `validate_motion_map(mm, pack)`. Se `not mm.approved and not approve_motion_map`, bloqueia antes de gastar.
     - Se `motion_map_path` não foi passado e `not approve_motion_map`, bloqueia antes de gastar.
     - Retorno de bloqueio: `{"ok": False, "blocked": True, "rendered": False, "error": "Motion map não aprovado (V09): passe --approve-motion-map ou aprove com motion-map --approve antes de produzir."}`.
   - Cria `assets/`, `retime/` e `final/` dentro de `out_dir`.
   - **Etapa 1 — Narração retomável (`assets/`):**
     - Verifica `discover_scene_audio(assets_dir, len(pack.scenes))`.
     - Se `force=True` ou faltar alguma cena, resolve provedor com `resolve_narration_provider(provider_pref, registry)` e sintetiza apenas as cenas faltantes (ou todas se `force=True`) com `build_narration_plan(..., scene_number=scene_num, naming="muse")` + `synthesize_narration(..., approve=True, ledger_path=ledger_file, measure_fn=measure_fn)`.
     - Se todas as cenas já têm áudio e `not force`, pula a síntese preservando os arquivos existentes.
   - **Etapa 2 — Re-temporização real (`ffprobe` → `retime/`):**
     - Executa `write_retime_artifacts(pack, assets_dir, retime_dir, style_prefix=style_prefix, config=el_cfg, measure_fn=measure_fn)`.
     - Reconstrói `retimed_pack = PromptPack.from_dict(retime_res["retimed_pack"])`.
     - Se não existir `assets/legenda-palavras.srt` nem `assets/narracao.srt`, copia `retime/narracao-retimada.srt` para `assets/narracao.srt`.
   - **Etapa 3 — Visuais retomáveis (`assets/`):**
     - Constrói storyboard retimado (`build_storyboard`), `visuals_plan` (`build_visuals_plan`) e executa `generate_visuals(..., approve=True, force=force, ledger_path=ledger_file)`.
     - Se `preview_only=True` (V14), interrompe aqui e devolve `{"ok": True, "dry_run": False, "produced": True, "preview_only": True, "rendered": False, "video_file": None, "assets_dir": assets_dir, "visuals": vis_res, "note": "Prévia V14 concluída (até 3 cenas). Revise antes de rodar sem --preview-only."}`.
   - **Etapa 4 — Motion map + SFX + Render manifest:**
     - Usa o motion map carregado (ajustando timestamps para as janelas retimadas se necessário) ou constrói sobre o storyboard retimado; quando `approve_motion_map=True`, marca `approved = True` e `approved_at = utcnow_iso()`.
     - Constrói `sfx_plan` (`build_sfx_plan`) e `manifest` (`build_render_manifest(..., pack_dict=retime_res["retimed_pack"])`).
     - Se `character_ref`, registra `manifest["channel"]["character_ref"] = character_ref` (V19).
     - Se `music_path`, valida `os.path.isfile(music_path)` (ou levanta `FileNotFoundError`) e registra `manifest["music"]["file"] = os.path.abspath(music_path)` (V08).
     - Grava `motion-map.json`, `sfx-plan.json` e `render-manifest.json` em `out_dir`.
   - **Etapa 5 — Montagem final (`run_muse_render` → `final/`):**
     - Executa `render_report = run_muse_render(manifest, assets_dir, final_dir, approve=True, project_root=project_root)`.
     - Exige `render_report["rendered"] is True` (caso contrário levanta `RuntimeError`).
   - **Etapa 6 — Shorts opcionais (`with_shorts=True` → `shorts/`):**
     - Quando `retimed_pack.video_type != "shorts"`: deduplica `chapters` com `start_sec` estritamente crescente e `< actual_dur`, chama `plan_shorts(...)`, ajusta `cut.end_sec = min(cut.end_sec, actual_dur)` removendo cortes `< 0.5s`, e executa `render_shorts(cuts, final_video, srt_text, os.path.join(out_dir, "shorts"))`.
   - **Relatório final:** grava `out_dir/produce-report.json` e devolve o relatório completo.

## 4. Artefatos produzidos por execução aprovada (`out_dir`)

| Caminho | Quando | Conteúdo |
|---|---|---|
| `produce-plan.json`, `produce-plan.md` | Sem `approve` | Plano completo e estimativa de custos em dry-run (sem `"gerado"`). |
| `assets/narracao-cenaNN.*` | `approve=True` | Áudios por cena (retomável). |
| `assets/cenaNN.png` / `.mp4` | `approve=True` | Visuais por cena (retomável; até 3 em `preview_only=True`). |
| `assets/narracao.srt` | `approve=True` | Copiado de `retime/narracao-retimada.srt` quando ausente. |
| `retime/*` | `approve=True` | 6 artefatos do `retime` a partir das durações medidas por `ffprobe`. |
| `motion-map.json`, `sfx-plan.json`, `render-manifest.json` | `approve=True` e `not preview_only` | Contrato aprovado para montagem. |
| `final/video_final.mp4`, `final/publish-pack.json`, `final/render-report.json` | `approve=True` e `not preview_only` | Vídeo final renderizado (-14 LUFS), pacote de publicação e relatório. |
| `shorts/short-NN-*.mp4` | `with_shorts=True` e `video_type != "shorts"` | Shorts verticais 9:16 (1080×1920). |
| `produce-report.json` | `approve=True` e `not preview_only` | Relatório consolidado da produção completa. |

## 5. Contrato Python (`stages/produce.py`)

```python
def run_production(
    pack: PromptPack,
    out_dir: str,
    *,
    project_root: str,
    style: str = "documentary-illustrated",
    design_path: str | None = None,
    provider_pref: str = "auto",
    approve: bool = False,
    approve_motion_map: bool = False,
    motion_map_path: str | None = None,
    music_path: str | None = None,
    character_ref: str | None = None,
    preview_only: bool = False,
    max_video_clips: int = 0,
    with_shorts: bool = False,
    force: bool = False,
    registry: ProviderRegistry | None = None,
    elevenlabs_config: ElevenLabsConfig | None = None,
    measure_fn=ffprobe_duration,
) -> dict:
```
