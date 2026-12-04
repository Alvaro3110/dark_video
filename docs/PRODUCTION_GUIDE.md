# PRODUCTION_GUIDE — como criar um vídeo com este gerador

> v0.1.3: prefere tela a terminal? Use o painel web —
> `python -m dark_video_generator.serve` (ver `specs/UI.md`).
> Slides viram vídeo com `slides` (ver `specs/SLIDES.md`);
> custos e orçamento em `docs/COSTS.md`.

> Guia adaptado a partir da pesquisa em `docs/RESEARCH.md` (2026-12-04).
> Do brief ao upload, com o comando exato, o que conferir em cada portão
> e o que ainda precisa de conferência na hora de rodar. Tempo estimado
> para o primeiro vídeo: 2–3 h de trabalho humano (a maior parte é
> revisão e geração de visuais); os comandos do gerador levam minutos.

## 0. Antes de começar — checklist de conta

- [ ] Conta ElevenLabs com chave de API (ver `docs/ELEVENLABS_SETUP.md`).
- [ ] Uma voz de narrador escolhida e registrada (`ELEVENLABS_VOICE_ID`).
- [ ] ffmpeg instalado (`check-ffmpeg` — nesta VM: 8.1.2).
- [ ] Conta do Google Flow / acesso ao Imagen, se for usar clipes Veo.
- [ ] `.env` preenchido (copiar de `.env.example`; nunca versionar).
- [ ] **Novo (v0.1.2):** estilo do vídeo escolhido (`--style`, ver `config/styles.yaml`).

## 0b. Escolher a história por evidência (novo, v0.1.2)

Antes do roteiro, compare os uploads recentes do canal de referência
(técnica do vídeo do AndyNoCode — ver `docs/RESEARCH.md` §6.1):

```bash
cd ~/workspace/dark-video-generator
python -m dark_video_generator.cli story-select --table examples/story-selection-exemplo.json
```

A tabela é **humana**: o humano cola as views reais vistas no
YouTube (`/browser` no Antigravity). O comando ordena por
**views/dia** (não views totais) e diz qual história venceu e por
quê. Sem tabela, a etapa é pulada — o gerador nunca inventa view
count. Exemplo de tabela em `examples/story-selection-exemplo.json`.

## 0c. Skill de transcrições (novo, v0.1.2)

Antes de escrever o roteiro, estude **6 transcrições** do canal/estilo
de referência e destile a skill (template em
`templates/skill-transcript-study.md`, detalhe em
`specs/TRANSCRIPT_SKILL.md`):

1. No Antigravity, peça para estudar as 6 transcrições e preencher a
   tabela de observações (hook, tom, frase média, beat, frases a evitar).
2. Agregue com `distil_skill()` e valide o roteiro com
   `validate_script_against_skill()` — hook nos primeiros 30 s, frase
   média na faixa, nenhuma frase banida, um beat por trecho.
3. **Não copie nenhuma frase de transcrição** — só métricas e padrões.
   A skill mede como se conta; a tese própria continua obrigatória (Y01).

## 1. Roteiro — no dark-script-engine (só leitura a partir daqui)

```bash
cd ~/workspace/dark-script-engine
python -m dark_engine.cli generate --brief examples/brief-pessoa-contra-sistema.yaml --out out/ --approve
# Saída esperada: APROVADO 15/15, com roteiro.md, roteiro.json,
# narracao.srt e prompt-pack.json (v2.0).
```

**Portão:** sem `overall_passed=true` e sem `ai_disclosure=true`, o
gerador de vídeo recusa o pack (V01/V06). Não existe "usar mesmo assim".

## 2. Plano — no gerador de vídeo (dry-run, sem gastar nada)

```bash
cd ~/workspace/dark-video-generator
python -m dark_video_generator.cli audit --pack <pack>.json
python -m dark_video_generator.cli cost-estimate --pack <pack>.json
python -m dark_video_generator.cli plan --pack <pack>.json --out out/<video>/ --style documentary-illustrated
```

**Portão:** `audit` precisa dar 7/7. `cost-estimate` mostra o custo
da narração — conferir a taxa vigente em elevenlabs.io/pricing antes
de rodar (a estimativa usa a taxa de `config/providers.yaml`,
verificada em 2026-12-04; fontes divergem entre US$ 0,08 e US$ 0,10
por 1.000 caracteres — ver `docs/RESEARCH.md` §1.1).
Revise os artefatos do plano: storyboard, narração, SRT, visuais,
música, ffmpeg, capítulos, publish pack e custo. O estilo é escolhido
com `--style` (4 presets em `config/styles.yaml` — ver
`specs/STYLES.md`); estilo desconhecido = erro.

