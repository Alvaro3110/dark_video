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
| ffmpeg | 6.1.1-3ubuntu5 disponível nesta VM (v0.4.0; v0.1.2 usava 8.1.2) |
| Provedores | todos indisponíveis (sem chave) — comportamento esperado em dry-run |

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
  `narrate --approve` e rodar `retime` para re-temporizar as cenas pela
  duração real medida com `ffprobe` (≈ 5 min) e re-emitir pack, SRT,
  `ffmetadata` e plano `ffmpeg`.

Em qualquer das duas, a regra é a mesma: **depois de produzir o áudio
real com `narrate --approve`, rodar `retime` para medir cada arquivo
com `ffprobe` e re-temporizar** (ver `specs/NARRATE.md`,
`specs/RETIME.md` e `docs/PRODUCTION_GUIDE.md` §4).

## 3. Checklist — do pack ao MP4

- [ ] **Roteiro completo (opção A):** emitir o prompt pack a partir do
      roteiro completo no dark-script-engine e rodar `plan` de novo.
- [ ] **ElevenLabs:** preencher `.env` (`ELEVENLABS_API_KEY`,
      `ELEVENLABS_VOICE_ID`, modelo `eleven_multilingual_v2`);
      `check-providers` precisa mostrar `elevenlabs: disponível` (ou usar
      Piper local opcional via `PIPER_VOICE_MODEL` — `docs/PROVIDERS-LOCAIS.md` §2).
- [ ] **Teste de voz (1 cena, v0.4.0):** rodar
      `narrate --pack <pack>.json --out out/primeiro-video --scene 1` (dry-run)
      e depois com `--approve`; ouvir a cena inteira, ajustar
      `ELEVENLABS_STABILITY` e escrever números/datas por extenso.
- [ ] **Narração completa (v0.4.0):** rodar
      `narrate --pack <pack>.json --out out/primeiro-video --approve`
      para produzir `narracao-cenaXX.mp3` (ou `--naming legacy` para
      `narracao_XX.mp3` — ver `specs/NARRATE.md` e `docs/PRODUCTION_GUIDE.md` §4).
- [ ] **Estilo visual (V14):** gerar 3–5 imagens de prévia, aprovar,
      travar a frase de estilo; só então gerar o conjunto. Estilo
      escolhido: `documentary-illustrated` (`--style`).
- [ ] **B-roll (V15, novo):** verificar cada clipe no timestamp — o que
      está na tela, se combina com a narração, fonte/licença — e
      registrar a verificação antes da montagem.
- [ ] **Animação por código (V16, novo):** capturar `animacao-cena-04.html`
      em vídeo (gravação de tela ou `stages/hyperframes.py`) para usar na montagem.
- [ ] **Visuais:** 1 imagem por cena → `cena_XX.png` (3840x2160
      quando possível); foto real primeiro (Wikimedia Commons).
- [ ] **Veo (opcional):** no máximo 1–2 clipes de 8 s (abertura/fecho);
      conferir no Flow se Fast/Quality ainda existem (saída prevista
      em 05/12/2026).
- [ ] **Re-temporização automática (v0.4.0):** rodar
      `retime --pack <pack>.json --audio-dir out/primeiro-video --out out/primeiro-video-retimado`
      para medir cada áudio com `ffprobe`, re-temporizar cenas e capítulos
      sem sobreposição (V07) e emitir SRT, `ffmetadata` e `ffmpeg-plano-retimado.sh`
      (`specs/RETIME.md`).
- [ ] **Montagem:** `bash out/primeiro-video-retimado/ffmpeg-plano-retimado.sh`
      ou `muse-render --approve` (só após revisar tudo — V09).
- [ ] **Pré-visualização final (novo, v0.1.2):** assistir à abertura
      (0–30 s) e conferir se os cortes acompanham a narração antes de
      considerar a exportação 1080p concluída.
- [ ] **Loudness:** duas passadas do `loudnorm` para -14 LUFS / -1 dBTP
      (ver `docs/PRODUCTION_GUIDE.md` §6).
- [ ] **Revisão final:** assistir ao vídeo inteiro; conferir capítulos
      no player e legendas contra a narração.
- [ ] **Upload manual:** Studio → título, descrição, capítulos,
      bibliografia, thumbnail 1280x720, marcar "Conteúdo alterado ou
      sintético", disclaimer educacional na descrição.

## 4. O que já chegou em v0.4.0 e o que ainda falta para o vídeo 2

**Resolvido na v0.4.0:**
- Comando `narrate` no CLI (`specs/NARRATE.md`) — plano dry-run por cena e
  síntese real cena a cena com `--approve` (ElevenLabs ou Piper local opcional).
- Re-temporização automática com `retime` no CLI (`specs/RETIME.md`) —
  mede cada áudio com `ffprobe` e re-emite `prompt-pack-retimado.json`,
  `narracao-retimada.srt`, `capitulos-retimados.ffmetadata` (V07) e
  `ffmpeg-plano-retimado.sh`.

**Ainda pendente / melhorias futuras:**
- Integração real de imagem (Imagen) e de vídeo (Veo/Flow) direto no CLI
  Python — esses provedores seguem stubs honestos (a mídia de IA entra
  pelo provedor Muse via `render-manifest.json` + `muse-render`, v0.2.0).
- Geração do roteiro completo direto no prompt pack (o pack de exemplo é condensado).
- Validação da skill de transcrições dentro do motor de roteiro
  (hoje a skill vive neste gerador e é aplicada no Antigravity, antes do roteiro).
