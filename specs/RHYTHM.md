# RHYTHM — mapa de ritmo: copiar o ritmo de cortes de um vídeo de referência

> v0.3.0 — 2026-12-04. Conceito 10 do estudo @hollyfield.ia (10 repositórios
> de edição de vídeo com o Claude): "MotionClone — copiar os movimentos
> de um vídeo de referência para novos clipes gerados por IA". Aqui, o
> que se copia é o **ritmo de cortes** (não o movimento, não o conteúdo):
> os timestamps de corte do vídeo de referência viram o mapa de cortes
> da montagem. Código em `stages/rhythm.py`.

## 1. O que é

Extrair o ritmo de edição de um vídeo de referência — onde ele corta —
e aplicar o mesmo ritmo (proporcionalmente) a uma montagem nova. É
uma ferramenta de ritmo, não de cópia de conteúdo: o vídeo de
referência precisa ser do próprio canal ou licenciado (V03), e o que
sai dele são só números (timestamps), nunca frames, áudio ou texto.

## 2. Detecção de cortes

- `ffmpeg` com filtro `select='gt(scene,THRESHOLD)'` + `showinfo`
  (`detect_scenes()`). Threshold padrão 0,4 (0–1; maior = só cortes
  bruscos). Cada cena detectada vira um ponto de corte em segundos.
- O primeiro frame (t=0) sempre é um ponto de corte; a duração total
  do vídeo é o ponto final.
- Saída: `RhythmMap {source, duration_sec, threshold, cuts: [0.0, ...]}`.

## 3. Aplicação do ritmo

- `apply_rhythm(map, target_duration_sec)`: escala cada intervalo
  entre cortes proporcionalmente para a duração-alvo
  (`novo = velho * alvo / fonte`). Os intervalos relativos são
  preservados: um vídeo com cortes rápidos no começo e lentos no fim
  continua com cortes rápidos no começo e lentos no fim.
- Intervalos menores que 0,4 s após a escala são fundidos com o
  vizinho (corte a cada 0,4 s é o mínimo legível num Shorts).
- Saída: `rhythm-plan.md` + `rhythm-plan.json` com os cortes
  originais, os escalados e a duração-alvo.

## 4. Regras

- **Só números saem da referência:** nenhum frame, áudio ou texto do
  vídeo de referência é reutilizado (V03). O mapa guarda o caminho
  da referência e a licença declarada pelo humano.
- O vídeo de referência é **local** (arquivo no disco). Nada é baixado:
  YT-DLP está bloqueado nesta VM (ver `docs/VIDEO_SKILLS.md`).
- Threshold fora de (0, 1] ou duração-alvo ≤ 0 é erro de uso (saída 2).
- O mapa de ritmo alimenta a montagem (`assembly.py` / `muse-render`)
  como sugestão de cortes — o humano aprova antes de renderizar (V09).

## 5. CLI (via estágio; sem subcomando próprio em v0.3.0)

Uso em Python (`detect_scenes`, `apply_rhythm`) e coberto pelo smoke
end-to-end (`tests/test_smoke_v03.py`): detectar os cortes de um vídeo
sintético e aplicar o ritmo a um Shorts de teste.
