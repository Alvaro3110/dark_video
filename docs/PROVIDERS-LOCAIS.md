# PROVIDERS LOCAIS — TTS e transcrição sem chave (verificado 2026-12-04)

> O que foi testado de fato neste ambiente (VM do projeto, 2026-12-04),
> e o que continua sendo a primeira opção. Nada aqui é promessa de
> qualidade percebida sem escuta humana: ouvir 1 cena antes de adotar
> qualquer voz como narração final.

## 1. Resumo

| Provedor | Papel | Status verificado |
|---|---|---|
| ElevenLabs | Narração principal (paga, com chave) | Primeira opção; chave só em `.env` |
| Piper (TTS local) | Narração local gratuita, sem chave | **Funciona** — instalado e testado (ver §2) |
| Google TTS | Fallback de narração | Fallback existente (precisa de chave Google) |
| faster-whisper | Transcrição por palavra (SRT medido) | **Funciona** — instalado e testado, com 1 fix de versão (ver §3) |
| espeak / espeak-ng | TTS local | **Não aceitável** para YouTube: voz robótica, sem prosódia — não conta como voz de narração |

## 2. Piper — TTS local gratuito (testado)

- **Instalação:** `pip install piper-tts` (roda; wheel de 34,8 MB,
  Python 3.12, sem dependência de sistema além do binário).
- **Voz pt-BR testada:** `pt_BR-faber-medium` (modelo ONNX, 63 MB,
  baixado de `huggingface.co/rhasspy/piper-voices`, v1.0.0).
  Comando: `echo "texto" | piper --model pt_BR-faber-medium.onnx
  --output_file saida.wav`.
- **Resultado do teste:** 1 frase (95 caracteres) → WAV de 3,9 s,
  22050 Hz, mono — síntese completa, sem erro. A voz é neural
  (não robótica como espeak), ritmo natural para narração curta.
- **Qualidade percebida: não avaliada por escuta humana.** Ouvir 1 cena
  inteira antes de adotar o Piper como narração final de um vídeo do
  canal. Se a voz soar plana ou cansativa em 60 s, a narração final
  continua sendo ElevenLabs.
- **Uso no projeto:** provedor opcional `piper-tts`
  (`providers/piper_tts.py`): `is_available()` é verdadeiro só quando
  o binário `piper` (ou o módulo Python) existe **e** um modelo de voz
  está configurado (`PIPER_VOICE_MODEL`, caminho do `.onnx`). Sem
  modelo configurado, o provedor é indisponível — nunca sintetiza com
  voz padrão inventada. Custo: US$ 0,00 (local, sem tarifa).
- **Limites conhecidos:** vozes pt-BR disponíveis são poucas
  (faber é a mais usada; há também `pt_BR-edresson-low` e outras
  `low`/`medium`); o modelo `medium` é melhor que `low`, mas maior.
  O Piper não faz atuação/emoção como o ElevenLabs v3 — é narração
  neutra. Uma só voz por canal (V04) vale para o Piper também.

## 3. faster-whisper — transcrição por palavra (testado)

- **Instalação:** `pip install faster-whisper` instala, **mas a
  versão padrão quebra na hora de transcrever**: o `pip` resolve
  `av` (PyAV) para 19.0.2, e o faster-whisper chama
  `av.open(..., metadata_errors="ignore")`, que o PyAV 19 não aceita
  (`TypeError`). **Fix verificado:** fixar `av==13.1.0`
  (`pip install "av==13.1.0"`) — depois disso a transcrição funciona.
- **Resultado do teste:** modelo `tiny` (int8, CPU) transcreveu um
  WAV de 3,8 s gerado pelo Piper com `word_timestamps=True` e
  devolveu tempos por palavra (14 palavras, 0,0–3,6 s). O `tiny`
  erra palavras em pt-BR ("O cavalo galopa" → "estava a Logalop"):
  os **tempos** são utilizáveis, o **texto** transcrito não é confiável
  com `tiny` — para SRT final, usar o texto do roteiro com os tempos
  medidos, nunca o texto transcrito; ou usar modelo `base`/`small`.
- **Uso no projeto:** dependência **opcional** (não está em
  `requirements.txt` — é pesada: ~420 MB com `ctranslate2`). O
  estágio `word_srt.py` importa `faster_whisper` com lazy import:
  se não estiver instalado, o CLI `word-srt` cai para a divisão
  proporcional por palavra e **registra que os tempos são estimados**,
  nunca medidos. Instalar com:
  `pip install faster-whisper "av==13.1.0"` (verificar a compatibilidade
  do `av` novamente na hora de instalar — o pin acima é de 2026-12-04).
- **Modelo:** `tiny` para teste; `base` ou `small` para produção
  (mais preciso, mais lento; baixa o modelo na primeira execução —
  ~75 MB o `tiny`, ~150 MB o `base`).

## 4. O que continua valendo

- **ElevenLabs é a primeira opção de narração** (qualidade, consistência
  de voz longa, chunking de 2.500 caracteres). Piper é a opção local
  gratuita para rascunho, teste e canais sem orçamento — nunca um
  substituto silencioso: o relatório de render registra a origem da
  narração (`elevenlabs`, `piper` ou `google-tts`).
- **Imagem/vídeo continuam via provedor Muse** (manifest — ver
  `specs/MUSE_PROVIDER.md`). Os stubs de imagem/vídeo continuam
  honestos: nunca afirmam que geraram mídia.
- **espeak sozinho não conta como voz aceitável para YouTube** — não há
  provedor espeak neste projeto, por decisão documentada aqui.
