# Design — canal Isabela (exemplo)

> Manual estético do canal (v0.2.0, ver `specs/STYLES.md` § design.md).
> Gerado a partir das referências do canal: fotos do passeio a cavalo,
> vídeos cartoon v1/v2 e o Museu Isabela. Lido em toda execução, acima
> dos presets de `config/styles.yaml`. Para usar: copiar para
> `design.md` na pasta do canal e passar `--design design.md` ao
> `plan`, `generate` ou `render-manifest`.

## Fontes

- titulo: DejaVu Sans Bold (títulos e capítulos; legível em 9:16 no celular)
- corpo: DejaVu Sans (legendas e texto na tela)
- tamanho_legenda: grande, com fundo semi-transparente (legibilidade sobre foto de campo)

## Cores

- fundo: verde de campo (#3E6B2F)
- madeira: marrom quente (#8A5A2B)
- destaque: âmbar (#E8A33D)
- texto: branco quente (#FFF6E8)
- sombra: preto a 50% (caixa de texto sobre imagem)

## Ritmo

- ritmo: calmo, ~140 palavras/min (história contada, não aula)
- cenas: uma cena por momento do passeio (chegada, montando, rédeas, cabritinho, baias, despedida)
- transicoes: fade suave; nunca corte seco no meio de uma frase

## Referências

- Fotos originais do passeio a cavalo (sítio, luz natural, cores quentes)
- Vídeo cartoon v2: Isabela estilizada, traço consistente, cabritinho só na cena 4
- Museu Isabela: 6 salas, comparação foto × vídeo por sala

## Prompt de imagem

- prefixo: Ilustração cartoon calorosa de sítio brasileiro, cores quentes de verde, madeira e âmbar, luz de fim de tarde, traço consistente com o vídeo anterior do canal, sem texto na imagem.

## Regras

- O cabritinho só aparece na cena 4, nunca antes.
- Isabela sempre com o mesmo traço cartoon e a mesma roupa em todo o vídeo.
- Legenda sempre sincronizada com a cena (nunca texto de uma cena sobre a imagem de outra).
- Cores quentes de sítio em todas as cenas; nada de paleta fria ou neon.
