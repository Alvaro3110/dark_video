# UI — Painel web (v0.5.0)

> Uma tela com 6 páginas, local, sem framework pesado: `web/` (HTML +
> JS + CSS) e `src/dark_video_generator/serve.py` (stdlib `http.server`).
> O painel **não reescreve o motor**: chama o pipeline, os novos estágios
> v0.5.0 (`doctor`, `brief_builder`, `narrate`, `produce`) e, quando
> disponível, o CLI do `dark-script-engine` por subprocesso.

## 1. Como abrir

```bash
cd dark-video-generator
python -m dark_video_generator.serve        # abre http://127.0.0.1:8000 no navegador
python -m dark_video_generator.serve --port 8000 --no-open   # sem abrir o navegador
```

Só local (`127.0.0.1`). Sem chaves no código (lê apenas o `.env` local).
Dry-run por padrão — nada é gasto nem renderizado de verdade sem aprovação
explícita.

## 2. Mapa de páginas

| Página | O que faz | Equivalente CLI |
|---|---|---|
| **Dashboard** | Visão geral: custo real do mês, estimado em dry-run, nº de vídeos/planos, orçamento (V17), vídeos recentes, bloqueados, próximos passos, atalhos e **card "Prontidão do ambiente (.env)"** (`GET /api/env-status`, com botão **Verificar ambiente**) | `cost-report`, `audit`, `doctor` |
| **Roteiro** | Editor do brief (nicho, tema, tese, insights, público, duração, tipo, estrutura) + checkbox de aprovação (Y10) → usa `dark-script-engine` se montado ou **fallback embutido** (`stages/brief_builder.py`, `specs/BRIEF_FALLBACK.md`), exibe compliance `Y01`–`Y16` por item, contagem de palavras, capítulos e artefatos | `dark-engine generate` ou `brief_builder` |
| **Vídeo** | Escolhe prompt pack (`find_packs()` inclui `prompt-pack.json`, `prompt-pack-exemplo.json`, `prova-shorts-pack.json`, `prompt-pack-retimado.json`), estilo e **provedor de narração** (`auto`, `elevenlabs`, `google-tts`, `piper`); checkboxes **Aprovar execução real (V09)**, **Aprovar motion map (V09)** (`video-approve-motion`) e **Só prévia 3 cenas (V14)** (`video-preview-only`); ações **Planejar (dry-run)**, **Auditar pack**, **Gerar (execução real)**, **Narrar (áudio)** (`video-narrate-btn`) e **Produzir vídeo (MP4)** (`video-produce-btn`), com player `<audio>`/`<video>` embutido, download e alerta claro de variáveis faltantes no `.env` | `plan`, `audit`, `generate --approve`, `narrate`, `produce` |
| **Slides** | Upload de `.pptx` ou deck de exemplo + aspecto (16:9/9:16) → plano slide→vídeo, prévia dos slides, custo estimado, legendas | `slides --deck … --out …` |
| **Custos** | Totais por vídeo e por provedor, gasto real vs. estimado em dry-run, orçamento (V17), gráfico simples (barras CSS), últimas execuções, relatório em Markdown; alterna US$/R$ | `cost-report [--currency USD\|BRL]` |
| **Biblioteca** | Projetos/vídeos em `out/` e subdiretórios relevantes de `out/ui/` (com `video_final.mp4` ou `prompt-pack.json`, exibidos como `ui/<nome>`), distinguindo `"plano (dry-run)"`, `"roteiro (pack)"` e `"vídeo (mp4)"`, com players inline `<video controls>` (`.mp4`) e `<audio controls>` (`.mp3`/`.wav`) e download direto | — (navegação de arquivos + `/files/`) |

## 3. Navegação

**Computador (≥ 900 px):** navegação lateral fixa à esquerda, conteúdo
largo. Dashboard com cards lado a lado (3 colunas); Roteiro com editor
à esquerda e resultado/compliance à direita; storyboard em grade de
2–3 colunas por cena.

**Celular (< 900 px):** topo com botão de menu (☰) que abre a navegação
em gaveta; as mesmas páginas empilham em uma coluna, sem cortar texto;
botões ocupam a largura total (mín. 48 px de altura) e toda ação mostra
feedback na hora (carregando / ok / erro com o motivo).

## 4. Regras de honestidade na tela

- Todo botão mostra feedback: "Carregando…", resultado, ou erro.
- "Planejar", **Narrar** sem aprovação e **Produzir vídeo (MP4)** sem
  aprovação executam em dry-run e informam que nenhum áudio, imagem ou
  vídeo foi produzido.
- **Narrar (áudio)** e **Produzir vídeo (MP4)** com aprovação exigem as
  chaves aplicáveis no `.env` (e motion map aprovado em `produce` fora do
  modo prévia V14): quando faltam, a API devolve HTTP 400 honesto com
  `missing_env_vars` / `missing_for_full_production` e orientação para
  `cp .env.example .env`.
