# VISUALS_GEN — produção de visuais cena a cena (Imagen + Veo)

> v0.5.0 — 2026-12-04. Constrói o plano de ativos visuais por cena com nomes
> compatíveis com o contrato do `muse-render` (`cenaNN.png` e `cenaNN.mp4`) e,
> com aprovação explícita (`--approve` / `approve=True`), executa a síntese
> via `ImageProvider` (Google Imagen) e `VideoProvider` (Google Veo).
> Código em `src/dark_video_generator/stages/visuals_gen.py`.

## 1. Propósito

Transformar o storyboard de um `PromptPack` (v2.0/v2.1) em um plano determinístico
de ativos visuais por cena, preservando o padrão stills-first (V13), permitindo
validação prévia de estilo em até 3 cenas (V14), travando a consistência do
personagem principal via imagem de referência (V19) e retomando execuções de
forma idempotente sem refazer arquivos já existentes em disco.

## 2. Contrato de nomes e proporções

- **Imagens estáticas (`kind == "image"`):** `cena{NN}.png` (`NN` com 2 dígitos
  1-based, ex.: `cena01.png`, `cena02.png`), com `duration_sec == 0`.
- **Clipes de vídeo (`kind == "video"`):** `cena{NN}.mp4`, com
  `duration_sec = min(8, max(4, int(round(item.duration_sec))))` (entre 4 s e 8 s).
- **Proporção (`aspect_ratio`):** `"9:16"` quando `pack.video_type == "shorts"`,
  e `"16:9"` nos demais formatos (`long`, `documentary`).

## 3. Guardrails aplicados

| Guardrail | Regra aplicada em `stages/visuals_gen.py` |
|---|---|
| **V02** | `GOOGLE_API_KEY` lida exclusivamente do `.env`/ambiente; nenhuma chave no código, nos docs ou nos logs. |
| **V03** | Prompts seguem a direção visual original/licenciada do storyboard (nunca material de TV/terceiros). |
| **V09 (`--approve`)** | Sem `approve=True`, executa apenas em dry-run: grava `visuals-gen-plan.json` e `visuals-gen-plan.md`, nunca chama `ImageProvider` nem `VideoProvider`, devolve `dry_run=True, produced=False, files=[]`. |
| **V13 (stills-first)** | `0 <= max_video_clips <= 2` (qualquer outro valor levanta `ValueError`). Quando `max_video_clips > 0`, `len(storyboard) > 1` e `preview_only=False`, apenas a abertura (`scene_index == 0`, para `>= 1`) e o fecho (`scene_index == len(storyboard) - 1`, para `>= 2`) viram `"video"` com duração limitada a `<= 8` s; as demais cenas permanecem `"image"`. |
| **V14 (`preview_only`)** | Quando `preview_only=True`, seleciona apenas até as 3 primeiras cenas (`storyboard[:3]`), todas como `"image"` (`cenaNN.png`), para aprovação prévia de paleta, traço e personagem antes de produzir o conjunto completo. |
| **V19 (`character_ref`)** | Quando `character_ref` é informado e não vazio, é registrado em `plan.character_ref`; se o arquivo existir, a instrução explícita (`"Manter exatamente o mesmo personagem da referência..."`) é incorporada no início de cada `prompt` e os bytes da referência são carregados e enviados como `image_bytes` ao `VideoProvider`. |

## 4. Dry-run honesto (V09)

Sem `approve=True`:
- Sempre cria `out_dir` e grava `visuals-gen-plan.json` e `visuals-gen-plan.md`.
- O Markdown de dry-run inclui exatamente:
  `"Plano de visuais (dry-run): nenhuma imagem ou vídeo foi produzido."`
- Nunca usa a palavra `"gerado"` nas saídas de dry-run ou plano.
- Nunca chama `image_provider` nem `video_provider`.
- Se `ledger_path` for informado, grava `LedgerEntry` com `provider="image"`,
  `item="visuais-plano"`, `quantity=float(len(plan.tasks))`, `unit="ativos"`,
  `unit_price_usd=None`, `total_usd=0.0`, `price_unverified=True`, `dry_run=True`.

