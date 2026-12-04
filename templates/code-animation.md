# Animação por código — 3 padrões reutilizáveis

> Template (v0.1.2) da lição do vídeo "Building Real-Time Animation
> with Gemini 4 Argon" (Google Antigravity): animação criada por
> código, sem nenhum asset de mídia externo. Código em
> `stages/code_visuals.py`. Regra (V16): o HTML precisa ser
> autocontido e rodar offline — sem URL externa, sem `<script src>`,
> sem `<link>`, sem `<img>`.

## Os 3 padrões

### 1. number-counter — contador de número

Um número que sobe de um valor inicial até o final, com rótulo.
Use para: valor de moeda, reservas, dívida, ano.

```python
build_code_animation("number-counter", "Valor do baht", {
    "label": "baht por dólar", "start": 25, "end": 56, "suffix": "",
})
```

### 2. timeline-sweep — varredura de linha do tempo

Uma linha com uma varredura animada e os eventos marcados.
Use para: datas de uma crise, sequência de uma batalha cambial.

```python
build_code_animation("timeline-sweep", "A crise de 1997", {
    "events": [
        {"year": "1997", "label": "Tailândia abandona o câmbio fixo"},
        {"year": "1997", "label": "Contágio na Ásia"},
    ],
})
```

### 3. map-highlight — destaque em mapa (SVG simplificado)

Um retângulo de mapa estilizado com um ponto pulsante na região.
Use para: país/região do episódio. É um mapa esquemático, não um
mapa geográfico preciso — nunca apresente como mapa real.

```python
build_code_animation("map-highlight", "Tailândia", {"region": "Tailândia"})
```

## Regras

- **1 animação por código por cena, no máximo** — o resto da cena
  continua sendo still + Ken Burns (V13).
- O arquivo sai como `animacao-cena-XX.html` no `out/` do plano;
  para usar na montagem, capture a animação em vídeo (gravação de
  tela do HTML) ou renderize os frames — o plano não executa isso.
- Nunca coloque número sem fonte: o contador mostra o número que a
  narração cita, com a fonte na tela junto (Y14).
