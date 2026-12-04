# MUSE_PROVIDER — o "provedor Muse" (render manifest + muse-render)

> v0.2.0 — 2026-12-04. O motor deixa de ser só plano/spec: ele emite o
> contrato exato do que o agente (Muse) precisa gerar com as ferramentas
> de mídia do Muse, e depois valida, monta e audita o vídeo de ponta a
> ponta. Código em `stages/muse_render.py`; CLI `render-manifest` e
> `muse-render`.

## 1. O princípio — honestidade total

**O CLI Python NÃO chama os modelos do Muse diretamente.** Não existe
chamada de API do Muse neste projeto, nem chave do Muse no `.env`.
O fluxo tem três atores com responsabilidades separadas:

| Ator | Faz | Não faz |
|---|---|---|
| Motor (CLI Python) | Emite o `render-manifest.json` com prompts exatos, textos de narração, motion map, plano de SFX e design do canal; valida os assets devolvidos; monta com ffmpeg; queima legendas; normaliza loudness; audita; emite o publish pack | Nunca afirma que gerou mídia; nunca chama modelo de imagem/vídeo/voz |
| Agente (Muse) | Lê o manifest e gera a mídia com as suas ferramentas (imagem, vídeo, narração/TTS), seguindo os prompts e os nomes de arquivo do manifest | Não monta o vídeo final nem audita — isso é do motor |
| Humano | Aprova o motion map e a renderização (`--approve`); assiste à abertura antes de publicar (V09) | — |

**O motor NUNCA afirma:** que um stub gerou mídia; que um vídeo foi
renderizado em dry-run; que um SRT estimado foi medido (ver
`specs/RENDER.md` §5). O relatório de render (`render-report.json`)
registra a origem de cada asset: `muse` (gerado pelo agente), `local`
(pasta de SFX, foto licenciada) ou `piper` (TTS local, ver
`docs/PROVIDERS-LOCAIS.md`).

## 2. O render manifest (`render-manifest.json`)

Emitido por `render-manifest --pack <pack> --out <dir> [--style]
[--design <design.md>]`. Um manifest por vídeo. Campos:

```json
{
  "manifest_version": "1.0",
  "video": {"title": "...", "video_type": "long|shorts", "aspect": "16:9",
            "resolution": [1920, 1080], "duration_sec": 690},
  "channel": {"design_file": "design-isabela.md | null",
              "style_preset": "documentary-illustrated"},
  "pack": {"title": "...", "hook": "...", "story_arc": "...",
           "chapters": [{"time": "00:00", "title": "...", "start_sec": 0}],
           "bibliography": [{"id": "s1", "author": "...", "date": "...",
                             "reference": "...", "tier": "academic"}],
           "ai_disclosure": true, "disclosure_text": "...",
           "compliance": {"overall_passed": true}},
  "scenes": [
    {"index": 1, "start_sec": 0, "end_sec": 60,
     "narration_text": "Texto exato da narração desta cena.",
     "narration_audio": "narracao-cena01.mp3",
     "image_prompt": "Prompt exato de imagem, com o prefixo de estilo/design.",
     "image_file": "cena01.png",
     "video_prompt": null,
     "video_file": null,
     "video_allowed": false,
     "camera": "zoom-in lento",
     "motion_events": [{"at_sec": 12.0, "kind": "graphic",
                        "description": "Contador: valor do baht"}]}
  ],
  "motion_map": {"approved": false, "approved_at": null, "density": "media",
                 "scenes": [{"scene_index": 0, "events": [{"at_sec": 12.0, ...}]}]},
  "sfx_plan": {"events": [{"event_id": "sfx-01", "at_sec": 12.0, "sfx_key": "pop-suave",
                          "file": null, "source": "pendente", "level_db": -18}]},
  "music": {"file": null, "note": "trilha original do canal ou licenciada (V08)"},
  "expected_assets": ["cena01.png", "narracao-cena01.mp3", "..."],
  "output": {"file": "video_final.mp4", "loudness_lufs": -14}
}
```

### 2.1 Regras do manifest

- **Nomes esperados (contrato de devolução):** por cena `NN` (01, 02, …):
  `cenaNN.png` (imagem) e `narracao-cenaNN.mp3` (narração). Opcional:
  `cenaNN.mp4` (clipe de vídeo) **só** nas cenas com `video_allowed: true`
  (no máximo 2 por vídeo — abertura e/ou fecho, V13), `sfx/` com os
  arquivos do plano de SFX, `musica.mp3` (trilha, opcional).
- **Narração:** o texto é exato — o agente narra o texto do manifest,
  sem resumir nem inventar. Um arquivo de áudio por cena (nunca um
  único MP3 para o vídeo inteiro): regravar uma cena não refaz o vídeo.
- **Imagem:** o prompt é exato e já inclui o prefixo de estilo
  (`config/styles.yaml`) e, quando houver `design.md`, o prefixo do
  design do canal (o design está acima do preset — ver `specs/STYLES.md`).
