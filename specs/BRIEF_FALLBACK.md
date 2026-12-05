# BRIEF_FALLBACK — motor embutido de brief para roteiro e prompt-pack (v0.5.0)

> v0.5.0 — 2026-12-04. Permite gerar roteiro estruturado em pt-BR e
> `prompt-pack.json` (v2.0) diretamente a partir de um brief quando o
> repositório irmão `dark-script-engine` não está montado na máquina.
> Código em `src/dark_video_generator/stages/brief_builder.py`.

## 1. Propósito e limites

Quando `dark-script-engine` não está disponível no ambiente local, o
`brief_builder` funciona como motor embutido de fallback:

- **Zero dependência externa:** nunca importa, exige nem modifica o
  repositório irmão `dark-script-engine`.
- **Contrato v2.0 completo:** produz um `prompt-pack.json` compatível com
  `stages/ingest.py` (`validate_pack`) e com os 7 itens do comando `audit`
  (incluindo `shorts` 9:16 e `long`/`documentary` 16:9).
- **Portão humano obrigatório (Y10 / V09):** sem aprovação humana explícita
  ou com qualquer falha de conformidade (`Y01`–`Y16`), nenhum arquivo é
  escrito em disco.

## 2. Constantes e API Python (`stages/brief_builder.py`)

- `SENSITIVE_NICHES = {"financas", "saude", "geopolitica"}`
- `VALID_NICHES = ("historia", "ciencia", "documentario", "financas", "desenvolvimento", "geopolitica")`
- `VALID_STRUCTURES = ("cronologica-invertida", "misterio-resolucao", "tese-antitese", "zoom-in-zoom-out", "linha-do-tempo-comparada", "pessoa-contra-sistema")`
- `evaluate_brief_compliance(brief: dict) -> list[dict]`
  - Devolve exatamente **16 itens** (`Y01` a `Y16`), cada um no formato
    `{"id": "Y01", "passed": bool, "reason": str}`.
- `build_brief_pack(brief: dict, out_dir: str, brief_path: str = "", *, project_root: str = "") -> dict`
  - Extrai `insights` (string separada por quebras de linha ou `list[str]`).
    Se houver `< 3` insights válidos, retorna
    `{"ok": False, "error": "Escreva ao menos 3 insights (um por linha). O motor exige tese + 3 insights."}`
    sem gravar arquivos.
  - Avalia `compliance = evaluate_brief_compliance(brief)` e monta roteiro,
    cenas, capítulos, bibliografia e `pack_dict` v2.0.
  - Quando todos os critérios passam (`all_passed`), valida o pacote com
    `validate_pack(PromptPack.from_dict(pack_dict))` (levanta `ValueError` em
    caso de inconsistência interna).
  - `out_dir` no retorno é relativo a `project_root` quando `project_root` é
    informado; caso contrário, devolve `out_dir` como recebido.

## 3. Critérios de compliance (`Y01`–`Y16`)

| ID | Critério verificado |
|---|---|
| `Y01` | Tese presente (`>= 10` caracteres) e distinta do tema (`thesis.lower() != topic.lower()`). |
| `Y02` | Pelo menos 3 insights não vazios. |
| `Y03` | `structure` válida em `VALID_STRUCTURES`. |
| `Y04` | `audience` definido e não vazio. |
| `Y05` | `duration_min` inteiro entre `1` e `30`. |
| `Y06` | `video_type` em `("long", "documentary", "shorts")`. |
| `Y07` | Título/tema honesto: não vazio e sem termos de clickbait (`"100% garantido"`, `"infalível"`, `"segredo proibido"` etc.). |
| `Y08` | Divulgação obrigatória de IA prevista (`ai_disclosure=True`, V06). |
| `Y09` | Apenas ativos licenciados, domínio público ou originais previstos (V03/V08). |
| `Y10` | Aprovação humana explícita (`bool(brief.get("approve") or brief.get("human_reviewed"))`). |
| `Y11` | Nenhuma persona de IA como especialista em tema sensível; se `niche in SENSITIVE_NICHES`, registra o uso de disclaimer educacional explícito sem persona especialista (V11). |
| `Y12` | Capítulos planejados em ordem crescente começando em `00:00` (V07). |
| `Y13` | Narração limpa, sem marcadores `[fonte: ...]` no texto falado. |
| `Y14` | Bibliografia com pelo menos 1 fonte (`academic` ou `official` garantido para `long` e `documentary`). |
| `Y15` | Hook de abertura planejado nos primeiros 30 segundos. |
| `Y16` | Pacote aderente ao contrato `prompt-pack.json` v2.0. |