## 5. Execução aprovada (`approve=True`) e retomada idempotente

1. Grava `visuals-gen-plan.json` e `visuals-gen-plan.md` (`dry_run=False`).
2. Verifica disponibilidade dos provedores **apenas** para os tipos necessários
   (tarefas cujo arquivo de destino ainda não existe em `out_dir` ou quando
   `force=True`):
   - Se precisar de `image_provider` e (`image_provider is None` ou
     `not image_provider.is_available()`), levanta `RuntimeError` em pt-BR
     instruindo configurar `GOOGLE_API_KEY` no `.env`.
   - Se precisar de `video_provider` (existe tarefa `"video"` pendente) e
     (`video_provider is None` ou `not video_provider.is_available()`), levanta
     `RuntimeError` em pt-BR instruindo configurar `GOOGLE_API_KEY` no `.env`.
3. Carrega `ref_bytes` se `plan.character_ref` existir como arquivo (V19).
4. Para cada tarefa em `plan.tasks`, calcula `dest = os.path.join(out_dir, task.filename)`:
   - **Retomada idempotente (`force=False`):** se `os.path.isfile(dest)` for
     verdadeiro, **pula** a chamada à API do provedor, preserva o arquivo em
     disco e registra o item em `files[]` com `"reused": True, "produced": False`.
   - **Síntese nova (`not os.path.isfile(dest)` ou `force=True`):**
     - `"image"`: chama `image_provider.synthesize(task.prompt, dry_run=False, aspect_ratio=task.aspect_ratio)` e grava `resp["image_bytes"]` em `dest`.
     - `"video"`: chama `video_provider.synthesize(task.prompt, dry_run=False, aspect_ratio=task.aspect_ratio, duration_sec=task.duration_sec, image_bytes=ref_bytes)` e grava `resp["video_bytes"]` em `dest`.
     - Registra o item em `files[]` com `"reused": False, "produced": True`.
5. **Ledger de custos:** se `ledger_path` for informado, grava entradas reais
   (`dry_run=False`, `price_unverified=True`, `total_usd=0.0`, `unit_price_usd=None`)
   somente para os ativos realmente produzidos (`not reused`), separados por
   provedor (`"image"` e/ou `"video"`).
6. Grava `visuals-report.json` e devolve:
   `{"ok": True, "dry_run": False, "produced": any_new_produced, "preview_only": plan.preview_only, "files": [...], "plan_json": ..., "plan_md": ..., "report_json": ...}`.

## 6. Arquivos de saída (`out_dir`)

| Arquivo | Quando | Conteúdo |
|---|---|---|
| `visuals-gen-plan.json` | Sempre | Plano serializado (`VisualsExecutionPlan`). |
| `visuals-gen-plan.md` | Sempre | Resumo legível por cena (sem `"gerado"` em dry-run). |
| `cenaNN.png` | Com `approve=True` | Imagem estática da cena `NN` (stills-first). |
| `cenaNN.mp4` | Com `approve=True` e `max_video_clips > 0` | Clipe de vídeo da abertura/fecho (`<= 8` s, V13). |
| `visuals-report.json` | Com `approve=True` | Relatório de execução com `produced`, `reused_count`, `produced_count` e `files[]`. |

## 7. API Python (`stages/visuals_gen.py`)

- Dataclasses:
  - `SceneVisualTask(scene_index: int, scene_number: int, filename: str, kind: str, prompt: str, aspect_ratio: str, duration_sec: int)`
  - `VisualsExecutionPlan(title: str, style: str, aspect_ratio: str, preview_only: bool, max_video_clips: int, character_ref: str | None, tasks: list[SceneVisualTask])`
- Funções públicas:
  - `build_visuals_plan(pack, storyboard, *, style="documentary-illustrated", preview_only=False, max_video_clips=0, character_ref=None) -> VisualsExecutionPlan`
  - `visuals_plan_to_dict(plan) -> dict`
  - `visuals_plan_to_markdown(plan, *, dry_run=True) -> str`
  - `generate_visuals(plan, out_dir, *, image_provider, video_provider=None, approve=False, force=False, ledger_path=None) -> dict`