## 3. Travar o estilo visual (V14 — novo)

Antes de gerar qualquer imagem do vídeo:

1. Gere **3–5 imagens de prévia** com o mesmo prompt de estilo:
   plano geral, personagem, ambiente, mapa e cena de ação.
2. Confira: mesma paleta, mesmo traço, mesmo personagem (roupa e
   cabelo iguais), nada de rosto fotorrealista de pessoa real.
3. Aprovou? Trave a frase de estilo e use a **mesma frase em todos
   os prompts** do vídeo. Não aprovou? Ajuste e repita — gerar o
   conjunto inteiro antes da aprovação é o erro mais caro.
4. Foto real primeiro quando existir (Wikimedia Commons, domínio
   público, com crédito); ilustração só onde não há foto, rotulada
   como ilustração.

## 4. Narração — ElevenLabs (produção real, com gasto)

> **Atenção — lacuna honesta do projeto (v0.1.1):** o CLI ainda não
> tem comando `narrate`; o estágio de narração gera o plano (chunks,
> caracteres, SRT estimado), mas não chama a API. O áudio real é
> produzido com o provedor em Python (trecho abaixo) ou direto no
> Dashboard da ElevenLabs, chunk a chunk, a partir de
> `out/<video>/narracao-plano.md`. Um comando `narrate` no CLI é o
> próximo passo natural do projeto (a registrar como melhoria futura,
> não como algo que já existe).

```bash
# 1 cena primeiro (teste de voz e de pronúncia)
python -m dark_video_generator.cli check-providers   # elevenlabs: disponível?
```

```python
# gerar-narracao.py — 1 cena por vez, com a chave do .env (nunca no código)
import os
from dark_video_generator.config import ElevenLabsConfig, load_env_file, load_providers_config
from dark_video_generator.providers.elevenlabs import ElevenLabsProvider

env = load_env_file(".env")
providers = load_providers_config("config/providers.yaml")
provider = ElevenLabsProvider(config=ElevenLabsConfig.from_env_and_yaml(env, providers))
texto_da_cena = open("out/<video>/narracao-plano.md", encoding="utf-8").read()  # copiar o chunk da cena
resultado = provider.synthesize(texto_da_cena, dry_run=False)
open("out/<video>/narracao_01.mp3", "wb").write(resultado["audio_bytes"])
```

1. Gere **1 cena** e ouça inteira: tom, ritmo, nomes próprios,
   números e datas. Ajuste `ELEVENLABS_STABILITY` (0,5 é o padrão;
   subir deixa mais monótono, baixar deixa mais expressivo) e, se o
   modelo for `eleven_v3`, lembre que só `stability` e `speed`
   funcionam — `similarity_boost`, `style` e `use_speaker_boost`
   são ignorados pelo v3 (ver `docs/RESEARCH.md` §1.3).
2. Escreva números e datas por extenso quando a leitura importar
   ("dois de julho de mil novecentos e noventa e sete").
3. Gere cena por cena (chunks de no máximo 2.500 caracteres, um
   chunk nunca mistura duas cenas) e salve como
   `out/<video>/narracao_XX.mp3`, na ordem das cenas.
4. **Re-temporização (obrigatória):** meça cada MP3 com ffprobe e
   ajuste a duração de cada cena pela duração real do áudio.
   O SRT e o ffmetadata do plano usam durações estimadas
   (~1.000 caracteres ≈ 1 min); o vídeo final usa durações medidas.
   Regenere SRT e ffmetadata a partir das durações medidas e
   re-conferir V07 (capítulos conferem com a narração).

**Custo de referência:** pack de exemplo, 4.528 caracteres →
US$ 0,36 no Multilingual v2. Um roteiro completo de ~10.000
caracteres fica perto de US$ 0,80 na mesma taxa — conferir a taxa
vigente antes de rodar.

## 5. Visuais — stills primeiro, Veo só se precisar

1. Para cada cena do storyboard, produza **1 imagem** (ilustração,
   mapa, linha do tempo, gráfico com fonte na tela, ou foto
   licenciada), na resolução 3840x2160 quando possível (o zoompan
   fica sem tremor). Salve como `out/<video>/cena_XX.png`.