## 4. Comportamento quando bloqueado vs. aprovado

### Sem aprovação (`Y10` falhou) ou com item reprovado (`not all_passed`)

- **Não** cria `out_dir` e **não** grava nenhum arquivo em disco.
- Devolve dicionário compatível com `serve.py` (`/api/brief`):
  - `ok: False`, `approved: False`
  - `compliance`: lista dos 16 itens `Y01`–`Y16`
  - `artifacts: []`
  - `word_count`, `chapters`, `output`, `out_dir`, `brief_path`
  - `note`: quando `Y10` falhou, `"Sem aprovação humana (Y10), a exportação fica bloqueada: marque 'Li e aprovo este roteiro' e gere novamente."`

### Com aprovação e conformidade total (`all_passed`)

- Cria `out_dir` e exporta 4 artefatos:
  1. `roteiro.md` — roteiro completo em Markdown (pt-BR), direção visual, B-roll, bibliografia, disclaimer (se sensível) e divulgação de IA.
  2. `roteiro.json` — versão estruturada com `word_count`, `chapters`, `scenes` e `compliance`.
  3. `narracao.srt` — legendas SRT derivadas das janelas das cenas.
  4. `prompt-pack.json` — contrato v2.0 validado por `validate_pack` (`engine: "dark-script-engine"`, `version: "2.0"`).
- Devolve `ok: True`, `approved: True`, `artifacts: ["narracao.srt", "prompt-pack.json", "roteiro.json", "roteiro.md"]` e `note: "Roteiro aprovado e exportado (motor embutido)."`.

## 5. Estrutura das cenas, capítulos e nicho sensível

- **Cenas contíguas:** `max(3, min(12, len(insights) + 2))` cenas cobrindo
  exatamente `[0, duration_min * 60]` sem lacunas nem sobreposições.
  - Cena 1 (`start_sec = 0`, `end_sec <= 30`): hook + apresentação da tese e da estrutura narrativa.
  - Cenas intermediárias: um bloco por insight (agrupando excedentes na última cena intermediária se houver `> 10` insights).
  - Cena final: síntese/contraponto e conclusão.
- **B-roll (V15):** toda cena recebe `>= 1` prompt em `broll_prompts` (apenas ativos licenciados/originais).
- **Capítulos (V07):** começam em `{"time": "00:00", "title": ..., "start_sec": 0}` e seguem em ordem estritamente crescente antes do fim do vídeo.
- **Aspecto:** `16:9` para `long` e `documentary`; `9:16` para `shorts`.
- **Nicho sensível (`financas`, `saude`, `geopolitica`):** a conclusão inclui
  aviso educacional explícito (ex.: caráter informativo, não constitui
  recomendação de investimento/médica) sem simular especialista de IA (V11).

## 6. Guardrails relacionados

- **V01 / V06:** `compliance.overall_passed = true` somente após aprovação; `ai_disclosure = true` e `disclosure_text` sempre presentes no pack exportado.
- **V02:** nenhuma chave de API ou segredo é lida ou emitida pelo módulo.
- **V03 / V08 / Y09:** direção visual e B-roll restritos a domínio público, licenciados ou originais.
- **V07 / V15:** capítulos começando em `00:00` e `broll_prompts` presentes em todas as cenas.
- **V09:** nenhuma exportação ocorre sem aprovação humana explícita (`approve` ou `human_reviewed`).
- **V11:** tema sensível sempre acompanhado de disclaimer educacional, sem persona de IA especialista.
