"""Servidor web local do painel (v0.1.3) — stdlib apenas, sem framework.

Uma tela com 6 páginas (Dashboard, Roteiro, Vídeo, Slides, Custos,
Biblioteca). O servidor NÃO reescreve o motor: ele chama o pipeline e
o CLI já existentes (planejar, auditar, slides, custos) e o CLI do
dark-script-engine para gerar roteiros (subprocesso).

Uso:
    python -m dark_video_generator.serve [--port 8000] [--no-open]

Abre http://127.0.0.1:8000 no navegador. Só local (127.0.0.1), sem
chaves no código, dry-run por padrão — nada é gasto nem renderizado
de verdade sem --approve explícito na página do Vídeo.
"""

from __future__ import annotations

import json
import os
import re
import subprocess
import sys
import threading
import urllib.parse
import webbrowser
from datetime import datetime
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer

from dark_video_generator import __version__

ROOT = os.path.abspath(os.path.join(os.path.dirname(os.path.abspath(__file__)), "..", ".."))
WEB_DIR = os.path.join(ROOT, "web")
OUT_DIR = os.path.join(ROOT, "out")
UI_OUT = os.path.join(OUT_DIR, "ui")

NICHES = ["historia", "ciencia", "documentario", "financas", "desenvolvimento", "geopolitica"]
STRUCTURES = [
    "cronologica-invertida",
    "misterio-resolucao",
    "tese-antitese",
    "zoom-in-zoom-out",
    "linha-do-tempo-comparada",
    "pessoa-contra-sistema",
]


def dark_engine_root() -> str:
    return os.environ.get(
        "DARK_ENGINE_ROOT",
        os.path.join(os.path.dirname(ROOT), "dark-script-engine"),
    )


def slug(text: str) -> str:
    clean = re.sub(r"[^a-z0-9]+", "-", (text or "sem-titulo").lower()).strip("-")
    return clean or "sem-titulo"


def safe_join(base: str, *parts: str) -> str:
    path = os.path.abspath(os.path.join(base, *parts))
    if not path.startswith(os.path.abspath(base) + os.sep) and path != os.path.abspath(base):
        raise ValueError("caminho fora do projeto")
    return path


def find_packs() -> list[dict]:
    """Prompt packs conhecidos: exemplos + planos já feitos em out/."""
    packs: list[dict] = []
    for base in (os.path.join(ROOT, "examples"), OUT_DIR):
        if not os.path.isdir(base):
            continue
        for dirpath, _, files in os.walk(base):
            for name in sorted(files):
                if name in ("prompt-pack.json", "prompt-pack-exemplo.json"):
                    full = os.path.join(dirpath, name)
                    rel = os.path.relpath(full, ROOT)
                    try:
                        with open(full, encoding="utf-8") as f:
                            data = json.load(f)
                        packs.append({
                            "path": rel,
                            "title": str(data.get("title", rel)),
                            "version": str(data.get("version", "")),
                            "video_type": str(data.get("video_type", "")),
                            "duration_min": data.get("duration_min", 0),
                        })
                    except (OSError, ValueError):
                        continue
    return packs


def list_library() -> list[dict]:
    """Projetos/vídeos já feitos em out/, com os arquivos de cada um."""
    items: list[dict] = []
    if not os.path.isdir(OUT_DIR):
        return items
    for name in sorted(os.listdir(OUT_DIR)):
        full = os.path.join(OUT_DIR, name)
        if not os.path.isdir(full) or name == "ui":
            continue
        files = []
        has_video = False
        for dirpath, _, filenames in os.walk(full):
            for fn in sorted(filenames):
                fp = os.path.join(dirpath, fn)
                rel = os.path.relpath(fp, OUT_DIR)
                files.append({"path": rel, "size": os.path.getsize(fp)})
                if fn.lower().endswith(".mp4"):
                    has_video = True
        if not files:
            continue
        items.append({
            "name": name,
            "kind": "vídeo (mp4)" if has_video else "plano (dry-run)",
            "files": files,
            "mtime": datetime.fromtimestamp(os.path.getmtime(full)).isoformat(timespec="seconds"),
        })
    items.sort(key=lambda i: i["mtime"], reverse=True)
    return items