2. **Animação por código (novo, v0.1.2):** cenas marcadas
   `code-animation` já saem com `animacao-cena-XX.html` no plano
   (HTML autocontido, offline — V16). Capture a animação em vídeo
   (gravação de tela do HTML) para usar na montagem. Padrões em
   `templates/code-animation.md`: contador, linha do tempo, mapa.
3. **Motion graphics por gatilho (novo, v0.1.2):** o storyboard
   marca até 2 gatilhos por cena — uma palavra da narração dispara
   um gráfico (ex.: "2 de julho" → destaque na linha do tempo).
   Banco de gatilhos em `templates/motion-graphics.md`.
4. **B-roll verificado (V15, novo):** antes de usar qualquer clipe,
   confira o que está na tela no timestamp dele, se combina com a
   narração e qual a fonte/licença — e registre a verificação. Clipe
   sem verificação não entra na montagem.
5. **Veo/Flow (opcional, 1–2 planos no máximo):** clipes de 4, 6 ou
   8 s por geração; um documentário de 12 min precisaria de ~90
   clipes — não faça isso. Use Veo só para abertura ou fecho.
   Atenção: Veo 3.1 Fast e Quality estavam para sair do Flow em
   05/12/2026 — conferir no Flow antes de planejar qualquer clipe
   (ver `docs/RESEARCH.md` §2.1).
6. Música: trilha original ou YouTube Audio Library. Nunca música
   com direitos.

## 6. Montagem — ffmpeg (plano + 2 passos finais)

```bash
cd ~/workspace/dark-video-generator
bash out/<video>/ffmpeg-plano.sh   # só após revisar tudo e --approve
```

O script gera um segmento por cena (still + narração, zoompan Ken
Burns, fade, título do capítulo na tela) e concatena na ordem.
Depois da montagem, **2 passos finais obrigatórios**:

1. **Loudness em duas passadas** (alvo YouTube -14 LUFS, pico -1 dBFS):
   ```bash
   ffmpeg -i video_final.mp4 -af "loudnorm=I=-14:TP=-1:LRA=11:print_format=json" -f null -
   # anote measured_I, measured_TP, measured_LRA, measured_thresh e offset da saída
   ffmpeg -i video_final.mp4 -af "loudnorm=I=-14:TP=-1:LRA=11:measured_I=<I>:measured_TP=<TP>:measured_LRA=<LRA>:measured_thresh=<TH>:offset=<OFF>:linear=true" -ar 48000 -c:v copy -c:a aac -b:a 192k video_final_loud.mp4
   ```
2. **Ducking da música** (se houver trilha): música a 15–20% do nível
   da narração, ou `sidechaincompress` (threshold 0,02–0,05, ratio 8,
   attack 5–20 ms, release 200–500 ms) antes do loudnorm.

Confira o MP4 final com `ffprobe` (1920x1080, 30 fps, H.264 + AAC,
`-movflags +faststart`) e **assista ao vídeo inteiro** antes de
subir (V09). **Pré-visualização final (novo, v0.1.2):** o script de
montagem termina assistindo à abertura (0–30 s) — confira se os
cortes acompanham a narração e só então considere a exportação 1080p
concluída.

## 7. Publicação — YouTube Studio (manual)

1. Use o `publish-pack.json` do plano: 3 títulos honestos, descrição
   (2 primeiras linhas = resumo), capítulos (primeiro 00:00, no
   mínimo 3, cada um com ao menos 10 s — escritos a partir do arquivo
   final, não do roteiro), bibliografia com tiers e divulgação de IA.
2. No upload do Studio: marcar **"Conteúdo alterado ou sintético"**
   (a divulgação é no Studio, não só no texto). Responder
   "Made for kids" (não, salvo vídeo infantil). Thumbnail
   personalizada 1280x720.
3. Subir o SRT como legenda e conferir os capítulos no player.
4. Finanças: manter o disclaimer educacional ("não é recomendação
   de investimento") na descrição e na narração final.

## 8. Depois de publicar

- Anotar no `history.json` do vídeo: voz usada, modelo ElevenLabs,
  custo real (fatura), taxa vigente conferida e o que deu errado.
- Não reutilizar o mesmo visual nem a mesma estrutura no próximo
  vídeo sem variar (Y01/Y02 do motor de roteiro; V05 aqui).
