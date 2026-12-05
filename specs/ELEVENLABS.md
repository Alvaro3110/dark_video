# ELEVENLABS — narração (provedor principal)

> v0.5.0 — 2026-12-04. Síntese cena a cena pelo CLI `narrate` em
> `specs/NARRATE.md` (ElevenLabs principal, fallback real Google Cloud TTS
> em `specs/PROVIDERS_REAL.md` e Piper local em `docs/PROVIDERS-LOCAIS.md`);
> re-temporização em `specs/RETIME.md`; setup do `.env` em `docs/ENV_SETUP.md`
> e `docs/ELEVENLABS_SETUP.md`; custos em `docs/COSTS.md`; pesquisa em
> `docs/RESEARCH.md` §1; código em `src/dark_video_generator/providers/elevenlabs.py`.

## 1. Setup (resumo — o detalhe está em docs/ELEVENLABS_SETUP.md)

1. Criar a chave no ElevenLabs Dashboard e guardar no `.env` (ou Secure Vault).
2. Escolher **uma** voz de narrador por canal (V04) e registrar o `voice_id` no `.env`.
3. Testar com 1 cena (`plan` + `cost-estimate` + `narrate --scene 1`) antes de qualquer produção real.

## 2. Variáveis de ambiente

`ELEVENLABS_API_KEY`, `ELEVENLABS_VOICE_ID`, `ELEVENLABS_MODEL_ID`
(padrão `eleven_multilingual_v2`), `ELEVENLABS_STABILITY`,
`ELEVENLABS_SIMILARITY_BOOST`, `ELEVENLABS_STYLE`, `ELEVENLABS_USE_SPEAKER_BOOST`,
`ELEVENLABS_SPEED` (padrão 1,0 — só é enviado quando o modelo é `eleven_v3`).
Valores em `.env.example` são placeholders — placeholder é tratado como ausente.

## 3. API (resumo verificado em 2026-12-04 — conferir elevenlabs.io/pricing)

`POST https://api.elevenlabs.io/v1/text-to-speech/{voice_id}`, header `xi-api-key`,
corpo `{model_id, text, voice_settings:{stability, similarity_boost, style,
use_speaker_boost}}`, `output_format` na query string.

**Modelo v3 — regra nova (v0.1.1, pesquisa em `docs/RESEARCH.md` §1.3):**
o `eleven_v3` ignora `similarity_boost`, `style` e `use_speaker_boost` e
só respeita `stability` e `speed`. O `build_request_payload()` envia só
esses dois campos quando o modelo é v3. O v3 aceita audio tags de
direção (ex.: `[whispers]`), mas este projeto **não as usa por padrão**
— testar em 1 cena antes de adotar. O padrão do projeto continua
**Multilingual v2** (narração neutra e consistente para documentário
longo); v3 é opção para o hook, com comparação na mesma voz antes de
adotar. `eleven_multilingual_v4` (set/2026) existe, mas não foi testado
aqui — verificar na doc oficial antes de usar.

**Preço — divergência registrada:** leituras mais recentes da página
oficial (out–nov/2026) indicam US$ 0,08 / 1.000 caracteres (Multilingual
v2/v3/v4) e US$ 0,04 (Flash); fontes de jun–ago/2026 reportam US$ 0,10 /
US$ 0,05. O projeto mantém 0,08 / 0,04 — **conferir elevenlabs.io/pricing
antes de rodar**; a estimativa não é fatura.

## 4. Chunking e limites

- Máximo **2.500 caracteres por chunk** neste projeto (margem segura; limites por
  requisição por modelo em `config/providers.yaml`: Multilingual v2/v4 10.000,
  Flash v2.5 40.000, v3 5.000).
- Corte em fronteira de frase; frase maior que o limite é cortada em fronteira
  de palavra. Um chunk nunca mistura duas cenas.
- Ritmo de referência: ~1.000 caracteres ≈ 1 min de fala; ~150 palavras/min.
- **Preset recomendado (narração longa, v2):** stability 0,5 ·
  similarity_boost 0,75 · style 0,0 · use_speaker_boost true
  (ver `docs/RESEARCH.md` §1.3). Escrever números e datas por extenso
  quando a leitura importar; siglas por extenso na primeira ocorrência.
- **Produção real do áudio (v0.4.0 / v0.5.0):** use o CLI `narrate`
  (`specs/NARRATE.md`) ou o fluxo unificado `produce` (`specs/PRODUCE.md`) —
  sem `--approve`, emitem apenas planos dry-run sem chamar o provedor; com
  `--approve`, sintetiza cena a cena via ElevenLabs (ou fallback automático
  Google Cloud TTS / Piper local), respeitando chunks de 2.500 caracteres,
  orçamento V17 e registro no ledger (`out/cost-ledger.jsonl`). Use
  `--scene 1 --approve` para validar a voz em uma cena antes do vídeo
  inteiro (`docs/PRODUCTION_GUIDE.md` §4). Depois de produzir os áudios,
  rode o CLI `retime` (`specs/RETIME.md`, automático dentro de `produce`) para
  medir cada arquivo com `ffprobe`, re-temporizar cenas e capítulos sem
  sobreposição (V07) e re-emitir o pack, o SRT, o `ffmetadata` e o plano `ffmpeg`.

## 5. Custo, fallback e dry-run

- Custo estimado por chunk a partir das taxas de `config/providers.yaml`
  (ver `docs/COSTS.md` — taxas marcadas "conferir antes de rodar", nunca garantidas).
- **Fallback real de narração (v0.5.0):** quando ElevenLabs não está configurado,
  o `narrate --provider auto` tenta automaticamente **Google Cloud TTS**
  (`providers/google_tts.py`, `GoogleTTSProvider`, REST `text:synthesize` via
  `GOOGLE_API_KEY`, voz padrão `pt-BR-Neural2-B` em `GOOGLE_TTS_VOICE` — ver
  `specs/PROVIDERS_REAL.md`) e, em seguida, **Piper TTS local** gratuito via
  `PIPER_VOICE_MODEL` (`docs/PROVIDERS-LOCAIS.md` §2). Também é possível
  selecionar explicitamente com `--provider google-tts` ou `--provider piper`.
  Em dry-run (`dry_run=True` / sem `--approve`), nenhum provedor é chamado e
  o resultado é apenas plano + manifesto — nunca áudio.
- Retry: até 3 tentativas na chamada real (backoff); 400/401/422 (ElevenLabs) e
  400/401/403 (Google TTS) não repetem.

## 6. O que NÃO fazer

- Nunca colocar a chave no código, nos docs, nos testes ou no chat (V02).
- Nunca clonar voz de celebridade ou de pessoa real sem direitos (V04/V11).
- Nunca usar persona de IA se passando por especialista em tema sensível (V11).
- Nunca trocar a voz do canal no meio de uma série sem registrar o motivo.
