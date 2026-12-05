# PROVIDERS_REAL — provedores Google reais (TTS, Imagen, Veo)

> v0.5.0 — 2026-12-04. Integra os três provedores Google da entrega usando
> apenas stdlib (`urllib.request`, `urllib.error`, `json`, `base64`, `time`,
> `os`), mantendo `dry_run=True` honesto por padrão (V09) e credenciais
> isoladas no `.env` (V02). Código em `src/dark_video_generator/providers/`.

## 1. Visão geral

| Provedor | Classe (`name`) | Variável de modelo/voz | Padrão | Papel |
|---|---|---|---|---|
| Google Cloud TTS | `GoogleTTSProvider` (`google-tts`) | `GOOGLE_TTS_VOICE` | `pt-BR-Neural2-B` (`pt-BR`) | Fallback de narração (MP3) |
| Google Imagen | `ImageProvider` (`image`) | `GOOGLE_IMAGEN_MODEL` | `imagen-3.0-generate-002` | Imagens estáticas (stills) |
| Google Veo | `VideoProvider` (`video`) | `GOOGLE_VEO_MODEL` | `veo-2.0-generate-001` | Clipes de B-roll (1–8 s, V13) |

## 2. Segurança (V02) e disponibilidade

- **Credencial única:** `GOOGLE_API_KEY`, carregada do `.env` ou do ambiente (nunca hardcoded em código, testes, documentação ou logs).
- **Placeholders:** valores presentes em `config.PLACEHOLDER_VALUES` (ex.: `SUA_CHAVE_GOOGLE_AQUI` em `.env.example`) são tratados como ausentes por `is_placeholder()`.
- **`is_available()`:** devolve `bool(self.api_key) and not is_placeholder(self.api_key)`.
- **Falha explícita sem chave:** com `dry_run=False` e `not is_available()`, todos os três provedores levantam `ProviderNotAvailableError` (`providers/base.py`) em pt-BR orientando configurar `GOOGLE_API_KEY` no `.env`.
- **Sanitização:** `GoogleTTSProvider` envia a chave via query string `?key=...` conforme contrato da API Text-to-Speech e mascara qualquer ocorrência da chave caso uma exceção de transporte a contenha.

## 3. Dry-run honesto (V09)

Com `dry_run=True` (padrão de `synthesize()`):
- Nenhuma chamada HTTP é executada e nenhuma mídia é produzida.
- O retorno sempre marca `status: "dry-run"` e `audio_produced: False` / `image_produced: False` / `video_produced: False`.
- As notas de dry-run nunca utilizam a palavra `"gerado"`.
- `ImageProvider` preserva `plan_image_prompt(scene_visual_direction, title)` e `LICENSE_NOTE`; `VideoProvider` preserva `plan_broll(broll_prompts)`.

## 4. GoogleTTSProvider (`providers/google_tts.py`)

- **Assinatura:** `GoogleTTSProvider(api_key=None, voice_name=None, language_code="pt-BR")`
- **Endpoint:** `POST https://texttospeech.googleapis.com/v1/text:synthesize?key={api_key}`
- **Headers:** `{"Content-Type": "application/json"}`
- **Payload:**

```json
{
  "input": {"text": "<texto>"},
  "voice": {"languageCode": "pt-BR", "name": "pt-BR-Neural2-B"},
  "audioConfig": {"audioEncoding": "MP3"}
}
```

- **Decodificação:** lê `data["audioContent"]` e decodifica com `base64.b64decode(..., validate=True)`. Ausência, base64 inválido ou payload vazio levantam `ProviderNotAvailableError`.
- **Retorno (`dry_run=False`):** `{"status": "ok", "provider": "google-tts", "voice_name": voice, "bytes": len(audio), "audio_produced": True, "audio_bytes": audio}`.

## 5. ImageProvider (`providers/image.py`)

- **Assinatura:** `ImageProvider(api_key=None, model_id=None)`
- **Aspectos aceitos:** `("16:9", "9:16")` (padrão `"16:9"`; qualquer outro valor levanta `ValueError`).
- **Endpoint:** `POST https://generativelanguage.googleapis.com/v1beta/models/{model_id}:predict`
- **Headers:** `{"x-goog-api-key": api_key, "Content-Type": "application/json"}`
- **Payload:**

```json
{
  "instances": [{"prompt": "<prompt>"}],
  "parameters": {"sampleCount": 1, "aspectRatio": "16:9"}
}
```

- **Decodificação:** extrai `predictions[0]["bytesBase64Encoded"]` e `mimeType` (padrão `"image/png"`). Base64 ausente ou inválido levanta `ProviderNotAvailableError`.
- **Retorno (`dry_run=False`):** `{"status": "ok", "provider": "image", "model_id": model_id, "aspect_ratio": aspect_ratio, "mime_type": mime, "bytes": len(img), "image_produced": True, "image_bytes": img, "license_note": LICENSE_NOTE}`.

## 6. VideoProvider (`providers/video.py`) — V13, V19 e polling

- **Assinatura:** `VideoProvider(api_key=None, model_id=None)`
- **Guardrail V13 (stills-first, ≤ 8 s):** em `dry_run=False`, valida `duration_sec` **antes** da chave e da rede. Aceita inteiro de `1` a `8` (padrão `6`); fora da faixa levanta `ValueError("V13: clipe Veo limitado a no máximo 8 s")`.
- **Guardrail V19 (personagem travado):** aceita `image_bytes` (e `image_mime_type`, padrão `"image/png"`). Quando informado, injeta a imagem de referência em `instances[0]["image"] = {"bytesBase64Encoded": base64_ascii, "mimeType": mime}` para manter consistência visual do personagem entre clipes.
- **Início da operação assíncrona:**
  - `POST https://generativelanguage.googleapis.com/v1beta/models/{model_id}:predictLongRunning`
  - Headers: `{"x-goog-api-key": api_key, "Content-Type": "application/json"}`
  - Payload: `{"instances": [instance], "parameters": {"aspectRatio": aspect_ratio, "durationSeconds": duration_sec}}`
- **Polling da operação:**
  - `GET https://generativelanguage.googleapis.com/v1beta/{op_name}` com header `{"x-goog-api-key": api_key}`
  - Parâmetros: `poll_interval=5.0`, `max_polls=60`, `sleep_fn=time.sleep`.
  - Se a operação retornar campo `error` ou esgotar `max_polls` sem `done: true`, levanta `ProviderNotAvailableError`.
- **Extração do vídeo:**
  - **Por URI:** lê `response.generateVideoResponse.generatedSamples[0].video.uri` e baixa os bytes via `GET` com header `{"x-goog-api-key": api_key}`.
  - **Inline base64:** decodifica `bytesBase64Encoded` presente na amostra de resposta.
- **Retorno (`dry_run=False`):** `{"status": "ok", "provider": "video", "model_id": model_id, "duration_sec": duration_sec, "bytes": len(video), "video_produced": True, "video_bytes": video}`.

## 7. Retry e tratamento de falhas HTTP

Os três provedores compartilham a mesma política para chamadas reais (`retries=3`, `timeout=60`, `sleep_fn=time.sleep`):
- **Sem retry:** códigos HTTP `400`, `401` e `403` encerram imediatamente as tentativas e levantam `ProviderNotAvailableError`.
- **Com retry exponencial (`2 ** attempt`):** `urllib.error.URLError`, `TimeoutError` e códigos `HTTPError` transitórios (ex.: `429`, `500`, `503`), aguardando `sleep_fn(2 ** attempt)` entre tentativas (`attempt = 1, 2, ...`).
- Esgotadas as tentativas, levantam `ProviderNotAvailableError`.
