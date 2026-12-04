# SHORTS — vídeo longo vira Shorts verticais 9:16

> v0.3.0 — 2026-12-04. Conceito 5 do estudo @hollyfield.ia (10 repositórios
> de edição de vídeo com o Claude): "Claude Shorts — vídeos longos
> viram Shorts/Reels verticais com legendas animadas". Código em
> `stages/shorts.py`; CLI `shorts`. Os capítulos do pack viram os cortes.

## 1. O que é

A partir de um vídeo longo já renderizado + o prompt pack (capítulos)
+ o SRT da narração, planejar — e, com `--approve`, executar — o corte
em Shorts verticais 9:16, cada um com no máximo 60 s, legendas
queimadas e o gancho do capítulo como título.

## 2. Cortes

- 1 capítulo = 1 Short, por padrão. Capítulo com mais de 60 s é
  dividido em partes de no máximo 60 s (o corte cai no fim de frase
  mais próximo do limite, usando os tempos do SRT — nunca no meio de
  uma palavra).
- Cada corte registra: `index`, `chapter`, `title`, `start_sec`,
  `end_sec`, `duration_sec`, `hook` (primeira frase do capítulo).
- `max_sec` configurável (`--max-sec`, padrão 60, mín. 15, máx. 90 —
  acima de 60 s deixa de ser Short no YouTube; o CLI avisa).

## 3. Conversão 9:16 (ffmpeg)

- Crop central vertical: `crop=ih*9/16:ih` (nunca estica; corta as
  laterais — o assunto central fica no quadro; se o assunto sair do
  centro, o humano ajusta o `x` do crop no plano antes de aprovar).
- Escala para 1080x1920 (`scale=1080:1920`), 30 fps.
- Legendas queimadas a partir do SRT recortado para o intervalo
  (`subtitles=<srt>`, mesmo estilo dos Shorts do projeto: DejaVu Sans,
  tamanho 12, contorno 1, margem inferior 40).
- Áudio: uma só camada por vez (V20) — o áudio original do trecho;
  sem narração por cima.
- Loudness final: -14 LUFS (uma passada com o filtro `loudnorm`, mesmo
  padrão das montagens de demonstração do projeto).

## 4. Dry-run honesto (V09)

- Sem `--approve`, o CLI só emite o plano: `shorts-plan.md`,
  `shorts-plan.json` e `ffmpeg-plano-shorts.sh` (um comando por Short).
  Nenhum MP4 é produzido; a palavra "gerado" não é usada.
- Com `--approve`, executa o ffmpeg e escreve um MP4 por Short em
  `<out>/short-NN-<slug>.mp4` + o relatório `shorts-report.json`
  (duração e resolução medidas por ffprobe por Short).

## 5. Regras

- O vídeo de entrada precisa existir (mp4) e o pack precisa estar
  aprovado (`overall_passed=true` — V01). Capítulos sem `start_sec`
  são erro de uso (saída 2).
- O SRT de entrada é recortado por intervalo; falas que cruzam o
  corte são incluídas inteiras no Short onde começam.
- Nenhum Short passa de `max_sec` (verificado no relatório por ffprobe).
- O corte nunca inventa título: o título do Short é o título do
  capítulo (ou o gancho da primeira frase).

## 6. CLI

```
shorts --video <longo.mp4> --pack <pack.json> --srt <narracao.srt>
       --out <dir> [--max-sec 60] [--approve]
```
