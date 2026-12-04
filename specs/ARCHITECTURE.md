# ARCHITECTURE — Gerador de Vídeo Dark

> v0.1.0 — 2026-12-04. Padrão espelhado do AI Video Factory: registry híbrido +
> fallback, estágios em ordem fixa, observabilidade separada, dry-run por padrão.

## 1. Árvore (resumo)

```
src/dark_video_generator/
├── models.py            # PromptPack, StoryboardScene, NarrationChunk, CostEstimate
├── config.py            # providers.yaml + .env (placeholders = ausente)
├── pipeline.py          # orquestra os 7 estágios; bloqueia sem --approve
├── cli.py               # plan | generate | audit | check-providers | check-ffmpeg | cost-estimate
├── providers/           # base.py, registry.py, elevenlabs.py, google_tts.py, image.py, video.py
├── stages/              # ingest, storyboard, narration, visuals, music, assembly, publish
│                        # + whisper_transcribe, shorts, hyperframes, talking_head, rhythm (v0.3.0)
├── scripts/             # hyperframes_capture.mjs (Node + playwright-core, captura de frames)
└── observability/       # logging.py, cost.py, metrics.py
```

## 2. Decisões

- **Só stdlib + PyYAML + pytest.** Sem SDKs de provedor em v0.1.0 (a chamada
  ElevenLabs usa `urllib` e é isolada em `providers/elevenlabs.py`).
- **Máx. 150 linhas por função**, uma responsabilidade por função; I/O isolado
  em `pipeline.py` e `cli.py`; funções puras quando possível.
- **Taxas e limites em `config/providers.yaml`** (com `verified_at`), nunca no código.
- **Stubs nunca afirmam produção**: `synthesize()` em dry-run devolve plano;
  fora do dry-run, stub levanta `NotImplementedError`.
- **Registry híbrido**: narração prefere ElevenLabs, fallback Google TTS
  (`providers/registry.py`, mesmo padrão do AI Video Factory).

## 3. Dependências externas

dark-script-engine (prompt pack v2.0, entrada) e ai-video-factory (padrão de
provedores). Nenhum dos dois é modificado; os contratos estão em
`specs/API_CONTRACT.md`.
