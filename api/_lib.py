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
UNAVAILABLE_NARRATE = (
    "Narração por cena não está disponível na Vercel: a síntese de áudio "
    "exige chaves no .env local, ffmpeg/ffprobe e escrita em out/. Rode o painel "
    "local (`python -m dark_video_generator.serve`) ou o CLI (`narrate --approve`)."
)
UNAVAILABLE_PRODUCE = (
    "Produção completa (MP4) não está disponível na Vercel: o pipeline real "
    "depende de chaves no .env local, ffmpeg/ffprobe e gravação em out/. Rode o "
    "painel local (`python -m dark_video_generator.serve`) ou `produce --approve`."
)
UNAVAILABLE_FILES = (
    "Downloads de arquivos locais não existem na Vercel: a Biblioteca do deploy "
    "não tem acesso ao diretório out/ da sua máquina. Baixe os arquivos do painel local."
)


def _vercel_env_status() -> dict:
    return {
        "ok": True,
        "mode": "vercel",
        "env_file_present": False,
        "providers": {
            "elevenlabs": {"configured": False, "model_id": "", "voice_configured": False},
            "google_tts": {"configured": False, "voice": ""},
            "google_imagen": {"configured": False, "model": ""},
            "google_veo": {"configured": False, "model": ""},
            "piper_tts": {"configured": False},
        },
        "tools": {
            "ffmpeg": False,
            "ffprobe": False,
            "pdftoppm": False,
            "node": False,
            "playwright_core": False,
            "chromium": False,
            "faster_whisper": False,
        },
        "python_packages": {"pyyaml": True, "python_pptx": False, "pillow": False},
        "dark_script_engine_found": False,
        "brief_fallback_available": True,
        "ready_for_narration": False,
        "ready_for_visuals": False,
        "ready_for_render": False,
        "ready_for_full_production": False,
        "missing_for_full_production": ["EXECUCAO_LOCAL_NECESSARIA"],
        "recommended_env_vars": [
            "ELEVENLABS_API_KEY",
            "ELEVENLABS_VOICE_ID",
            "GOOGLE_API_KEY",
        ],
        "note": (
            "Modo demo na Vercel (somente leitura e dry-run). Para narrar ou "
            "produzir MP4, rode o painel local: python -m dark_video_generator.serve"
        ),
    }


def handle(method: str, path: str, query: dict | None = None, body: dict | None = None):
    """Roteador puro: devolve (status_http, dict_json). Sem I/O HTTP aqui."""
    query = query or {}
    body = body or {}
    if method == "GET" and path == "/api/health":
        return 200, {"status": "ok", "version": __version__, "dry_run_default": True, "mode": "vercel"}
    if method == "GET" and path == "/api/env-status":
        return 200, _vercel_env_status()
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
    if method == "POST" and path == "/api/narrate":
        return 501, {"ok": False, "error": UNAVAILABLE_NARRATE}
    if method == "POST" and path == "/api/produce":
        return 501, {"ok": False, "error": UNAVAILABLE_PRODUCE}
    if method == "GET" and path.startswith("/files/"):
        return 404, {"error": UNAVAILABLE_FILES}
    return 404, {"ok": False, "error": "rota desconhecida"}
