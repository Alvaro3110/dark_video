# COSTS — Quanto gastou (v0.1.3)

> Taxas de referência verificadas em 2026-12-04 a partir de resumos de
> terceiros da documentação oficial. **Conferir a fonte antes de rodar.**
> Nada aqui é preço garantido.

## 1. Como a estimativa funciona

```
custo_estimado_USD = total_de_caracteres / 1.000 × taxa_por_1.000_caracteres
duração_estimada_min ≈ total_de_caracteres / 1.000   (~1.000 caracteres ≈ 1 min de fala)
```

- As taxas vivem em `config/providers.yaml` e `config/costs.yaml` (com
  `verified_at: 2026-12-04` e aviso de desatualização após 90 dias) —
  nunca fixas no código.
- O CLI `cost-estimate --pack <pack>` imprime a estimativa; o pipeline
  grava `out/custo.json`. **Estimativa apenas: nada é cobrado no dry-run.**

## 2. Taxas conhecidas

| Provedor / item | Taxa | Fonte | Verificado em |
|---|---|---|---|
| ElevenLabs Multilingual v2/v3/v4 | US$ 0,08 / 1.000 caracteres | elevenlabs.io/pricing | 2026-12-04 |
| ElevenLabs Flash v2.5 / v4 Turbo | US$ 0,04 / 1.000 caracteres | elevenlabs.io/pricing | 2026-12-04 |
| ElevenLabs plano gratuito | 10.000 caracteres/mês | elevenlabs.io/pricing | 2026-12-04 |
| Google Imagen / Veo | **sem preço verificado** | cloud.google.com | — |

Limites por requisição reportados: Multilingual v2/v4 10.000 caracteres,
Flash v2.5 40.000, v3 5.000 — por isso este projeto usa no máximo **2.500
caracteres por chunk**.

**Divergência registrada (v0.1.1, mantida):** fontes de jun–ago/2026
reportam US$ 0,10 / US$ 0,05 para os mesmos modelos. A leitura mais
recente (out–nov/2026, página oficial de preços da API) é US$ 0,08 /
US$ 0,04, que é a usada aqui. **Conferir elevenlabs.io/pricing antes de
rodar** — a estimativa não é fatura. Detalhe em `docs/RESEARCH.md` §1.1.

**Taxa velha avisa:** se a taxa verificada tem mais de 90 dias
(`stale_after_days`), o CLI imprime um aviso.

## 3. O ledger — onde o dinheiro fica registrado

Toda execução do pipeline e do `slides` registra em
`out/cost-ledger.jsonl`, uma linha JSON por item:

```json
{"ts": "2026-12-04T05:16:58+00:00", "video": "Como Armínio Fraga...",
 "project": "dark-video-generator", "provider": "elevenlabs",
 "item": "narracao", "quantity": 4528, "unit": "caracteres",
 "unit_price_usd": 0.00008, "total_usd": 0.36, "price_unverified": false,
 "dry_run": true, "source": "elevenlabs.io/pricing", "verified_at": "2026-12-04"}
```

Regras do ledger (o motor de roteiro usa o mesmo formato):

- **Dry-run nunca soma como gasto.** `dry_run=true` é estimativa;
  o total "gasto" só soma `dry_run=false`.
- **Preço não verificado nunca vira total.** Imagem/vídeo sem preço
  verificado entram com `price_unverified=true` e `total_usd: 0` —
  nunca se inventa um preço para fechar a conta.
- **O motor de roteiro não escreve no ledger** (gerar roteiro é local
  e gratuito); ele lê e resume o mesmo formato (`cost-report`).

## 4. Ver quanto gastou

```bash
# Totais por vídeo e por provedor, em dólares
dark-video-generator cost-report

# Em reais (taxa de referência em config/costs.yaml — conferir antes de gastar)
dark-video-generator cost-report --currency BRL

# JSON (para planilha ou automação)
dark-video-generator cost-report --format json

# Estimativa de um pack, sem registrar nada
dark-video-generator cost-estimate --pack <prompt-pack.json>
```

O comando gera também `out/cost-report.md` (tabela por execução,
totais, maiores custos) e imprime um resumo em linguagem simples, por
exemplo: *"Este projeto gastou ~US$ 0,00 em 0 execução(ões) real(is)
(+ US$ 0,46 estimados em dry-run, não gastos)."*

## 5. Orçamento — guardrail V17

`config/costs.yaml` tem `budget_usd` (default **US$ 5,00**, ajustável
pelo usuário). Uma execução **real** (não dry-run) com custo estimado
acima do orçamento **exige `--approve`** e imprime a estimativa antes
de prosseguir. O dry-run sempre imprime a estimativa e nunca é
bloqueado pelo orçamento — ele é o lugar de conferir o preço.

## 6. Exemplos reais do projeto (dry-run, nada gasto)

| Vídeo | Narração | Custo estimado |
|---|---|---|
| Pack Fraga/Soros (4.528 caracteres) | ElevenLabs Multilingual v2 | US$ 0,36 |
| Roteiro completo (~10.000 caracteres) | ElevenLabs Multilingual v2 | US$ 0,80 |
| Slides "Por que o céu é azul" (587 caracteres) | ElevenLabs Multilingual v2 | US$ 0,05 |

## 7. Câmbio (BRL)

O `cost-report --currency BRL` usa `fx_usd_brl` de `config/costs.yaml`
(default 5,40, de 2026-12-04). É uma taxa de **referência**, não uma
cotação ao vivo — o relatório sempre mostra a taxa e a data usadas.
