# RENDER — montagem ffmpeg

> v0.5.0 — 2026-12-04. Mixagem automática de música de fundo com ducking
> (`sidechaincompress`) antes do `loudnorm` e garantia explícita de V20 em
> `stages/muse_render.py` (§6).
> v0.4.0 — 2026-12-04. Re-temporização automática via `retime` (§2,
> `specs/RETIME.md`); montagem real com `muse-render` (§6); SRT por
> palavra em §5. Código em `stages/assembly.py` (plano),
> `stages/retime.py` (re-temporização) e `stages/muse_render.py`
> (montagem real); exemplo em `examples/ffmpeg-exemplo.sh` (plano, não
> é vídeo renderizado). Pesquisa em `docs/RESEARCH.md` §3 e §6; guia em
> `docs/PRODUCTION_GUIDE.md` §6.

## 1. Plano de montagem

O estágio de montagem constrói um script bash a partir do storyboard:
um segmento ffmpeg por cena (still + narração, zoompan Ken Burns, fade de
entrada/saída, título do capítulo em texto na tela quando há fonte instalada),
concatenação na ordem das cenas e exportação final. Em dry-run o script é
apenas escrito em `out/ffmpeg-plano.sh` — **não é executado**.

## 2. Exportação

- Longo/documentário: **1920x1080**, 16:9, H.264 + AAC.
- Shorts: **1080x1920**, 9:16.
- Capítulos em `out/capitulos.ffmetadata` (ffmetadata, a partir dos capítulos
  do pack); legendas em `out/narracao.srt`.
- **Pré-visualização final (v0.1.2):** o script de montagem termina com
  o passo de assistir à abertura (0–30 s, `ffplay -ss 0 -t 30`) e conferir
  se os cortes acompanham a narração — e só então considerar a exportação
  1080p concluída. Exportar sem assistir à abertura é violação do
  checklist de publicação (V09/V15).
- **Capítulos (corrigido em v0.1.1):** o fim de cada capítulo é o início
  do próximo; o último termina na duração total das cenas. Antes o fim
  era início+60 s e capítulos com menos de 60 s entre si se sobrepunham.
- **Re-temporização (v0.4.0, `specs/RETIME.md`):** o SRT e o
  `ffmetadata` do plano inicial usam durações estimadas (~1.000
  caracteres ≈ 1 min). Depois de produzir os áudios reais por cena,
  rode `python -m dark_video_generator.cli retime --pack <pack.json> --audio-dir <pasta> --out <dir>`
  (`stages/retime.py`): mede cada arquivo com `ffprobe`, recalcula cenas
  e capítulos sem sobreposição (V07) e emite os 6 artefatos
  re-temporizados (`prompt-pack-retimado.json`, `narracao-retimada.srt`,
  `capitulos-retimados.ffmetadata`, `ffmpeg-plano-retimado.sh`,
  `retime-report.json`, `retime-report.md`).

## 3. ffmpeg

- Verificação em código: `shutil.which("ffmpeg")` (`stages/assembly.py`,
  `check_ffmpeg()`); CLI `check-ffmpeg` informa a versão ou a falta dele.
- Ambiente verificado nesta VM (v0.4.0 / v0.5.0, 2026-12-04): `ffmpeg` 6.1.1-3ubuntu5
  (com `ffprobe`) instalado; o smoke check está em `docs/RUNBOOK.md`
  (a VM anterior de v0.1.0–v0.1.3 usava ffmpeg 8.1.2).
- Sem ffmpeg, a montagem não acontece: o plano é revisado e a renderização
  aguarda a instalação (V12).

## 5. Legendas por palavra (SRT word-level, v0.2.0)

Código em `stages/word_srt.py`; CLI `word-srt`. O `plan` emite
`narracao-palavras.srt` com tempos **estimados** por divisão proporcional
(duração do segmento dividida pelo tamanho das palavras) + o arquivo
`.NOTA.md` que registra a origem. **O SRT estimado nunca é apresentado
como medido.**