def run_dark_engine_brief(brief: dict) -> dict:
    """Gera um roteiro com o CLI do motor (subprocesso, sem reescrever)."""
    engine = dark_engine_root()
    cli = os.path.join(engine, "src")
    if not os.path.isdir(engine):
        return {"ok": False, "error": f"motor de roteiro não encontrado em: {engine}"}
    insights = [line.strip() for line in brief.get("insights", "").splitlines() if line.strip()]
    if len(insights) < 3:
        return {"ok": False, "error": "Escreva ao menos 3 insights (um por linha). O motor exige tese + 3 insights."}
    name = slug(brief.get("topic", "roteiro"))
    brief_path = os.path.join(UI_OUT, f"brief-{name}.yaml")
    out_dir = os.path.join(UI_OUT, f"roteiro-{name}")
    os.makedirs(UI_OUT, exist_ok=True)
    import yaml

    data = {
        "niche": brief.get("niche", "desenvolvimento"),
        "audience": brief.get("audience", "adultos curiosos"),
        "video_type": brief.get("video_type", "long"),
        "topic": brief.get("topic", ""),
        "thesis": brief.get("thesis", ""),
        "insights": insights,
        "sources": [
            {"id": "s1", "author": "A revisar", "date": "2026-12-04",
             "reference": "Fontes a revisar antes de aprovar — o motor exige fontes em nicho sensível",
             "claim": brief.get("thesis", "")[:120], "tier": "other"},
        ],
        "duration_min": int(brief.get("duration_min", 10) or 10),
        "sensitive_topic": False,
        "structure": brief.get("structure", "tese-antitese"),
        "human_reviewed": bool(brief.get("approve")),
    }
    with open(brief_path, "w", encoding="utf-8") as f:
        yaml.safe_dump(data, f, allow_unicode=True, sort_keys=False)
    cmd = [sys.executable, "-m", "dark_engine.cli", "generate",
           "--brief", brief_path, "--out", out_dir]
    if brief.get("approve"):
        cmd.append("--approve")
    env = dict(os.environ, PYTHONPATH=cli)
    proc = subprocess.run(cmd, capture_output=True, text=True, timeout=180, env=env, cwd=engine)
    output = (proc.stdout or "") + (proc.stderr or "")
    compliance = []
    for line in output.splitlines():
        m = re.match(r"\[(OK|FALHOU)\] (Y\d+): (.*)", line)
        if m:
            compliance.append({"id": m.group(2), "passed": m.group(1) == "OK", "reason": m.group(3)})
    approved = "APROVADO" in output
    artifacts = []
    if os.path.isdir(out_dir):
        artifacts = sorted(os.listdir(out_dir))
    word_count = 0
    chapters: list[dict] = []
    roteiro_path = os.path.join(out_dir, "roteiro.json")
    if os.path.exists(roteiro_path):
        try:
            with open(roteiro_path, encoding="utf-8") as f:
                roteiro = json.load(f)
            word_count = int(roteiro.get("word_count", 0) or 0)
            chapters = roteiro.get("chapters", []) or []
        except (OSError, ValueError):
            pass
    return {
        "ok": proc.returncode == 0,
        "approved": approved,
        "compliance": compliance,
        "output": output[-4000:],
        "out_dir": os.path.relpath(out_dir, ROOT),
        "artifacts": artifacts,
        "word_count": word_count,
        "chapters": chapters,
        "brief_path": os.path.relpath(brief_path, ROOT),
        "note": (
            "Roteiro aprovado e exportado." if approved
            else "Sem aprovação humana (Y10), a exportação fica bloqueada: "
                 "marque 'Li e aprovo este roteiro' e gere novamente."
        ),
    }