- **Motion map embutido:** o manifest carrega o mapa (`specs/MOTION_MAP.md`)
  com o flag `approved`. Sem aprovação humana do mapa, o `muse-render
  --approve` recusa renderizar.
- **SFX embutido:** o plano (`specs/SFX.md`) vem com `file: null` e
  `source: "pendente"` quando o arquivo não existe na pasta local de
  SFX — o agente (ou o humano) entrega o arquivo ou o plano segue sem
  aquele efeito, nunca com som inventado.

## 3. O comando `muse-render`

```
muse-render --manifest <render-manifest.json> --assets-dir <dir> [--out <dir>] [--approve]
```

### 3.1 Sem `--approve`: só valida e relata (dry-run honesto)

1. Manifest válido (JSON, `manifest_version: "1.0"`).
2. ffmpeg/ffprobe disponíveis (V12).
3. Por cena: áudio de narração existe e tem duração > 0; imagem existe
   com dimensões mínimas (longo ≥ 1280×720; Shorts ≥ 720×1280) **ou**
   clipe de vídeo existe com duração ≤ 8 s (V13) e no máximo 2 clipes
   no vídeo inteiro; ao menos um visual por cena.
4. Narração cobre as cenas: áudio ausente = erro; áudio com menos de
   50% da duração da cena = aviso (risco de trecho longo em silêncio —
   ver `docs/RESEARCH.md` §3.4).
5. Motion map aprovado (quando presente no manifest).
6. SFX referenciados existem (quando o plano traz `file`).
7. Pack embutido aprovado (`overall_passed=true`) e com divulgação de
   IA (V01/V06).

Sem `--approve`, o comando imprime o relatório de validação e sai com
0 (válido) ou 1 (erro). **Nenhum vídeo é montado, nenhum arquivo é
escrito no `--out`** (só o relatório no terminal).

### 3.2 Com `--approve`: valida, monta, audita, publica

1. Repete toda a validação de §3.1; qualquer erro aborta antes de montar.
2. Monta um segmento por cena (still + Ken Burns conforme a câmera do
   mapa, ou clipe de vídeo; narração; SFX mixados a −18 dB, nunca sobre
   a voz), concatena na ordem das cenas.
3. Queima legendas: prefere `legenda-palavras.srt` no assets-dir
   (medido, se houver), senão `narracao.srt`, senão gera um SRT por
   frase a partir do manifest + durações medidas com ffprobe (marcado
   como estimado no relatório).
4. Normaliza loudness em duas passadas (`loudnorm`) para **−14 LUFS**,
   pico −1 dBFS, LRA 11 (ver `specs/RENDER.md` §4).
5. Muxa capítulos (ffmetadata a partir do pack embutido) e escreve
   `video_final.mp4` no `--out`.
6. Roda a auditoria (V01, V06, V07, V13, V15-pendente) a partir do
   manifest + resultado da validação e emite `render-report.json`
   (origem de cada asset, durações medidas, avisos) e `publish-pack.json`
   (reusa `stages/publish.py`).
7. Registra a execução no ledger de custos (`out/cost-ledger.jsonl`,
   provider `muse-render`, total US$ 0,00 — a mídia do agente não tem
   tarifa por unidade neste projeto; dry-run nunca soma como gasto).

## 4. O que o motor NUNCA afirma

- Que um stub de imagem/vídeo gerou mídia (os stubs continuam honestos:
  `providers/image.py` e `providers/video.py` só emitem planos).
- Que o vídeo foi renderizado sem `--approve` ou sem assets reais.
- Que o SRT é medido quando é estimado (proporcional por palavra —
  ver `specs/RENDER.md` §5).
- Custo de mídia do agente: o manifest não inventa preço de imagem,
  vídeo ou narração feita pelo agente; só o ElevenLabs tem taxa
  (`config/providers.yaml`, V10).

## 5. Exemplo de uso (prova de ponta a ponta)

```bash
# 1. O motor emite o contrato
python -m dark_video_generator.cli render-manifest \
  --pack examples/prompt-pack-exemplo.json --out out/prova --style documentary-illustrated

# 2. O agente gera a mídia com as ferramentas do Muse, seguindo o
#    manifest, e devolve os arquivos em out/prova/assets/:
#    cena01.png, narracao-cena01.mp3, cena02.png, narracao-cena02.mp3, ...

# 3. O motor valida (sem montar)
python -m dark_video_generator.cli muse-render \
  --manifest out/prova/render-manifest.json --assets-dir out/prova/assets

# 4. Humano aprova o motion map, revisa, re-emite o manifest com o mapa
#    aprovado e o motor monta
python -m dark_video_generator.cli motion-map --approve --map out/prova/motion-map.json
python -m dark_video_generator.cli render-manifest \
  --pack examples/prompt-pack-exemplo.json --out out/prova \
  --motion-map out/prova/motion-map.json
python -m dark_video_generator.cli muse-render \
  --manifest out/prova/render-manifest.json --assets-dir out/prova/assets \
  --out out/prova/final --approve
# → out/prova/final/video_final.mp4 + render-report.json + publish-pack.json
```
