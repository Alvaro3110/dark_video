# MOTION_MAP — mapa de motion como artefato próprio

> v0.2.0 — 2026-12-04. Passo 4 do fluxo de Lucas Leite ("o passo mais
> importante"): planejar tudo antes de animar. Antes, os gatilhos de
> motion nasciam junto com o storyboard, sem densidade, ritmo ou
> movimento de câmera (`stages/motion_graphics.py`, máx. 2 por cena).
> Agora o mapa é um artefato próprio, com gate de aprovação humana
> antes de renderizar. Código em `stages/motion_map.py`; CLI `motion-map`.

## 1. O que é

Um documento por vídeo (`motion-map.md` + `motion-map.json`) que diz,
por cena: **o que aparece, quando (no tempo da narração), com que ritmo
e densidade, e que movimento de câmera acompanha**. Nenhuma animação é
produzida a partir dele sem aprovação humana.

## 2. Estrutura

```json
{
  "video_title": "...",
  "density": "media",
  "approved": false,
  "approved_at": null,
  "scenes": [
    {"scene_index": 0, "start_sec": 0, "end_sec": 60,
     "density": "media", "rhythm": "calma, ~150 palavras/min",
     "events": [
       {"at_sec": 12.0, "kind": "graphic", "trigger_word": "baht",
        "description": "Contador: valor do baht", "duration_sec": 3.0},
       {"at_sec": 12.0, "kind": "camera", "description": "zoom-in lento",
        "duration_sec": 6.0}
     ]}
  ]
}
```

### 2.1 Eventos

| `kind` | O que é | Origem |
|---|---|---|
| `graphic` | Motion graphic disparado por uma palavra da narração | Gatilhos de `motion_graphics.py` (banco de gatilhos; máx. 2 por cena) |
| `camera` | Movimento de câmera da cena (zoom-in, zoom-out, pan) | Tipo visual da cena: mapa → zoom-in lento; timeline → pan; ilustração → zoom-in Ken Burns; gráfico → zoom de ênfase |
| `text` | Texto na tela (termo, data, fonte) | Cenas `text-on-screen` / capítulos |
| `transition` | Transição de entrada/saída da cena | Storyboard (`fade`, `fade-in`) |

### 2.2 Densidade

`pouca` (1 evento por cena, no máximo), `media` (até 2 gráficos +
câmera) ou `alta` (até 3 gráficos + câmera). Padrão: `media`. A
densidade é por vídeo, com override por cena quando o humano pedir.
Densidade alta num documentário calmo é erro de gosto, não de código —
o humano escolhe; o mapa só registra.

### 2.3 A regra da câmera e da motion

A motion conversa com a câmera (Leite, passo 4): se a animação entra
com zoom, a câmera dá zoom antes da transição. No mapa, todo evento
`graphic` tem um evento `camera` no mesmo `at_sec` (ou imediatamente
antes), e o `muse-render` aplica o movimento de câmera do mapa no
segmento ffmpeg da cena (`zoompan`).

## 3. Gate de aprovação

- O mapa nasce com `approved: false`.
- O humano aprova com `motion-map --approve --map <motion-map.json>`
  (carimba `approved_at`) ou editando o JSON/MD e marcando a aprovação.
- **`muse-render --approve` recusa renderizar se o mapa embutido no
  manifest não estiver aprovado** (V09 estendido ao mapa).
- Reprovar = editar o mapa (mudar densidade, mover eventos, remover
  um gráfico) e aprovar de novo. O mapa é o lugar de discutir o vídeo,
  não o render.

## 4. Validação (`validate_motion_map`)

- Todo evento dentro dos limites da cena (`start_sec ≤ at_sec < end_sec`).
- Eventos ordenados por `at_sec` dentro da cena.
- Todo `graphic` tem `trigger_word` que ocorre na narração da cena
  (gatilho sem ocorrência é erro — mesma regra de `motion_graphics.py`).
- No máximo 2 gráficos por cena (3 se densidade `alta`).
- Densidade válida (`pouca|media|alta`); `kind` válido.
- Nenhuma cena sem evento de câmera (toda cena tem movimento — nem que
  seja zoom-in lento; still parado é exceção registrada, não padrão).

## 6. Presets de texto cinético (v0.3.0 — conceito 7 do estudo @hollyfield.ia)

Texto cinético é o evento `kind: "text"` do mapa com um preset de
animação. Três presets (`stages/motion_map.py`, `KINETIC_PRESETS`):

| Preset | Efeito | Uso |
|---|---|---|
| `pop-palavra` | Cada palavra "pula" (escala 1,0 → 1,25 → 1,0) ao ser dita, em sincronia com o SRT por palavra | Ênfase numa frase curta (gancho, número) |
| `destaque` | A palavra-chave ganha fundo amarelo + negrito por 1,5 s | Destacar termo, data ou fonte na tela |
| `slide-in` | O texto entra deslizando da esquerda (0,4 s) e sai em fade | Título de capítulo ou transição de ideia |

- `kinetic_preset_event(preset, text, at_sec, duration_sec)` devolve
  o `MotionEvent` de texto com o preset e o CSS correspondente no
  `description` (o CSS é o que o `hyperframes`/`muse-render` aplica
  na legenda/overlay). Preset desconhecido = `ValueError`.
- `build_motion_map(..., kinetic_preset=None)`: quando informado, os
  eventos de texto das cenas `text-on-screen` usam o preset (em vez
  do texto estático). Sem preset, nada muda (compatível com v0.2.0).
- Regra de gosto (Leite): no máximo 1 texto cinético por cena e nunca
  sobre a narração inteira — cinético é tempero, não legenda. O
  `validate_motion_map` conta eventos `text` com preset e reprova
  mais de 1 por cena.

## 5. CLI

```
motion-map --pack <pack> [--out <dir>] [--density pouca|media|alta]
motion-map --approve --map <motion-map.json>
```

O primeiro comando emite `motion-map.md` + `motion-map.json` (a partir
do pack + storyboard; reaproveita os gatilhos existentes). O segundo
carimba a aprovação humana. O `plan` do pipeline também emite o mapa
como artefato (sempre não aprovado — a aprovação é humana, nunca
automática).
