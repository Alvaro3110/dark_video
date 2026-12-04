# TALKING_HEAD — polimento de gravação falando para a câmera

> v0.3.0 — 2026-12-04. Conceito 6 do estudo @hollyfield.ia (10 repositórios
> de edição de vídeo com o Claude): "Ghost Editor — gravação bruta de
> alguém falando vira Reel profissional com legendas e animações".
> Código em `stages/talking_head.py`.

## 1. O que é

Polir uma gravação bruta de talking-head (uma pessoa falando para a
câmera, sem cortes) para formato Reel/Shorts: remover silêncios
longos, queimar legendas e aplicar um pulso de zoom sutil para dar
ritmo — sem reescrever a fala e sem cortar palavra no meio.

## 2. Remoção de silêncios

- Detecção com `ffmpeg silencedetect` (`noise=-40dB`, duração mínima
  0,5 s — parâmetros em `detect_silences()`; testável com áudio
  sintético).
- Só entram no corte os silêncios com **≥ 0,8 s**; cada um é reduzido
  para **0,25 s** de respiro (nunca zerado — o corte seco soa
  artificial). Silêncios no início/fim são cortados por inteiro.
- A remoção usa `silenceremove` no áudio + o corte equivalente no
  vídeo (o plano lista os intervalos removidos com timestamps, para
  o humano conferir antes de aprovar).

## 3. Legendas e zoom

- Legendas queimadas a partir do SRT (mesmo estilo dos Shorts:
  DejaVu Sans, tamanho 12, contorno 1, margem inferior 40).
  O SRT pode vir da transcrição local (`specs/WHISPER.md`) — o fluxo
  recomendado é `transcribe` → `talking-head`.
- Pulso de zoom sutil: `zoompan` com zoom oscilando entre 1,00 e 1,05
  num ciclo de 4 s (`zoom_pulse_filter()`). É enfeite, não corte:
  nunca passa de 1,05 e nunca muda o enquadramento do rosto.
- Saída 9:16 por padrão (`--aspect 9:16`, crop central) ou 16:9
  (`--aspect 16:9`, sem crop).

## 4. Regras

- **Nunca corta palavra:** o corte só acontece dentro de silêncio
  detectado; o plano marca os intervalos e o humano revisa antes de
  executar (V09).
- **Uma só camada de áudio (V20):** o áudio é o da gravação; nenhuma
  narração ou trilha por cima sem aprovação explícita.
- **Dry-run honesto:** `talking_head_plan()` só emite o plano (sem
  executar nada); `render_talking_head()` é quem executa o ffmpeg e
  só deve ser chamado após revisão humana do plano (V09). Nenhum MP4
  é produzido pelo plano.
- O vídeo de entrada precisa ter faixa de áudio; sem áudio, erro
  claro — não há o que polir.

## 5. Saída

- Plano: silêncios detectados, intervalos removidos, duração antes/
  depois, comando ffmpeg.
- Com `render_talking_head()`: `<out>/talking-head.mp4` + relatório com
  durações medidas por ffprobe (antes/depois) e a contagem de silêncios
  removidos.