O SRT **medido** sai de `word-srt --audio <narracao.mp3> --text-file
<texto.txt> --out <srt>`: com `faster-whisper` instalado (dependência
opcional — `pip install faster-whisper "av==13.1.0"`, ver
`docs/PROVIDERS-LOCAIS.md` §3), os tempos por palavra são medidos por
transcrição local e alinhados ao texto do roteiro (o texto do SRT é
sempre o do roteiro — o modelo `tiny` erra palavras em pt-BR; os tempos
é que são usados). Sem o faster-whisper, o comando cai para a divisão
proporcional e registra que é estimado. Palavras agrupadas em cues de no
máximo 6 palavras ou 2,5 s.

No `muse-render`, a legenda queimada prefere `legenda-palavras.srt` no
assets-dir (medido, se houver), senão `narracao.srt`, senão um SRT por
frase emitido a partir do manifest + durações medidas com ffprobe (marcado como
estimado no `render-report.json`).

## 6. Montagem real — `muse-render` (v0.2.0 / v0.5.0)

Ver `specs/MUSE_PROVIDER.md`. O `muse-render` monta o vídeo a partir do
`render-manifest.json` e dos assets da pasta `--assets-dir`:

1. **Segmento por cena (`_build_scene_segment`, V20):** still + Ken Burns
   conforme a câmera do mapa (ou clipe de vídeo ≤ 8 s, V13); narração `[1:a]`
   e eventuais SFX `[2+n:a]` a −18 dB. **Guardrail V20:** mesmo quando a cena
   usa clipe de vídeo (`visual_kind == "video"`), o áudio nativo `[0:a]` do
   clipe é sempre descartado (`-map [v] -map [a]` mapeia apenas narração + SFX).
2. **Concatenação:** junta todos os segmentos em ordem (`concat.mp4`).
3. **Mixagem automática de música com ducking (v0.5.0, V08):** após concatenar,
   `_resolve_music_path(manifest, assets_dir)` procura `manifest["music"]["file"]`
   (absoluto ou relativo a `assets_dir`) e, na falta dele, verifica
   `musica.mp3` ou `musica.wav` na raiz de `assets_dir`. Quando encontra uma
   trilha, `_mix_background_music()` executa o `ffmpeg` com `-stream_loop -1`,
   `atrim`, `volume=-16dB`, `asplit=2[voice][sc]`,
   `sidechaincompress=threshold=0.03:ratio=8:attack=15:release=300` e
   `amix=inputs=2:duration=first:dropout_transition=2` gerando `mixed.mp4`
   **antes** do `loudnorm` (mantendo `-c:v copy`). Sem trilha, segue direto de
   `concat.mp4`. O retorno de `render_video()` registra `music_mixed` (`bool`)
   e `music_file`.
4. **Loudness e finalização:** `loudnorm` em duas passadas para −14 LUFS
   (a passada 2 preserva o vídeo com `-c:v copy`), legendas queimadas com o
   filtro `subtitles` e capítulos muxados do `ffmetadata`. Sem `--approve`,
   apenas valida e relata.

## 4. Áudio

Mix com ducking automático da música sob a narração e alvo de loudness
**-14 LUFS** (normalização do YouTube). Ver `stages/music.py` e §6 acima.

**Passo final obrigatório (pesquisa 2026-12-04, `docs/RESEARCH.md` §3.3):**
`loudnorm` em **duas passadas** para -14 LUFS / pico -1 dBFS / LRA 11 —
passo 1 mede (`loudnorm=I=-14:TP=-1:LRA=11:print_format=json`), passo 2
aplica com os valores medidos e `linear=true`. Single-pass é aproximado
e bombeia em fala real. Ducking com `sidechaincompress` (música
comprimida pela voz): threshold 0,02–0,05 (padrão `0.03` em `muse_render.py`),
ratio 8, attack 5–20 ms (padrão `15`), release 200–500 ms (padrão `300`)
aplicado antes do `loudnorm`. Receita manual adicional em `docs/PRODUCTION_GUIDE.md` §6.
