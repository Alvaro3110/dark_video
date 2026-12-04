# Componentes UI — adaptação shadcn (v0.1.3)

> Os componentes shadcn/ui (registry new-york-v4) foram buscados via
> servidor MCP do shadcn (`npx shadcn@latest mcp`) e via CLI
> (`npx shadcn@latest view @shadcn/<componente>`), em 2026-12-04.
> A stack real é HTML + CSS + JS puros (sem React/Tailwind), então
> cada componente vive ADAPTADO em `web/styles.css` (anatomia
> `data-slot`, variantes e estados) e no markup de `web/index.html` /
> `web/app.js`. Não há arquivos `.tsx` aqui — de propósito.
> Detalhe e honestidade do processo em `specs/UI.md` §8.

| Componente shadcn | Onde foi adaptado | Uso no painel |
|---|---|---|
| `button` | `styles.css` `[data-slot="button"]` | Todos os botões; variantes `default` (âmbar), `outline`, `secondary`, `destructive`; tamanhos `default`/`sm`/`lg` |
| `card` | `styles.css` `[data-slot="card"]` + partes | Cenas do storyboard, painéis, resumos; `card-header`/`card-title`/`card-description`/`card-content`/`card-footer` |
| `badge` | `styles.css` `[data-slot="badge"]` | Selos APROVADO/BLOQUEADO (Roteiro), tipo de item da Biblioteca (plano/vídeo) |
| `input` | `styles.css` `[data-slot="input"]` | Todos os campos do brief, selects, textarea, upload de deck |
| `table` | `styles.css` `[data-slot="table*"]` | Últimas execuções e totais por vídeo/provedor (Custos) |
| `tabs` | `styles.css` `[data-slot="tabs*"]` + JS em `app.js` | Resultado do Vídeo: Storyboard / Capítulos / Legendas / Publicação |
| `dialog` | `styles.css` `dialog[data-slot="dialog-content"]` + `<dialog>` nativo | Confirmação da execução real (Vídeo), com custo estimado e orçamento |
| `sidebar` | `styles.css` `[data-slot="sidebar*"]` | Navegação lateral (desktop) / gaveta (celular); `sidebar-menu-button` com `data-active` |

Desvios intencionais (vs. o registry React/Tailwind):
- Botões com altura mínima 48 px (alvo de toque) em vez de h-9 (36 px) / h-10 (40 px).
- Tabs e dialog sem Radix: comportamento em JS puro / `<dialog>` nativo, com os mesmos `data-slot` e `data-state`.
- Tokens semânticos shadcn (`--background`, `--primary`, `--muted`, `--border`, `--ring`…) com a paleta sóbria do projeto (quase-preto, papel quente, âmbar).
