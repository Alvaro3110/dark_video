# PRIMEIRO VÍDEO — ficha de produção

> Vídeo 1 do canal: "Como Armínio Fraga e George Soros apostaram contra
> o baht da Tailândia em 1997" — documentário longo, arco Pessoa contra
> Sistema. Pack de produção emitido em 2026-12-04 (dry-run, sem gasto),
> atualizado na v0.1.2 com estilo, gatilhos e animação por código.
> **Status: pack pronto. Nenhum áudio, imagem ou vídeo foi produzido.**

## 1. O que está pronto

| Item | Valor verificado |
|---|---|
| Título | Como Armínio Fraga e George Soros apostaram contra o baht da Tailândia em 1997 |
| Formato | long · 16:9 · 1920x1080 · 12 min (690 s) · 7 cenas |
| Capítulos | 15 (00:00 a 11:22; último termina em 690 s — ffmetadata corrigido em v0.1.1) |
| Arco | Pessoa contra Sistema (hook → mecanismo → batalha → contraponto → ironia → lição) |
| Auditoria | 7/7 verificações aprovadas (`audit --pack`) — v0.1.2 adicionou o check V15 (B-roll planejado em cada cena) |
| Estilo | `documentary-illustrated` (`--style`; ver `config/styles.yaml`) |
| Motion graphics | Gatilhos no storyboard (ex.: '2 de julho' → destaque na linha do tempo; 'baht' → contador) |
| Animação por código | Cena 4 (`animacao-cena-04.html`, HTML autocontido, offline — V16) |
| B-roll | Todo clipe marcado como não verificado no manifesto — verificação no timestamp obrigatória antes da montagem (V15) |
| Custo estimado da narração | **US$ 0,36** — 4.528 caracteres, Multilingual v2, US$ 0,08/1.000 (taxa verificada em 2026-12-04; conferir elevenlabs.io/pricing antes de rodar) |
| ffmpeg | 6.1.1-3ubuntu5 disponível nesta VM (v0.4.0 / v0.5.0; v0.1.2 usava 8.1.2) |
| Provedores | todos sem chave no `.env` desta VM — comportamento esperado em dry-run (ver `docs/ENV_SETUP.md`) |

Pack em `out/primeiro-video/` (11 artefatos):

- `storyboard.md` — 1 plano visual por cena (mapa, linha do tempo, gráfico, ilustração, texto na tela) + gatilhos de motion graphics
- `animacao-cena-04.html` — animação por código da cena 4 (timeline-sweep, autocontida, offline)
- `narracao-plano.md` + `narracao.srt` — chunks por cena e legendas estimadas
- `visuais-plano.md` — manifesto de imagens com licença (domínio público / original)
- `musica.json` — trilha original, alvo -14 LUFS
- `ffmpeg-plano.sh` — montagem por cena (zoompan, fade, título do capítulo) + concatenação
- `montagem-plano.md` — resumo legível da montagem
- `capitulos.ffmetadata` — 15 capítulos, fim = início do próximo
- `publish-pack.json` — títulos honestos, descrição com capítulos e bibliografia, divulgação de IA
- `custo.json` — estimativa ElevenLabs

## 2. Divergência honesta — ler antes de produzir

A narração do pack de exemplo é **condensada**: 4.528 caracteres ≈
**4,5 min de fala** para um vídeo de 12 min. O SRT estimado mostra
isso — a cena 3 tem 120 s de duração planejada para ~40 s de fala, e
a última fala termina aos ~10:31. **O vídeo final não pode ter cenas
longas em silêncio.** Duas saídas (escolher uma):

- **A (recomendada):** usar a narração completa do roteiro do
  dark-script-engine para o mesmo caso (~1.650 palavras, ≈ 10.000
  caracteres, ≈ 10 min de fala) — produzir um novo prompt pack a partir
  do roteiro completo e rodar o plano de novo. Custo estimado da
  narração completa: ≈ US$ 0,80 na taxa reportada.
- **B:** aceitar um vídeo mais curto: produzir os áudios cena a cena com
  `narrate --approve` e rodar `retime` (ou rodar diretamente `produce --approve`)
  para re-temporizar as cenas pela duração real medida com `ffprobe` (≈ 5 min)
  e re-emitir pack, SRT, `ffmetadata` e plano `ffmpeg`.

Em qualquer das duas, a regra é a mesma: **depois de produzir o áudio
real com `narrate --approve`, rodar `retime` para medir cada arquivo
com `ffprobe` e re-temporizar** (automático em `produce`; ver
`specs/NARRATE.md`, `specs/RETIME.md`, `specs/PRODUCE.md` e
`docs/PRODUCTION_GUIDE.md` §4–§5).

## 3. Checklist — do pack ao MP4

