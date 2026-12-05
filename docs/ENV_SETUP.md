# ENV_SETUP — do `.env` ao MP4 final (v0.5.0)

> Guia rápido e definitivo para configurar credenciais e produzir o vídeo
> completo de ponta a ponta sem mexer no código. Nenhuma chave real vive no
> repositório — apenas no arquivo local `.env` (ignorado pelo Git, V02).

## Passo 1 — Criar e preencher o `.env`

Na raiz do projeto, copie o modelo oficial:

```bash
cp .env.example .env
```

Abra `.env` e preencha com suas chaves reais (os valores do `.env.example` são
placeholders — `is_placeholder()` os trata como ausentes):

```dotenv
ELEVENLABS_API_KEY=SUA_CHAVE_ELEVENLABS_AQUI
ELEVENLABS_VOICE_ID=SUA_VOICE_ID_AQUI
GOOGLE_API_KEY=SUA_CHAVE_GOOGLE_AQUI
```

### Variáveis e onde obter

| Variável | Obrigatória para | Onde obter / observações |
|---|---|---|
| `ELEVENLABS_API_KEY` | Narração principal (ElevenLabs) | **ElevenLabs Dashboard > API Keys**. Copie ao criar; nunca compartilhe no código, nos docs ou no chat (V02). |
| `ELEVENLABS_VOICE_ID` | Narração principal (ElevenLabs) | **ElevenLabs Dashboard > Voices** (Voice Library ou vozes próprias). Regra **V04**: escolha **uma só voz de narrador por canal** e nunca clone voz sem direitos. |
| `GOOGLE_API_KEY` | Visuais reais (**Imagen 3** / **Veo 2**) e **Google Cloud TTS** (fallback) | **Google AI Studio** ou **Google Cloud Console** (API key com acesso às APIs Gemini Generative Language e Cloud Text-to-Speech). |
| `GOOGLE_TTS_VOICE` | Opcional (Google TTS) | Voz pt-BR padrão: `pt-BR-Neural2-B`. |
| `GOOGLE_IMAGEN_MODEL` | Opcional (Imagen) | Modelo padrão: `imagen-3.0-generate-002`. |
| `GOOGLE_VEO_MODEL` | Opcional (Veo) | Modelo padrão: `veo-2.0-generate-001` (clipes de 1–8 s, V13). |
| `ELEVENLABS_MODEL_ID` | Opcional (ElevenLabs) | Padrão `eleven_multilingual_v2` (alternativas em `config/providers.yaml`). |
| `ELEVENLABS_SPEED` | Opcional (ElevenLabs v3) | Padrão `1.0`; enviado apenas quando `ELEVENLABS_MODEL_ID` é `eleven_v3` (`v3` ignora `similarity_boost`, `style` e `use_speaker_boost`). |
| `PIPER_VOICE_MODEL` | Opcional (TTS local gratuito) | Caminho absoluto para um modelo `.onnx` (ex.: `pt_BR-faber-medium.onnx` — ver `docs/PROVIDERS-LOCAIS.md`). |
| `DARK_ENGINE_ROOT` | Opcional (motor externo de roteiro) | Caminho para `dark-script-engine`; sem ele, o painel web usa o motor embutido de fallback (`specs/BRIEF_FALLBACK.md`). |

## Passo 2 — Validar o ambiente (`doctor`)

Antes de gastar qualquer crédito de API, rode o diagnóstico:

```bash
python -m dark_video_generator.cli doctor
```

O `doctor` inspeciona `.env`, variáveis de ambiente, provedores disponíveis,
ferramentas externas (`ffmpeg`, `ffprobe`, `pdftoppm`, `node`, `playwright_core`,
`chromium`, `faster_whisper`), pacotes Python e disponibilidade do motor de
roteiro — **sem nunca exibir o valor de nenhuma chave (V02)**.

Para bloquear em scripts/CI se faltar algum requisito de produção completa:

```bash
python -m dark_video_generator.cli doctor --strict
# Opcional: saída estruturada em JSON
python -m dark_video_generator.cli doctor --json
```