- O card **Prontidão do ambiente (.env)** nunca exibe valores de chaves
  (V02); na Vercel (`mode: "vercel"`), indica explicitamente que a execução
  real é local (`EXECUCAO_LOCAL_NECESSARIA`).
- Custo estimado aparece **antes** de executar; acima do orçamento (V17),
  a execução real exige aprovação e avisa.
- Sem aprovação humana (Y10), o roteiro volta com os 16 itens `Y01`–`Y16`
  e a nota de bloqueio — nenhum arquivo é exportado em `out/ui/roteiro-*`.
- A tela nunca mostra número sem fonte: custos vêm do ledger, packs da
  lista real de arquivos, biblioteca de `out/`.

## 5. API do painel (para depuração)

| Rota | Método | O que faz |
|---|---|---|
| `/health` | GET | `{"status": "ok", "version": "0.5.0", "dry_run_default": true}` — sem chave |
| `/api/env-status` | GET | Diagnóstico `check_environment()` sem segredos (`mode: "local"` no servidor local; `mode: "vercel"` com `EXECUCAO_LOCAL_NECESSARIA` na Vercel) |
| `/api/dashboard` | GET | Agregado do Dashboard (custos, biblioteca, bloqueados, próximos passos) |
| `/api/packs` | GET | Prompt packs em `examples/` e `out/` (`prompt-pack.json`, `prompt-pack-exemplo.json`, `prova-shorts-pack.json`, `prompt-pack-retimado.json`) |
| `/api/decks` | GET | Decks `.pptx` de exemplo |
| `/api/brief` | POST | Gera roteiro via `dark-script-engine` ou fallback embutido `build_brief_pack` (`specs/BRIEF_FALLBACK.md`); na Vercel responde `501` |
| `/api/plan` | POST | Planeja vídeo em dry-run |
| `/api/generate` | POST | Pipeline legado com confirmação (exige `approve: true`); na Vercel responde `501` |
| `/api/narrate` | POST | Planeja (`approve: false`) ou sintetiza narração cena a cena (`approve: true`) em `out/ui/narracao-<slug>/` com `audio_url`; `400` sem provedor no `.env`; `501` na Vercel |
| `/api/produce` | POST | Orquestra `run_production` em `out/ui/producao-<slug>/` (dry-run, bloqueio `400` sem motion map aprovado, prévia V14 de 3 cenas, ou render completo retornando `video_url`); `501` na Vercel |
| `/api/audit` | POST | Auditoria V01–V17 do pack |
| `/api/slides` | POST | Deck (upload multipart ou caminho) → plano; na Vercel responde `501` |
| `/api/costs?currency=` | GET | Resumo do ledger + relatório |
| `/api/library` | GET | Projetos em `out/` e `out/ui/` relevantes (`video_final.mp4` ou `prompt-pack.json`) |
| `/files/<caminho>` | GET | Serve arquivos com MIME type explícito (`.mp4`, `.mp3`, `.wav`, `.png`, `.jpg`, `.json`, `.md`, `.srt`, `.txt`, `.sh`, `.ffmetadata`), suporte a `Range` (`206 Partial Content`) e bloqueio `403` para `.env`/ocultos (V02) |

## 6. Limites (o que segue apenas via CLI / manual)

- **Upload no YouTube:** manual — o painel não publica nada.
- **Chaves de API:** ficam exclusivamente no `.env` local (ou variáveis de
  ambiente); o painel não possui formulário para digitar nem salvar chaves.
- **Deck PDF e pasta de imagens:** o painel aceita upload de `.pptx`; PDF e
  pasta de imagens seguem pelo CLI (`slides --deck …`).
- **Opções avançadas do `produce` / edição:** `--max-video-clips 1..2`,
  `--character-ref`, `--music`, `--with-shorts`, `retime`, `word-srt` e
  `transcribe` seguem completos no CLI.
- **Edição de brief com tabela de dados (Analytics):** a tabela de dados do
  motor externo ainda é via YAML no CLI — a tela edita o brief básico (nicho,
  tema, tese, insights, duração, tipo, estrutura).

## 7. Design (nota do reel de referência)

