"""Lógica compartilhada das funções serverless da Vercel (api/).

O painel web (`web/`) é estático; as funções em `api/` só implementam
os endpoints que fazem sentido como serverless: leitura e planejamento
em dry-run sobre os packs de exemplo incluídos no deploy. Tudo que
precisa de arquivos locais, subprocesso, ffmpeg ou escrita persistente
(`brief`, `generate`, `slides`, downloads de `/files/`) responde com
erro honesto (501) — ver `docs/VERCEL_DEPLOY.md`.

Cada arquivo `api/*.py` é uma fina camada HTTP sobre `handle()` daqui,
o que permite testar os endpoints sem servidor (ver `tests/test_vercel_api.py`).
"""

from __future__ import annotations

import os
import sys
import tempfile

# Arquivos com underscore não viram função na Vercel — este é só biblioteca.


def project_root() -> str:
    return os.path.abspath(os.path.join(os.path.dirname(os.path.abspath(__file__)), ".."))


def setup_path() -> None:
    src = os.path.join(project_root(), "src")
    if src not in sys.path:
        sys.path.insert(0, src)
    api_dir = os.path.dirname(os.path.abspath(__file__))
    if api_dir not in sys.path:
        sys.path.insert(0, api_dir)


setup_path()

from dark_video_generator import __version__  # noqa: E402
import dark_video_generator.serve as serve  # noqa: E402

UNAVAILABLE_BRIEF = (
    "Gerar roteiro não está disponível na Vercel: o endpoint roda o CLI do "
    "dark-script-engine por subprocesso e escreve arquivos locais — nada disso "
    "existe no deploy. Rode o painel local (`python -m dark_video_generator.serve`) "
    "para gerar roteiros."
)
UNAVAILABLE_GENERATE = (
    "Execução real não está disponível na Vercel: o endpoint registra gasto no "
    "ledger local e depende de provedores com chave. O painel na Vercel é "
    "demonstração/dry-run — planeje aqui e execute localmente com --approve."
)
UNAVAILABLE_SLIDES = (
    "Slide-to-video não está disponível na Vercel: o endpoint recebe upload de "
    "deck, lê arquivos locais e escreve o plano no disco. Rode localmente "
    "(`python -m dark_video_generator.cli slides --deck <deck> --out <dir>`)."
)
UNAVAILABLE_FILES = (
    "Downloads de arquivos locais não existem na Vercel: a Biblioteca do deploy "
    "não tem acesso ao diretório out/ da sua máquina. Baixe os arquivos do painel local."
)


def handle(method: str, path: str, query: dict | None = None, body: dict | None = None):
    """Roteador puro: devolve (status_http, dict_json). Sem I/O HTTP aqui."""
    query = query or {}
    body = body or {}
    if method == "GET" and path == "/api/health":
        return 200, {"status": "ok", "version": __version__, "dry_run_default": True, "mode": "vercel"}
    if method == "GET" and path == "/api/packs":
        return 200, {"packs": serve.find_packs()}
    if method == "GET" and path == "/api/decks":
        decks = []
        base = os.path.join(project_root(), "examples", "slides-exemplo")
        if os.path.isdir(base):
            for fn in sorted(os.listdir(base)):
                if fn.lower().endswith(".pptx"):
                    decks.append({"path": f"examples/slides-exemplo/{fn}", "name": fn})
        return 200, {"decks": decks}
    if method == "GET" and path == "/api/costs":
        currency = str((query.get("currency") or ["USD"])[0]).upper()
        return 200, serve.costs_summary(currency)
    if method == "GET" and path == "/api/library":
        return 200, {"items": [], "note": "Na Vercel não há arquivos locais: a Biblioteca mostra os projetos da máquina onde o painel local roda."}
    if method == "GET" and path == "/api/dashboard":
        packs = serve.find_packs()
        costs = serve.costs_summary("USD")
        blocked = []
        for pack in packs:
            try:
                audit = serve.run_audit(pack["path"])
                if not audit["ok"]:
                    blocked.append({"title": pack["title"], "errors": audit["errors"]})
            except Exception:
                continue
        return 200, {
            "packs": packs,
            "costs": costs,
            "library": [],
            "blocked": blocked,
            "next_steps": [
                "Gere um roteiro localmente (o endpoint /api/brief não existe na Vercel).",
                "Planeje o vídeo aqui (dry-run, sem gastar) com um pack de exemplo.",
                "Confira o custo estimado antes de qualquer execução real — que é local.",
            ],
        }
    if method == "POST" and path == "/api/plan":
        out_dir = tempfile.mkdtemp(prefix="plano-")
        result = serve.run_plan(
            body.get("pack", ""), body.get("style", "documentary-illustrated"), out_dir=out_dir
        )
        return 200, result
    if method == "POST" and path == "/api/audit":
        return 200, serve.run_audit(body.get("pack", ""))
    if method == "POST" and path == "/api/brief":
        return 501, {"ok": False, "error": UNAVAILABLE_BRIEF}
    if method == "POST" and path == "/api/generate":
        return 501, {"ok": False, "error": UNAVAILABLE_GENERATE}
    if method == "POST" and path == "/api/slides":
        return 501, {"ok": False, "error": UNAVAILABLE_SLIDES}
    if method == "GET" and path.startswith("/files/"):
        return 404, {"error": UNAVAILABLE_FILES}
    return 404, {"ok": False, "error": "rota desconhecida"}
