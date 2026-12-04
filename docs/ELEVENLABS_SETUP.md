# ELEVENLABS_SETUP — passo a passo

> Detalhe da API e chunking em `specs/ELEVENLABS.md`; custos em `docs/COSTS.md`.

## 1. Criar a chave

1. Entre em https://elevenlabs.io e abra o Dashboard.
2. Vá em **API Keys** (ou **Settings > API Keys**) e crie uma chave.
3. Copie a chave **uma vez** — ela não aparece de novo.

## 2. Guardar a chave (nunca no código, nos docs ou no chat)

```bash
cp .env.example .env
# edite .env e preencha ELEVENLABS_API_KEY com a chave real
```

Alternativa: guarde no **Secure Vault** do Muse e injete como variável de
ambiente na hora de rodar. `.env` nunca é versionado (ver `.gitignore`).
**Nunca compartilhe a chave no chat** — se ela vazar, revogue no Dashboard
e crie outra.

## 3. Escolher UMA voz de narrador para o canal (V04)

1. No Dashboard, abra **Voices** (Voice Library ou vozes criadas por você).
2. Escolha uma voz em pt-BR, consistente com o tom do canal, e copie o `voice_id`.
3. Preencha `ELEVENLABS_VOICE_ID` no `.env` e registre a escolha em
   `templates/narracao-elevenlabs.md`. Não troque a voz no meio de uma série
   sem registrar o motivo.
4. **Nunca** use voz clonada de celebridade ou de pessoa real sem direitos (V04/V11).

## 4. Testar com 1 cena (antes de qualquer produção real)

```bash
python -m dark_video_generator.cli check-providers
python -m dark_video_generator.cli cost-estimate --pack examples/prompt-pack-exemplo.json
python -m dark_video_generator.cli plan --pack examples/prompt-pack-exemplo.json --out out/
```

Confira `out/narracao-plano.md` (chunks, caracteres, duração estimada) e
`out/custo.json`. Só então rode `generate --approve`.

## 5. Se algo falhar

- `401`: chave inválida ou revogada — confira o `.env` e crie outra chave.
- `422`: texto inválido para o modelo — confira o chunk (máx. 2.500 caracteres).
- `429`: limite de taxa — aguarde e tente de novo; não faça retry em loop.
- Sem chave: o pipeline segue em dry-run (plano apenas) — comportamento esperado.
