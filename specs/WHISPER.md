# WHISPER — transcrição local com timestamps por palavra

> v0.3.0 — 2026-12-04. Conceito 3 do estudo @hollyfield.ia (10 repositórios
> de edição de vídeo com o Claude): "Whisper — fala de qualquer vídeo
> vira texto com timestamps, edição por palavras". Código em
> `stages/whisper_transcribe.py`; CLI `transcribe`. Alimenta o SRT por
> palavra existente (`stages/word_srt.py`, ver `specs/RENDER.md` §5).

## 1. O que é

Transcrever um áudio (ou o áudio de um vídeo) **localmente**, com
timestamps por segmento **e por palavra**, sem chave e sem upload.
A saída alimenta o `word_srt`: os tempos medidos substituem a divisão
proporcional (estimada) — o texto do SRT continua sendo o do roteiro,
nunca o texto transcrito (o modelo `tiny` erra palavras em pt-BR;
os tempos é que são usados).

## 2. Dependência (honesta)

- Motor: `faster-whisper` (opcional, não está em `requirements.txt` —
  é pesado: ~420 MB com `ctranslate2`). **Nesta VM ele NÃO está
  instalado** (verificado 2026-12-04 no `.venv` do projeto e no do
  ai-video-factory). Instalar com (ver `docs/PROVIDERS-LOCAIS.md` §3):
  `pip install faster-whisper "av==13.1.0"` — o pin do `av` é de
  2026-12-04; conferir a compatibilidade na hora de instalar.
- Sem o pacote, o estágio **não finge transcrever**: `transcribe_audio`
  levanta `RuntimeError` com o comando exato de instalação. O CLI
  `transcribe` sai com código 1 e imprime o erro em pt-BR.
- O modelo baixa na primeira execução (~75 MB o `tiny`, ~150 MB o
  `base`). `tiny` para teste; `base` ou `small` para produção.
- Para testes (e para o smoke), o estágio aceita um `transcriber`
  injetável: um callable que devolve segmentos. Resultado de stub é
  marcado `source="stub"` e `measured=False` — nunca apresentado
  como medido.

## 3. Saída

`transcribe_audio()` devolve `Transcription`:

```json
{
  "audio": "narracao.mp3",
  "language": "pt",
  "model": "tiny",
  "measured": true,
  "source": "faster-whisper",
  "segments": [
    {"index": 0, "start_sec": 0.0, "end_sec": 3.6,
     "text": "O cavalo galopa na fazenda.",
     "words": [{"word": "O", "start_sec": 0.0, "end_sec": 0.2}]}
  ]
}
```

O CLI `transcribe` escreve, no diretório de saída:

- `transcricao.json` — a transcrição completa (acima);
- `transcricao.srt` — SRT por segmento (frases);
- `transcricao-palavras.srt` — SRT por palavra (reaproveita
  `build_word_srt` de `word_srt.py`) + `transcricao-palavras.srt.NOTA.md`
  com a origem dos tempos (medido vs estimado — ver `word_srt_note`).

## 4. Regras

- O texto do SRT final é sempre o do roteiro (`--text`/`--text-file`
  no CLI, alinhado por `align_measured_to_script`); o texto transcrito
  serve só para conferir/derivar tempos.
- `measured=True` só quando os tempos vieram do faster-whisper.
  Stub, estimativa ou qualquer outro caminho marca `measured=False`.
- Nunca apresentar SRT estimado como medido (V07).
- Áudio de entrada: qualquer formato que o ffmpeg/ffprobe leia
  (mp3, wav, m4a, ou o áudio extraído de um mp4). O estágio não baixa
  nada (YT-DLP bloqueado nesta VM — ver `docs/VIDEO_SKILLS.md`).

## 5. CLI

```
transcribe --audio <audio.mp3|video.mp4> --out <dir> [--model tiny]
           [--language pt] [--text-file <roteiro.txt>]
```

Sem faster-whisper instalado: erro claro + comando de instalação,
saída 1. Com `--text-file`, emite também o SRT por palavra alinhado
ao roteiro; sem ele, emite só o SRT dos segmentos transcritos.
