# RENDER — montagem ffmpeg

> v0.1.2 — 2026-12-04. Código em `stages/assembly.py`; exemplo em
> `examples/ffmpeg-exemplo.sh` (plano, não é vídeo renderizado).
> Pesquisa em `docs/RESEARCH.md` §3 e §6; guia em `docs/PRODUCTION_GUIDE.md` §6.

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
- **Re-temporização:** o SRT e o ffmetadata do plano usam durações
  estimadas (~1.000 caracteres ≈ 1 min). Depois de gerar o áudio real,
  medir cada MP3 com ffprobe, ajustar a duração das cenas e regenerar
  SRT e ffmetadata a partir das durações medidas (V07).

## 3. ffmpeg

- Verificação em código: `shutil.which("ffmpeg")` (`stages/assembly.py`,
  `check_ffmpeg()`); CLI `check-ffmpeg` informa a versão ou a falta dele.
- Nesta VM o ffmpeg 8.1.2 está instalado; o smoke check está em `docs/RUNBOOK.md`.
- Sem ffmpeg, a montagem não acontece: o plano é revisado e a renderização
  aguarda a instalação (V12).

## 4. Áudio

Mix com ducking de -6 dB da música sob a narração e alvo de loudness
**-14 LUFS** (normalização do YouTube). Ver `stages/music.py`.

**Passo final obrigatório (pesquisa 2026-12-04, `docs/RESEARCH.md` §3.3):**
`loudnorm` em **duas passadas** para -14 LUFS / pico -1 dBFS / LRA 11 —
passo 1 mede (`loudnorm=I=-14:TP=-1:LRA=11:print_format=json`), passo 2
aplica com os valores medidos e `linear=true`. Single-pass é aproximado
e bombeia em fala real. Ducking com `sidechaincompress` (música
comprimida pela voz): threshold 0,02–0,05, ratio 8, attack 5–20 ms,
release 200–500 ms; música a 15–20% do nível da narração quando não há
ducking. Receita completa em `docs/PRODUCTION_GUIDE.md` §6.