Referência de técnica (estrutura, não cópia de texto): reel de
Maximiliano Carrau (@maxcarrau.ia, 2026-09-21) — Claude monta site com
cara profissional quando recebe as ferramentas certas de design: skills
de design do Emil Kowalski, a skill "impeccable" (tipografia,
espaçamento, animação), a skill "taste" (fugir da cara genérica de IA)
e o MCP do Figma com o Playwright (desenhar, construir, testar, tirar
print). Honestidade: **nenhuma dessas skills/MCPs estava disponível
neste ambiente** (busca de skills não encontrou "impeccable"/"taste",
não há Playwright nem Figma MCP aqui). Os princípios foram aplicados
**manualmente**: paleta sóbria dark (quase-preto `#0c0d10`, texto papel
quente, um só acento âmbar `#e2a63d`, verde ok, vermelho bloqueado),
nada de gradiente roxo genérico; hierarquia tipográfica clara (kicker
em maiúsculas com tracking, título grande e justo, números tabulares);
espaçamento generoso e consistente (base 8 px, seções de 32–48 px);
cada página com hierarquia própria (Dashboard: faixa de estatísticas +
painéis; Roteiro: editor + trilho de compliance; Vídeo: cards de
resumo + abas + grade de cenas; Slides: faixa de filme; Custos: número
hero + barras; Biblioteca: linhas de arquivo); micro-interações (hover,
indicador de item ativo, foco visível) e estados claros (ok/aviso/
bloqueado sempre com cor **e** texto, nunca só cor).

**Teste visual (2026-12-04):** prints gerados com Chromium headless
do Playwright (o Chromium Hatch em `/opt/meta-chromium/chrome` não
inicia fora do navegador do usuário: exige "Hatch WebGL domain
policy"), 1280×900 e 390×844, nas 6 páginas + abas do Vídeo
(Storyboard/Legendas/Publicação) + dialog de confirmação + menu do
celular. Conferido: legibilidade, overflow horizontal (nenhum), botões
e estados. Corrigido após o teste: rótulo do gasto real no Dashboard
("Gasto real no mês", mês na ajuda), cards de Custos em 2 colunas no
desktop (sem buraco na grade), botão de upload de arquivo com o tema.
O rótulo "Estimado em dry-run" quebra em duas linhas no celular
(390 px) — aceitável, legível. Prints em `/tmp/shots/` (não entram no
repo).

## 8. Componentes shadcn (MCP/registry)

O MCP do shadcn (`https://ui.shadcn.com/docs/mcp`) **rodou de fato
neste ambiente** via sonda stdio (`npx -y shadcn@latest mcp`:
initialize ok, servidor `shadcn` v1.0.0, ferramentas
`get_project_registries`, `list_items_in_registries`,
`search_items_in_registries`, `view_items_in_registries`,
`get_item_examples_from_registries`, `get_add_command_for_items`,
`get_audit_checklist`) e via CLI (`npx shadcn@latest view
@shadcn/<componente>`, registry `new-york-v4`). Caveat: a ferramenta
`list_items_in_registries` disse "No registries are configured" mesmo
com o registry padrão; `view_items_in_registries` devolve só metadados,
não o código. As fontes reais vieram do CLI `view` (button, card,
badge, input, table, tabs, dialog, sidebar).

**Adaptação honesta:** a stack é HTML + CSS + JS puros (sem
React/Tailwind), então os componentes foram **adaptados**, não
instalados como `.tsx`: `web/styles.css` implementa a anatomia
`data-slot` + variantes/estados de cada um; `web/index.html` e
`web/app.js` usam os slots no markup. O mapa componente → uso está em
`web/components/ui/README.md` (os aliases de `components.json`
apontam para lá).

| Componente | Uso no painel |
|---|---|
| `button` | Todos os botões; variantes `default` (âmbar), `outline`, `secondary`, `destructive`; tamanhos `default`/`sm` |
| `card` | Cenas do storyboard, painéis, resumos |
| `badge` | APROVADO/BLOQUEADO (Roteiro), tipo de item da Biblioteca |
| `input` | Campos do brief, selects, textarea, upload de deck |
| `table` | Últimas execuções e totais por vídeo/provedor (Custos) |
| `tabs` | Resultado do Vídeo: Storyboard / Capítulos / Legendas / Publicação |
| `dialog` | Confirmação da execução real (Vídeo), com custo estimado e orçamento |
| `sidebar` | Navegação lateral (desktop) / gaveta (celular), `data-active` |

Desvios intencionais: botões com altura mínima 48 px (alvo de toque)
em vez de h-9/h-10; tabs e dialog sem Radix (JS puro / `<dialog>`
nativo, mesmos `data-slot` e `data-state`).

**Configurar o MCP** (para usar os componentes por linguagem natural
em outro agente/IDE — não é preciso para rodar o painel):

```json
// .mcp.json (Claude Code / Antigravity)
{"mcpServers": {"shadcn": {"command": "npx", "args": ["shadcn@latest", "mcp"]}}}

// .vscode/mcp.json (VS Code — "servers", não "mcpServers")
{"servers": {"shadcn": {"command": "npx", "args": ["shadcn@latest", "mcp"]}}}
```

Codex (`~/.codex/config.toml`): `[mcp_servers.shadcn]` com
`command = "npx"`, `args = ["shadcn@latest", "mcp"]`. Registries em
`components.json` (o registry padrão shadcn/ui não precisa de config;
`components.json` já existe na raiz, `style: new-york`, `tsx: false`).

**Como rodar a UI:** §1 acima (`python -m dark_video_generator.serve`).
