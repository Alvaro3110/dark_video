# SFX — plano de efeitos sonoros por evento

> v0.2.0 — 2026-12-04. Passo 8 do fluxo de Lucas Leite: o agente
> identifica os movimentos (nas motions e na câmera) e põe um som para
> cada um. Estende o estágio 5 (música e mix). Código em
> `stages/sfx.py`; CLI `sfx-plan`.

## 1. O que é

Um plano (`sfx-plan.json` + seção no `musica.json`) que dá um efeito
sonoro a cada movimento do motion map: cada motion graphic e cada zoom
de câmera ganha um SFX sincronizado no mesmo `at_sec`. Sem SFX, o
movimento na tela é mudo — o som é o que vende o movimento.

## 2. Estrutura

```json
{
  "video_title": "...",
  "sfx_dir": "assets/sfx",
  "events": [
    {"event_id": "sfx-01", "scene_index": 0, "at_sec": 12.0,
     "kind": "graphic", "sfx_key": "pop-suave",
     "file": "assets/sfx/pop-suave.mp3", "source": "local",
     "level_db": -18, "duration_sec": 0.6,
     "note": "Dispara com o contador do baht; abaixo da voz."}
  ]
}
```

### 2.1 De movimento a som

| Movimento (`kind` do mapa) | `sfx_key` | Quando |
|---|---|---|
| zoom-in / zoom-out (câmera) | `whoosh-suave` | Zoom de câmera ou transição |
| `graphic` contador/número | `pop-suave` | Entrada do gráfico |
| `graphic` mapa | `swish` | Pan/zoom de mapa |
| `text` (texto na tela) | `click-suave` | Entrada do termo/data |
| `transition` (troca de cena) | `whoosh-curto` | Corte com fade |

Um evento do mapa = no máximo um SFX. Movimento sem som correspondente
fica com `source: "pendente"` — nunca com som inventado.

### 2.2 Fontes (nesta ordem)

1. **Pasta local de SFX** (`assets/sfx/` por padrão, `--sfx-dir` no
   CLI): o plano procura `<sfx_key>.mp3|wav|ogg` e, achando, marca
   `source: "local"` e o caminho do arquivo. É a primeira busca,
   sempre — como no fluxo do Leite.
2. **YouTube Audio Library** (gratuita, sem assinatura): fonte sugerida
   quando o arquivo não existe localmente; o plano registra
   `source: "youtube-audio-library"` e o nome a procurar, sem baixar
   nada sozinho.
3. **Epidemic Sound** (assinatura): só como fonte opcional, quando o
   canal tem assinatura; o plano registra `source: "epidemic-sound"`,
   nunca baixa e nunca afirma acesso. Sem assinatura, não é opção.
4. **Pendente:** sem arquivo local e sem fonte escolhida, o evento fica
   `source: "pendente"` e o vídeo segue sem aquele efeito.

**O motor nunca baixa SFX pago, nunca baixa nada sem o humano pedir,**
e nunca inventa que um arquivo existe.

## 3. Regras de mix (V08 estendido ao SFX)

- **SFX nunca cobre a narração:** nível −18 dB abaixo da voz (padrão;
  configurável por evento, nunca acima de −12 dB).
- SFX curto (0,3–1,0 s), um por vez; dois SFX nunca se sobrepõem no
  mesmo segundo.
- O SFX entra no `at_sec` do movimento (com `adelay` no ffmpeg) e some
  antes da próxima fala — o silêncio entre falas é do SFX e da música,
  nunca da narração cortada.
- No `muse-render`, os SFX são mixados com `amix` + `volume` e passam
  pelo mesmo `loudnorm` final (−14 LUFS).

## 4. CLI

```
sfx-plan --pack <pack> [--motion-map <motion-map.json>] [--sfx-dir <dir>] [--out <dir>]
```

Sem `--motion-map`, o plano é derivado do storyboard (gatilhos +
câmera por cena). Com `--sfx-dir`, os arquivos locais são resolvidos
na hora; sem ele, todos os eventos nascem `pendente` (o humano
entrega os arquivos depois, ou o agente busca na fonte indicada).
O `plan` do pipeline também emite `sfx-plan.json` (com a pasta
`assets/sfx` do projeto, se existir).
