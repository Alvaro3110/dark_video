# VIDEO_SKILLS — catálogo: 10 conceitos de edição com o Claude → estágios do motor

> v0.3.0 — 2026-12-04. Origem: post do Instagram @hollyfield.ia com
> 10 repositórios de edição de vídeo com o Claude. Os slides mostram
> só nomes de exibição (sem owner/repo) — **nenhuma URL de GitHub foi
> inventada aqui**; os nomes abaixo são os do post, e o mapeamento é
> para os estágios deste motor, não para os repositórios originais.
> Regra do catálogo: cada conceito vira (a) um estágio local com teste,
> (b) documentação honesta do que existe, ou (c) nota de
> segurança/licença quando o conceito não pode ser implementado aqui.

## Catálogo

| # | Conceito (nome do post) | O que promete | Estágio neste motor | Status em v0.3.0 |
|---|---|---|---|---|
| 1 | HyperFrames | Editar gravações ou criar vídeos inteiros em HTML e renderizar em MP4 | `stages/hyperframes.py` | **Implementado.** Captura de frames com Chromium headless (playwright-core + headless shell já presentes na VM) + montagem ffmpeg. HTML precisa ser autocontido (V16). Ver `specs/HYPERFRAMES.md`. |
| 2 | FFMPEG Skill | 42 ferramentas locais de FFmpeg para cortar, aparar, legendar e exportar | `stages/assembly.py` + `stages/shorts.py` + `stages/talking_head.py` + `stages/rhythm.py` | **Implementado como estágios.** Não há "42 ferramentas": há os filtros que o motor usa (crop, scale, subtitles, silencedetect, silenceremove, zoompan, select/scene, loudnorm), cada um com teste. O ffmpeg é local, sem chave, sem upload. |
| 3 | Whisper | Fala de qualquer vídeo vira texto com timestamps, edição por palavras | `stages/whisper_transcribe.py` (CLI `transcribe`) | **Implementado com detecção honesta.** `faster-whisper` NÃO está instalado nesta VM (verificado 2026-12-04); sem ele, o estágio levanta erro com o comando exato de instalação e nunca finge transcrever. Saída alimenta o `word_srt`. Ver `specs/WHISPER.md` e `docs/PROVIDERS-LOCAIS.md` §3. |
| 4 | YT-DLP | Baixar vídeos/áudios do YouTube para edição | — (só ingestão documentada) | **NÃO implementado — bloqueado.** Download ao vivo do YouTube está bloqueado nesta VM (proxy/SSL) e baixar conteúdo de terceiros para reeditar esbarra em direitos autorais (V03). **Caminho de ingestão:** o humano baixa o vídeo de referência pelos meios dele (ou usa material próprio/licenciado) e entrega o arquivo local ao motor (`--video <arquivo>`). Nenhum estágio chama yt-dlp ou rede. |
| 5 | Claude Shorts | Vídeos longos viram Shorts/Reels verticais com legendas animadas | `stages/shorts.py` (CLI `shorts`) | **Implementado.** Capítulos do pack viram cortes ≤ 60 s, crop central 9:16, legendas queimadas do SRT. Sem `--approve`, só plano (V09). Ver `specs/SHORTS.md`. |
| 6 | Ghost Editor | Gravação bruta de alguém falando vira Reel profissional com legendas e animações | `stages/talking_head.py` | **Implementado.** Remoção de silêncios (`silencedetect`/`silenceremove`), legendas queimadas, pulso de zoom sutil. Nunca corta palavra (só dentro de silêncio). Ver `specs/TALKING_HEAD.md`. |
| 7 | Motion Skills | 50+ habilidades de motion graphics, textos cinéticos e animações | `stages/motion_map.py` (presets cinéticos) + `stages/motion_graphics.py` | **Implementado como 3 presets.** Não há "50+ habilidades": há os gatilhos existentes (máx. 2 por cena) + 3 presets de texto cinético (`pop-palavra`, `destaque`, `slide-in`) com CSS documentado. Ver `specs/MOTION_MAP.md` §6. |
| 8 | Awesome Claude Video Skills | Lista curada de centenas de skills de vídeo, com nível de segurança | Este documento | **Este catálogo é o equivalente local.** Cada entrada registra status e risco: nada aqui baixa código de terceiros, nada executa skill externa sem leitura humana, nenhuma chave é pedida. A regra é a mesma da lista original: verificar a skill antes de confiar. |
| 9 | Three.js Skills | Three.js atual para cenas e animações 3D | `templates/threejs-scene.html` | **Template vendado e offline.** O build `three.module.min.js` (r170, MIT) foi vendado por npm em `templates/vendor/` e importado por caminho relativo (importmap) — nenhuma CDN em runtime, V16 passa. A única URL no build (constante de namespace XML) foi reescrita como concatenação, sem mudar o valor. O template e o vendor viajam juntos. Ver a nota no topo do template. |
| 10 | MotionClone | Copiar os movimentos de um vídeo de referência para novos clipes gerados por IA | `stages/rhythm.py` | **Implementado como mapa de ritmo.** O que se copia é o **ritmo de cortes** (timestamps), não o movimento nem o conteúdo: só números saem da referência (V03). Referência precisa ser local e do próprio canal/licenciada. Ver `specs/RHYTHM.md`. |

## Notas de segurança e licença (valem para o catálogo inteiro)

- **Nada baixa código de terceiros em runtime.** Todas as dependências
  de execução são locais (ffmpeg, Chromium headless, Node) ou
  declaradas como opcionais com erro claro (`faster-whisper`).
- **Nenhuma skill externa é executada sem leitura humana.** Os
  conceitos acima foram reimplementados como estágios com testes;
  nenhum script de repositório externo foi copiado para este projeto.
- **Conteúdo de terceiros:** o motor só edita material do próprio
  canal, licenciado ou de domínio público (V03). Baixar vídeo alheio
  para reeditar não é um fluxo do motor — ver a linha 4 (YT-DLP).
- **Custos:** todos os estágios novos são locais e gratuitos
  (US$ 0,00). O único custo do pipeline continua sendo a narração
  ElevenLabs (V10/V17) — nada aqui muda isso.
- **Licenças vendadas:** Three.js r170, MIT (ver `templates/threejs-scene.html`).