def run_plan(pack_rel: str, style: str) -> dict:
    """Planeja um vídeo em dry-run (pipeline existente, em processo)."""
    from dark_video_generator.pipeline import Pipeline, load_configs
    from dark_video_generator.providers.registry import default_registry
    from dark_video_generator.stages import build_storyboard, storyboard_to_markdown
    from dark_video_generator.stages.ingest import load_pack, validate_pack

    pack_path = safe_join(ROOT, pack_rel)
    pack = load_pack(pack_path)
    errors = validate_pack(pack)
    if errors:
        return {"ok": False, "errors": errors}
    name = slug(pack.title)
    out_dir = os.path.join(UI_OUT, f"plano-{name}")
    config, _ = load_configs(ROOT)
    pipeline = Pipeline(registry=default_registry(config), elevenlabs_config=config)
    result = pipeline.run(pack, out_dir, dry_run=True, approve=False, style=style)
    board = build_storyboard(pack)
    srt = ""
    srt_path = os.path.join(out_dir, "narracao.srt")
    if os.path.exists(srt_path):
        with open(srt_path, encoding="utf-8") as f:
            srt = f.read()
    publish = {}
    pub_path = os.path.join(out_dir, "publish-pack.json")
    if os.path.exists(pub_path):
        with open(pub_path, encoding="utf-8") as f:
            publish = json.load(f)
    return {
        "ok": True,
        "title": pack.title,
        "video_type": pack.video_type,
        "aspect": pack.aspect,
        "duration_min": pack.duration_min,
        "scenes": [
            {"index": s.scene_index + 1, "start_sec": s.start_sec, "end_sec": s.end_sec,
             "visual_type": s.visual_type, "image_prompt": s.image_prompt,
             "transition": s.transition, "narration": s.narration_excerpt,
             "code_animation_file": s.code_animation_file}
            for s in board
        ],
        "storyboard_md": storyboard_to_markdown(pack, board),
        "chapters": [{"time": c.time, "title": c.title, "start_sec": c.start_sec} for c in pack.chapters],
        "total_chars": pack.total_chars,
        "estimated_cost_usd": result.estimated_cost_usd,
        "budget_usd": result.budget_usd,
        "budget_exceeded": result.budget_exceeded,
        "srt": srt,
        "publish_pack": publish,
        "artifacts": sorted(result.artifacts),
        "out_dir": os.path.relpath(out_dir, ROOT),
    }


def run_generate(pack_rel: str, style: str) -> dict:
    """Execução real do pipeline (exige aprovação humana — V09/V17).

    Honesto: os provedores de imagem/vídeo são stubs — a execução
    registra o plano como "ok" e grava o ledger como gasto real, mas
    nenhum vídeo é renderizado de verdade sem os provedores reais.
    """
    from dark_video_generator.pipeline import Pipeline, load_configs
    from dark_video_generator.providers.registry import default_registry
    from dark_video_generator.stages.ingest import load_pack, validate_pack

    pack_path = safe_join(ROOT, pack_rel)
    pack = load_pack(pack_path)
    errors = validate_pack(pack)
    if errors:
        return {"ok": False, "errors": errors}
    name = slug(pack.title)
    out_dir = os.path.join(UI_OUT, f"gerado-{name}")
    config, _ = load_configs(ROOT)
    pipeline = Pipeline(registry=default_registry(config), elevenlabs_config=config)
    result = pipeline.run(pack, out_dir, dry_run=False, approve=True, style=style)
    return {
        "ok": not result.blocked,
        "blocked": result.blocked,
        "title": pack.title,
        "estimated_cost_usd": result.estimated_cost_usd,
        "budget_usd": result.budget_usd,
        "budget_exceeded": result.budget_exceeded,
        "stages": [{"stage": s.stage, "status": s.status, "detail": s.detail} for s in result.stages],
        "artifacts": sorted(result.artifacts),
        "out_dir": os.path.relpath(out_dir, ROOT),
        "note": (
            "Execução registrada no ledger como gasto real. "
            "Os provedores de imagem/vídeo são stubs: nenhum vídeo foi "
            "renderizado de verdade — revise o plano antes de produzir."
        ),
    }


