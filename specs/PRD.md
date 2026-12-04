# PRD — Gerador de Vídeo Dark · Documentário Longo

> v0.1.0 — 2026-12-04. Fonte da verdade do produto. O detalhe de cada área vive
> na spec própria (ver mapa abaixo); este arquivo não repete o conteúdo delas.

## 1. O que é

Ferramenta em Python que transforma um **prompt pack v2.0** do dark-script-engine
em um **plano completo de documentário longo** (storyboard, narração ElevenLabs,
visuais, música, montagem ffmpeg e pacote de publicação). Consome os contratos
de `dark-script-engine/specs/API_CONTRACT.md` e espelha o padrão híbrido de
provedores do `ai-video-factory`. Não modifica nenhum dos dois projetos.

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

## 4. Fora de escopo (v0.1.0)

Publicação automática no YouTube, download do MP4 final, produção real de
imagem/vídeo por IA (stubs), edição no editor web de qualquer ferramenta.

## 5. Mapa das specs

- `ARCHITECTURE.md` — módulos e dependências. `PIPELINE.md` — ordem dos estágios.
- `ELEVENLABS.md` — narração. `VISUALS.md` — imagens/B-roll. `RENDER.md` — ffmpeg.
- `YOUTUBE_PUBLISH.md` — publicação. `DATA_MODEL.md` — modelos. `API_CONTRACT.md` — contratos.
