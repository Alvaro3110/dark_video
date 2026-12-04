# Narração ElevenLabs — checklist por vídeo

Ver o detalhe em `specs/ELEVENLABS.md` e o passo a passo em `docs/ELEVENLABS_SETUP.md`.

## Antes de produzir áudio

- [ ] Chave ElevenLabs configurada no `.env` (nunca no código, nos docs ou no chat)
- [ ] UMA voz de narrador escolhida para o canal e registrada abaixo (V04)
- [ ] Modelo definido em `config/providers.yaml` (padrão: `eleven_multilingual_v2`)
- [ ] `cost-estimate --pack <pack>` conferido; taxa conferida em elevenlabs.io/pricing
- [ ] Narração revisada: sem marcadores `[fonte: ...]`, sem frase do vídeo de referência

## Voz do canal (preencher uma vez, manter igual em todos os vídeos)

- Voice ID: <voice_id — nunca a chave da API>
- Modelo: <model_id>
- Stability / Similarity boost / Style: <valores de config/providers.yaml>

## Chunking

- Máximo 2.500 caracteres por chunk; corte em fronteira de frase (ver `providers/elevenlabs.py`).
- Um chunk nunca mistura duas cenas. Revisar a continuidade entre chunks
  (`previous_text`/`next_text` na chamada, quando o provedor oferecer).
- Em dry-run, conferir o plano em `out/narracao-plano.md` e o SRT em `out/narracao.srt`.

## Pronúncia (pt-BR) — nomes e números do exemplo Fraga/Soros

- **baht**: pronunciar "bá-ti" (moeda tailandesa); na primeira ocorrência, dizer "o baht, a moeda da Tailândia".
- **Fraga**: "Frá-ga"; **Armínio**: "Ar-mí-nio"; **Soros**: "Só-ros".
- **Kaminsky & Reinhart (1999)**: "Kamínski e Reinhart, em mil novecentos e noventa e nove".
- **Corsetti et al. (2004)**: "Corsetti e coautores, em dois mil e quatro".
- **2 de julho de 1997**: "dois de julho de mil novecentos e noventa e sete" (sempre por extenso).
- Números ilustrativos do mecanismo: dizer "números ilustrativos, não cotações reais".
- Siglas: soletrar na primeira vez (ex.: "AER, a American Economic Review").

## O que NÃO fazer

- Nunca clonar voz de celebridade ou de pessoa real sem direitos (V04/V11).
- Nunca usar persona de IA se passando por especialista em tema sensível.
- Nunca afirmar que áudio foi produzido em dry-run (ver `out/narracao-plano.md`).
