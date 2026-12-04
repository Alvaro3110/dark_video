# HYPERFRAMES — HTML autocontido vira MP4

> v0.3.0 — 2026-12-04. Conceito 1 do estudo @hollyfield.ia (10 repositórios
> de edição de vídeo com o Claude): "HyperFrames — editar gravações ou
> criar vídeos inteiros em HTML e renderizar em MP4". Código em
> `stages/hyperframes.py`; script de captura em
> `src/dark_video_generator/scripts/hyperframes_capture.mjs`.

## 1. O que é

Renderizar uma animação em HTML **autocontida e offline** (V16) em
MP4: o Chromium headless captura um frame por instante (a `fps`
quadros por segundo) e o ffmpeg monta os frames em vídeo. É o caminho
para animar por código sem depender de gerador de vídeo por IA: o
HTML é o storyboard executável.

## 2. Captura (o que existe de fato nesta VM)

- **Navegador:** `chromium_headless_shell` em `~/.cache/ms-playwright/`
  (instalado pela validação do Museu Isabela, 2026-12-04).
- **Driver:** `playwright-core` (Node) em
  `~/workspace/museu-isabela/validacao/node_modules/playwright-core`
  — o `node` do sistema o carrega por caminho absoluto; não há
  `playwright` Python instalado e nenhum download acontece em runtime.
- **Como funciona:** o estágio escreve o HTML num diretório temporário,
  chama `node hyperframes_capture.mjs --html <arquivo> --frames-dir
  <dir> --duration <s> --fps <n> --width <px> --height <px>`; o script
  abre o HTML por `file://`, define `window.HF_TIME = t` antes de
  cada captura e salva `frame-0001.png` etc. O estágio então roda
  `ffmpeg -framerate <fps> -i frame-%04d.png -c:v libx264` para montar
  o MP4. Sem áudio (o HTML é visual; áudio entra na montagem normal).
  O Chromium roda com `--allow-file-access-from-files` para que o
  template Three.js (`templates/threejs-scene.html`) consiga importar
  o build vendado (`templates/vendor/three.module.min.js`) por
  `file://` — sem isso, imports ES por `file://` são bloqueados.
- **Tempo no HTML:** a animação deve ler `window.HF_TIME` (segundos)
  quando definido e renderizar o frame daquele instante
  (`renderFrame(t)`); sem ele, usa o relógio normal
  (`performance.now()`). O template `templates/threejs-scene.html`
  já segue esse contrato.
- **Sem o navegador ou o driver:** `render_html_to_mp4` levanta
  `RuntimeError` com o caminho exato do que falta (nada é fingido:
  sem Chromium, não há MP4).

## 3. Regras

- **V16 antes de tudo:** o HTML passa por `is_self_contained()` de
  `code_visuals.py` — qualquer URL externa, `<script src>`, `<link>`,
  `<img>`, `url(` ou `@import` reprova a captura (erro, saída 1).
  Exceção documentada: a constante de namespace XML
  `http://www.w3.org/1999/xhtml` dentro do Three.js vendado foi
  reescrita como concatenação (ver `templates/threejs-scene.html`) —
  o valor em runtime é idêntico; o check não acusa falso positivo.
- **Determinismo:** a mesma duração/fps/resolução produz os mesmos
  instantes de captura (`t = i / fps`); a animação não pode depender
  de aleatoriedade sem seed (o template usa seed fixa).
- **Limites:** duração máx. 120 s, fps 1–30, resolução máx. 1920x1080
  (captura de frames é CPU; acima disso, o humano aprova explicitamente
  no plano antes de rodar).
- **Custo:** US$ 0,00 — tudo local (Chromium + ffmpeg).

## 4. Saída

- `hyperframes-plan.md` + `hyperframes-plan.json` (dry-run: o que seria
  capturado — duração, fps, frames, resolução — sem capturar nada).
- Com `render_html_to_mp4()`: `<out>/hyperframes.mp4` (+ `frames/` com os
  PNGs da captura quando `frames_dir` é informado, úteis para auditar
  um instante) e o relatório devolvido pela função (duração medida por
  ffprobe).

## 5. Uso (sem subcomando próprio em v0.3.0)

O estágio é chamado diretamente em Python (`render_html_to_mp4()`).
O smoke end-to-end (`tests/test_hyperframes.py` +
`tests/test_smoke_v03.py`) cobre a captura real com o Chromium desta VM.
