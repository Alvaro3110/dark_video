# PRD — Gerador de Vídeo Dark · Documentário Longo

> v0.2.0 — 2026-12-04. O motor produz vídeos prontos de ponta a ponta
> com o provedor Muse (manifest + `muse-render`) — ver `specs/MUSE_PROVIDER.md`.
> O detalhe de cada área vive na spec própria (ver mapa abaixo); este
> arquivo não repete o conteúdo delas.

## 1. O que é

Ferramenta em Python que transforma um **prompt pack v2.0** do dark-script-engine
em um **plano completo de documentário longo** (storyboard, narração ElevenLabs,
visuais, música, montagem ffmpeg e pacote de publicação) — e, com o
**provedor Muse** (v0.2.0), em um **vídeo pronto para o YouTube**: o motor
emite o `render-manifest.json`, o agente gera a mídia com as ferramentas
do Muse, e o motor valida, monta, queima legendas, normaliza loudness
e audita. O CLI Python nunca chama os modelos do Muse diretamente.
Consome os contratos de `dark-script-engine/specs/API_CONTRACT.md` e
espelha o padrão híbrido de provedores do `ai-video-factory`. Não
modifica nenhum dos dois projetos.

## 2. Formato-alvo

- Longo: 10–12 min, 16:9, 1920x1080, narração pt-BR a ~150 palavras/min.
- Capítulos a cada ~60 s; arco Pessoa contra Sistema (`specs/` do motor de roteiro).
- Segundo modo: Shorts 60 s, 9:16, 1080x1920.
- Exemplo de referência: caso Fraga/Soros/baht 1997 (estrutura do vídeo de
  referência analisado em `dark-script-engine/docs/REFERENCE_VIDEO.md` — estrutura
  apenas, sem copiar narração, imagem ou música).

## 3. Requisitos

| ID | Requisito | Onde é provado |
|---|---|---|
| R01 | Recusar pack reprovado (`overall_passed=false`) ou sem divulgação de IA | `stages/ingest.py`, `tests/test_ingest.py` |
| R02 | Narração ElevenLabs first-class (chunking, custo, fallback Google TTS) | `specs/ELEVENLABS.md` |
| R03 | Um plano visual por cena, só ativos licenciados | `specs/VISUALS.md` |
| R04 | Música original/licenciada, mix com alvo -14 LUFS | `stages/music.py` |
| R05 | Plano de montagem ffmpeg real, a partir do storyboard | `specs/RENDER.md` |
| R06 | Pacote de publicação honesto (títulos, descrição, checklist V01–V16) | `specs/YOUTUBE_PUBLISH.md` |
| R07 | Dry-run honesto: nada produzido de fato, nada afirmado como pronto | `specs/PIPELINE.md` |
| R08 | Nenhuma chave real no repo; custo estimado antes da produção real | `docs/COSTS.md` |
| R09 | Provedor Muse: render manifest por vídeo + `muse-render` que valida assets, monta com ffmpeg, queima legendas, normaliza loudness e audita | `specs/MUSE_PROVIDER.md`, `stages/muse_render.py` |
| R10 | Motion map, plano de SFX, caderno de aprendizado, design.md por canal e SRT por palavra (medido ou estimado, sempre rotulado) | `specs/MOTION_MAP.md`, `specs/SFX.md`, `specs/APRENDIZADO.md`, `specs/STYLES.md`, `specs/RENDER.md` §5 |

## 4. Fora de escopo (v0.2.0)

Publicação automática no YouTube, download do MP4 final, produção real de
imagem/vídeo por IA dentro do CLI Python (stubs honestos — a mídia vem do
agente, via manifest), edição no editor web de qualquer ferramenta.

## 5. Mapa das specs

- `ARCHITECTURE.md` — módulos e dependências. `PIPELINE.md` — ordem dos estágios.
- `ELEVENLABS.md` — narração. `VISUALS.md` — imagens/B-roll. `RENDER.md` — ffmpeg.
- `YOUTUBE_PUBLISH.md` — publicação. `DATA_MODEL.md` — modelos. `API_CONTRACT.md` — contratos.
- `MUSE_PROVIDER.md` — render manifest + `muse-render` (v0.2.0). `MOTION_MAP.md` — mapa de motion.
- `SFX.md` — plano de efeitos sonoros. `APRENDIZADO.md` — caderno de aprendizado (V18 proposta).