- [ ] **Configurar e validar o `.env` (`docs/ENV_SETUP.md`):** copiar
      `.env.example` para `.env`, preencher `ELEVENLABS_API_KEY`,
      `ELEVENLABS_VOICE_ID` e `GOOGLE_API_KEY` (ou `PIPER_VOICE_MODEL`), e
      rodar `doctor --strict` até retornar `PRONTO`.
- [ ] **Roteiro completo (opção A):** emitir o prompt pack no
      `dark-script-engine` (ou via aba **Roteiro** do painel web usando o
      motor embutido de fallback `brief_builder.py`) e revisar o plano.
- [ ] **Teste de voz (1 cena, v0.4.0+):** rodar
      `narrate --pack <pack>.json --out out/primeiro-video/assets --scene 1`
      (dry-run) e depois `--approve`; ouvir a cena inteira e ajustar
      `ELEVENLABS_STABILITY` se necessário.
- [ ] **Prévia de estilo visual (V14, v0.5.0):** rodar
      `generate-visuals --pack <pack>.json --out out/primeiro-video/assets --style documentary-illustrated --preview-only --approve`
      (ou `produce --preview-only --approve`) para travar paleta, traço e
      personagem em até 3 cenas antes de produzir o vídeo inteiro.
- [ ] **Produção completa em 1 comando (v0.5.0) OU por estágios:**
      - *Via `produce`:* rodar
        `produce --pack <pack>.json --out out/primeiro-video --style documentary-illustrated --approve --approve-motion-map`
        (opcional: `--music <trilha.mp3>`, `--character-ref <img.png>`,
        `--max-video-clips 0..2`, `--with-shorts`). O comando executa
        `narrate` retomável → `retime` por `ffprobe` → `generate-visuals`
        retomável (Imagen 3 / Veo 2) → `render-manifest` → `muse-render`
        com ducking automático e `-14 LUFS`.
      - *Via estágios separados:* `narrate --approve` → `retime` →
        `generate-visuals --approve` (ou mídia do agente Muse) →
        `motion-map --approve` → `render-manifest` → `muse-render --approve`.
- [ ] **B-roll (V15) e Animação por código (V16):** verificar cada clipe
      no timestamp e capturar `animacao-cena-04.html` (`stages/hyperframes.py`).
- [ ] **Pré-visualização final e Loudness (-14 LUFS):** o `muse-render`
      já aplica ducking automático (`sidechaincompress`) quando há música e
      `loudnorm` em duas passadas; assistir à abertura (0–30 s) e ao vídeo
      inteiro antes de publicar (V09).
- [ ] **Upload manual:** Studio → título, descrição, capítulos,
      bibliografia, thumbnail 1280x720, marcar "Conteúdo alterado ou
      sintético", disclaimer educacional na descrição.

## 4. O que já chegou em v0.4.0 / v0.5.0 e o que ainda falta

**Resolvido na v0.4.0:**
- Comando `narrate` no CLI (`specs/NARRATE.md`) — plano dry-run por cena e
  síntese real cena a cena com `--approve` (ElevenLabs ou Piper local opcional).
- Re-temporização automática com `retime` no CLI (`specs/RETIME.md`) —
  mede cada áudio com `ffprobe` e re-emite `prompt-pack-retimado.json`,
  `narracao-retimada.srt`, `capitulos-retimados.ffmetadata` (V07) e
  `ffmpeg-plano-retimado.sh`.

**Resolvido na v0.5.0:**
- **Diagnóstico e setup (`doctor` + `docs/ENV_SETUP.md`):** checagem completa
  do `.env`, chaves, provedores e ferramentas sem expor segredos (V02).
- **Provedores Google reais (`specs/PROVIDERS_REAL.md`):** Google Imagen 3
  (`providers/image.py`), Google Veo 2 (`providers/video.py`, V13/V19) e
  Google Cloud TTS (`providers/google_tts.py`, fallback automático em `narrate`).
- **Visuais cena a cena (`generate-visuals`, `specs/VISUALS_GEN.md`):**
  prévia V14 (`--preview-only`), trava de personagem V19 (`--character-ref`)
  e retomada idempotente.
- **Produção ponta a ponta (`produce`, `specs/PRODUCE.md`):** comando único
  (e aba **Vídeo** no painel web) que liga narração, `retime`, visuais,
  ducking automático de música (`sidechaincompress` em `muse_render.py`),
  `-14 LUFS`, `publish-pack.json` e Shorts opcionais.
- **Fallback embutido de brief (`stages/brief_builder.py`, `specs/BRIEF_FALLBACK.md`):**
  permite gerar e aprovar roteiro + `prompt-pack.json` v2.0 no painel web
  mesmo sem o repositório `dark-script-engine` montado.

**Ainda pendente / melhorias futuras:**
- Geração do roteiro longo completo (~1.650 palavras) no pack de exemplo
  (o `examples/prompt-pack-exemplo.json` continua condensado por compatibilidade).
- Validação da skill de transcrições dentro do motor de roteiro externo.