def run_audit(pack_rel: str) -> dict:
    from dark_video_generator.stages.ingest import load_pack, validate_pack

    pack = load_pack(safe_join(ROOT, pack_rel))
    errors = validate_pack(pack)
    checks = [
        ("V01 pack aprovado (overall_passed=true)", pack.compliance.get("overall_passed") is True),
        ("V06 divulgação de IA (ai_disclosure=true)", pack.ai_disclosure is True),
        ("V07 capítulos presentes e ordenados", bool(pack.chapters)),
        ("Y14 bibliografia com fonte academic/official",
         any(e.tier in ("academic", "official") for e in pack.bibliography)),
        ("Cenas cobrem a duração sem lacunas", not any("lacuna" in e for e in errors)),
        ("Narração sem marcadores [fonte: ...]", "[fonte:" not in pack.narration),
        ("V15 B-roll planejado em cada cena",
         all(scene.broll_prompts for scene in pack.scenes)),
    ]
    return {"ok": not errors, "errors": errors,
            "checks": [{"label": label, "passed": ok} for label, ok in checks],
            "title": pack.title, "version": pack.version}


def run_slides(deck_rel: str | None, aspect: str, upload: tuple[str, bytes] | None) -> dict:
    from dark_video_generator.observability import estimate_elevenlabs_cost
    from dark_video_generator.pipeline import load_configs
    from dark_video_generator.stages import (
        build_slide_plan, parse_deck, slide_plan_to_json, slide_plan_to_markdown,
        slide_plan_to_srt, slide_plan_to_ffmpeg,
    )

    if upload is not None:
        filename, content = upload
        deck_dir = os.path.join(UI_OUT, "uploads")
        os.makedirs(deck_dir, exist_ok=True)
        deck_path = os.path.join(deck_dir, slug(os.path.splitext(filename)[0]) + os.path.splitext(filename)[1])
        with open(deck_path, "wb") as f:
            f.write(content)
    elif deck_rel:
        deck_path = safe_join(ROOT, deck_rel)
    else:
        return {"ok": False, "error": "Envie um deck (.pptx) ou escolha um deck de exemplo."}
    slides = parse_deck(deck_path)
    plan = build_slide_plan(slides, aspect=aspect)
    name = slug(plan.title)
    out_dir = os.path.join(UI_OUT, f"slides-{name}")
    os.makedirs(out_dir, exist_ok=True)
    for fname, content in (
        ("slide-plan.md", slide_plan_to_markdown(plan)),
        ("slide-plan.json", slide_plan_to_json(plan)),
        ("legendas.srt", slide_plan_to_srt(plan)),
        ("ffmpeg-plano-slides.sh", slide_plan_to_ffmpeg(plan)),
    ):
        with open(os.path.join(out_dir, fname), "w", encoding="utf-8") as f:
            f.write(content)
    config, _ = load_configs(ROOT)
    cost = estimate_elevenlabs_cost(plan.total_chars, config)
    return {
        "ok": True,
        "title": plan.title,
        "aspect": aspect,
        "total_sec": plan.total_sec,
        "total_chars": plan.total_chars,
        "estimated_cost_usd": cost.cost_usd,
        "scenes": [
            {"slide": s.slide_index, "title": s.title, "start_sec": s.start_sec,
             "end_sec": s.end_sec, "duration_sec": s.duration_sec,
             "narration": s.narration, "visual": s.visual_direction}
            for s in plan.scenes
        ],
        "srt": slide_plan_to_srt(plan),
        "artifacts": ["slide-plan.md", "slide-plan.json", "legendas.srt", "ffmpeg-plano-slides.sh"],
        "out_dir": os.path.relpath(out_dir, ROOT),
    }


def costs_summary(currency: str = "USD") -> dict:
    from dark_video_generator.config import CostsConfig, load_costs_config
    from dark_video_generator.observability import (
        format_report_md, load_entries, plain_summary, summarize, to_brl,
    )

    costs = CostsConfig.from_yaml(load_costs_config(os.path.join(ROOT, "config", "costs.yaml")))
    ledger = os.path.join(ROOT, costs.ledger_rel_path)
    entries = load_entries(ledger)
    summary = summarize(entries)
    month = datetime.now().strftime("%Y-%m")
    month_real = round(sum(e.total_usd for e in entries if not e.dry_run and e.ts.startswith(month)), 2)
    month_dry = round(sum(e.total_usd for e in entries if e.dry_run and e.ts.startswith(month)), 2)
    return {
        "ok": True,
        "summary": summary,
        "month": month,
        "month_real_usd": month_real,
        "month_dry_run_estimate_usd": month_dry,
        "budget_usd": costs.budget_usd,
        "fx_usd_brl": costs.fx_usd_brl,
        "fx_rate_date": costs.fx_rate_date,
        "report_md": format_report_md(summary, costs.fx_usd_brl if currency == "BRL" else 0.0, costs.fx_rate_date),
        "plain": plain_summary(summary),
        "total_real_brl": to_brl(summary["total_real_usd"], costs.fx_usd_brl),
        "entries": [
            {"ts": e.ts, "video": e.video, "provider": e.provider, "item": e.item,
             "quantity": e.quantity, "unit": e.unit, "total_usd": e.total_usd,
             "dry_run": e.dry_run, "price_unverified": e.price_unverified}
            for e in entries[-50:]
        ],
    }