Saída esperada para produção completa: `Narração: PRONTO`, `Visuais: PRONTO`,
`Renderização (ffmpeg + ffprobe): PRONTO` e `Produção completa: PRONTO`.

## Passo 3 — Fluxo completo (CLI ou Painel Web)

### Opção A — CLI (`produce` em 1 comando)

1. **Dry-run honesto (padrão — não chama APIs nem produz mídia):**

```bash
python -m dark_video_generator.cli produce \
  --pack examples/prompt-pack-exemplo.json \
  --out out/meu-video
```

2. **Prévia visual V14 (até 3 imagens para travar paleta, traço e personagem):**

```bash
python -m dark_video_generator.cli produce \
  --pack examples/prompt-pack-exemplo.json \
  --out out/meu-video \
  --preview-only \
  --approve
```

3. **Produção ponta a ponta até `final/video_final.mp4`:**

```bash
python -m dark_video_generator.cli produce \
  --pack examples/prompt-pack-exemplo.json \
  --out out/meu-video \
  --approve \
  --approve-motion-map
```

Flags úteis do `produce`:
- `--provider auto|elevenlabs|google-tts|piper` (padrão `auto`: tenta ElevenLabs → Google TTS → Piper).
- `--max-video-clips 0..2` e `--character-ref <retrato.png>` (V13 e V19).
- `--music <trilha.mp3>` (trilha original/licenciada com ducking automático antes do `-14 LUFS`, V08).
- `--with-shorts` (corta Shorts verticais 9:16 em `shorts/` ao final da produção).
- `--force` (refaz áudios e visuais já existentes; sem `--force`, a execução é retomável por cena).

Também é possível rodar a etapa visual isoladamente com `generate-visuals`:

```bash
python -m dark_video_generator.cli generate-visuals \
  --pack examples/prompt-pack-exemplo.json \
  --out out/meu-video/assets \
  --preview-only \
  --approve
```

### Opção B — Painel web local

```bash
python -m dark_video_generator.serve
```

1. Abra `http://127.0.0.1:8000` e confira o card **Prontidão do ambiente (.env)** no **Dashboard**.
2. Na aba **Roteiro**, crie e aprove (`Y10`) o roteiro (usa o `dark-script-engine` externo se montado ou o fallback embutido automaticamente).
3. Na aba **Vídeo**, escolha o pack, estilo e provedor:
   - Clique em **Planejar (dry-run)** para conferir storyboard, capítulos e estimativa de custo.
   - Marque **Li o plano e aprovo a execução real (V09)** e **Só prévia 3 cenas (V14)** para validar o estilo antes do vídeo completo.
   - Use **Narrar (áudio)** para testar/sintetizar apenas a narração cena a cena ou **Produzir vídeo (MP4)** (com **Aprovar motion map (V09)** marcado) para produzir e assistir ao `video_final.mp4` direto no navegador e na **Biblioteca**.

## Custos (V10 / V17) e Segurança (V02)

- **Estimativa antes de produzir (V10):** rode `cost-estimate --pack <pack.json>` ou `produce` em dry-run antes de usar `--approve`. As taxas ElevenLabs ficam em `config/providers.yaml` e `config/costs.yaml` (conferir `elevenlabs.io/pricing` antes de rodar).
- **Orçamento (V17):** `budget_usd` em `config/costs.yaml` (padrão `US$ 5,00`) avalia gastos acima do limite; o ledger `out/cost-ledger.jsonl` registra execuções reais e dry-run separadamente (dry-run nunca soma como gasto real).
- **Imagen / Veo:** seguem sem preço fixo verificado no projeto (`price_unverified: true`, `total_usd: 0.0` no ledger — confira os limites e cobranças no Google Cloud antes de executar `--approve`).
- **Segurança (V02):** `.env` é local e nunca deve ser versionado. O painel web bloqueia acesso a `.env` e arquivos ocultos em `/files/` (HTTP 403) e o `doctor` nunca exibe chaves.