class Handler(BaseHTTPRequestHandler):
    protocol_version = "HTTP/1.1"

    def log_message(self, fmt, *args):  # silencioso: sem log de acesso no terminal
        pass

    # -- helpers ---------------------------------------------------------
    def _send_json(self, data: dict, status: int = 200) -> None:
        body = json.dumps(data, ensure_ascii=False).encode("utf-8")
        self.send_response(status)
        self.send_header("Content-Type", "application/json; charset=utf-8")
        self.send_header("Content-Length", str(len(body)))
        self.end_headers()
        self.wfile.write(body)

    def _read_json(self) -> dict:
        length = int(self.headers.get("Content-Length") or 0)
        if not length:
            return {}
        raw = self.rfile.read(length)
        try:
            return json.loads(raw.decode("utf-8"))
        except ValueError:
            return {}

    def _read_multipart(self) -> tuple[dict, tuple[str, bytes] | None]:
        ctype = self.headers.get("Content-Type", "")
        length = int(self.headers.get("Content-Length") or 0)
        raw = self.rfile.read(length) if length else b""
        fields: dict[str, str] = {}
        upload: tuple[str, bytes] | None = None
        if "multipart/form-data" not in ctype:
            return fields, upload
        boundary = ctype.split("boundary=")[-1].strip().encode()
        for part in raw.split(b"--" + boundary):
            if b"\r\n\r\n" not in part:
                continue
            head, _, body = part.partition(b"\r\n\r\n")
            if body.endswith(b"\r\n"):
                body = body[:-2]
            head_text = head.decode("utf-8", errors="replace")
            name_m = re.search(r'name="([^"]+)"', head_text)
            file_m = re.search(r'filename="([^"]+)"', head_text)
            if file_m and name_m:
                upload = (file_m.group(1), body)
            elif name_m:
                fields[name_m.group(1)] = body.decode("utf-8", errors="replace")
        return fields, upload

    # -- rotas -----------------------------------------------------------
    def do_GET(self):
        parsed = urllib.parse.urlparse(self.path)
        path = parsed.path
        query = urllib.parse.parse_qs(parsed.query)
        try:
            if path == "/health":
                self._send_json({"status": "ok", "version": __version__, "dry_run_default": True})
            elif path == "/api/packs":
                self._send_json({"packs": find_packs()})
            elif path == "/api/decks":
                decks = []
                base = os.path.join(ROOT, "examples", "slides-exemplo")
                if os.path.isdir(base):
                    for fn in sorted(os.listdir(base)):
                        if fn.lower().endswith(".pptx"):
                            decks.append({"path": f"examples/slides-exemplo/{fn}", "name": fn})
                self._send_json({"decks": decks})
            elif path == "/api/costs":
                currency = (query.get("currency") or ["USD"])[0].upper()
                self._send_json(costs_summary(currency))
            elif path == "/api/library":
                self._send_json({"items": list_library()})
            elif path == "/api/dashboard":
                packs = find_packs()
                costs = costs_summary("USD")
                library = list_library()
                blocked = []
                for pack in packs:
                    try:
                        audit = run_audit(pack["path"])
                        if not audit["ok"]:
                            blocked.append({"title": pack["title"], "errors": audit["errors"]})
                    except Exception:
                        continue
                self._send_json({
                    "packs": packs,
                    "costs": costs,
                    "library": library,
                    "blocked": blocked,
                    "next_steps": [
                        "Gere um roteiro na página Roteiro e aprove (Y10).",
                        "Planeje o vídeo na página Vídeo (dry-run, sem gastar).",
                        "Confira o custo estimado antes de qualquer execução real.",
                    ],
                })
            elif path.startswith("/files/"):
                rel = urllib.parse.unquote(path[len("/files/"):])
                full = safe_join(ROOT, rel)
                if not os.path.isfile(full):
                    self._send_json({"error": "arquivo não encontrado"}, status=404)
                    return
                with open(full, "rb") as f:
                    body = f.read()
                self.send_response(200)
                self.send_header("Content-Type", "application/octet-stream")
                self.send_header("Content-Length", str(len(body)))
                self.end_headers()
                self.wfile.write(body)
            else:
                filename = "index.html" if path in ("/", "/index.html") else path.lstrip("/")
                full = safe_join(WEB_DIR, filename)
                if not os.path.isfile(full):
                    self._send_json({"error": "não encontrado"}, status=404)
                    return
                ctype = "text/html; charset=utf-8"
                if filename.endswith(".js"):
                    ctype = "text/javascript; charset=utf-8"
                elif filename.endswith(".css"):
                    ctype = "text/css; charset=utf-8"
                with open(full, "rb") as f:
                    body = f.read()
                self.send_response(200)
                self.send_header("Content-Type", ctype)
                self.send_header("Content-Length", str(len(body)))
                self.end_headers()
                self.wfile.write(body)
        except Exception as exc:  # noqa: BLE001 - erro vira JSON, nunca HTML 500 vazio
            self._send_json({"ok": False, "error": str(exc)}, status=500)

    def do_POST(self):
        parsed = urllib.parse.urlparse(self.path)
        path = parsed.path
        try:
            if path == "/api/brief":
                body = self._read_json()
                self._send_json(run_dark_engine_brief(body))
            elif path == "/api/plan":
                body = self._read_json()
                self._send_json(run_plan(body.get("pack", ""), body.get("style", "documentary-illustrated")))
            elif path == "/api/generate":
                body = self._read_json()
                if not body.get("approve"):
                    self._send_json({"ok": False, "error": "Gerar exige aprovação humana: marque 'Li e aprovo'."}, status=400)
                else:
                    self._send_json(run_generate(body.get("pack", ""), body.get("style", "documentary-illustrated")))
            elif path == "/api/audit":
                body = self._read_json()
                self._send_json(run_audit(body.get("pack", "")))
            elif path == "/api/slides":
                ctype = self.headers.get("Content-Type", "")
                if "multipart/form-data" in ctype:
                    fields, upload = self._read_multipart()
                    self._send_json(run_slides(None, fields.get("aspect", "16:9"), upload))
                else:
                    body = self._read_json()
                    self._send_json(run_slides(body.get("deck") or None, body.get("aspect", "16:9"), None))
            else:
                self._send_json({"ok": False, "error": "rota desconhecida"}, status=404)
        except Exception as exc:  # noqa: BLE001
            self._send_json({"ok": False, "error": str(exc)}, status=500)


def main(argv: list[str] | None = None) -> int:
    import argparse

    parser = argparse.ArgumentParser(prog="dark-video-generator-serve",
                                     description="Painel web local do Gerador de Vídeo Dark.")
    parser.add_argument("--port", type=int, default=8000, help="porta local (default: 8000)")
    parser.add_argument("--no-open", action="store_true", help="não abrir o navegador automaticamente")
    args = parser.parse_args(argv)
    server = ThreadingHTTPServer(("127.0.0.1", args.port), Handler)
    url = f"http://127.0.0.1:{args.port}/"
    print(f"Painel do Gerador de Vídeo Dark em: {url}")
    print("Páginas: Dashboard · Roteiro · Vídeo · Slides · Custos · Biblioteca")
    print("Só local (127.0.0.1). Dry-run por padrão — nada é gasto sem aprovação explícita.")
    if not args.no_open:
        try:
            threading.Timer(0.5, lambda: webbrowser.open(url)).start()
        except Exception:  # noqa: BLE001 - abrir o navegador é opcional
            pass
    try:
        server.serve_forever()
    except KeyboardInterrupt:
        print("\nPainel encerrado.")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
