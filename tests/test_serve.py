"""Testes de fumaça do painel web (v0.1.3) — stdlib, sem chave."""

import json
import sys
import threading
import urllib.request
from http.server import ThreadingHTTPServer
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "src"))

from dark_video_generator.serve import Handler  # noqa: E402

ROOT = Path(__file__).resolve().parents[1]
PAGES = ["dashboard", "roteiro", "video", "slides", "custos", "biblioteca"]


def _start_server():
    server = ThreadingHTTPServer(("127.0.0.1", 0), Handler)
    thread = threading.Thread(target=server.serve_forever, daemon=True)
    thread.start()
    return server, f"http://127.0.0.1:{server.server_address[1]}"


def _get(base, path):
    with urllib.request.urlopen(base + path, timeout=10) as resp:
        return resp.status, resp.read().decode("utf-8")


def _post(base, path, payload):
    req = urllib.request.Request(
        base + path,
        data=json.dumps(payload).encode("utf-8"),
        headers={"Content-Type": "application/json"},
        method="POST",
    )
    with urllib.request.urlopen(req, timeout=60) as resp:
        return resp.status, json.loads(resp.read().decode("utf-8"))


def test_html_has_all_pages_and_main_buttons():
    html = (ROOT / "web" / "index.html").read_text(encoding="utf-8")
    for page in PAGES:
        assert f'id="page-{page}"' in html, f"página {page} ausente no HTML"
        assert f'data-page="{page}"' in html, f"navegação para {page} ausente"
    for label in ["Gerar roteiro", "Planejar (dry-run)", "Auditar pack",
                  "Criar plano do vídeo", "Ver em US$", "Ver em R$"]:
        assert label in html, f"botão '{label}' ausente no HTML"
    assert (ROOT / "web" / "app.js").exists()
    assert (ROOT / "web" / "styles.css").exists()
    assert "@media (min-width: 900px)" in (ROOT / "web" / "styles.css").read_text(encoding="utf-8")


def test_shadcn_slots_and_configs():
    """v0.1.3 (shadcn): HTML/JS usam a anatomia data-slot e as configs do MCP existem."""
    html = (ROOT / "web" / "index.html").read_text(encoding="utf-8")
    js = (ROOT / "web" / "app.js").read_text(encoding="utf-8")
    css = (ROOT / "web" / "styles.css").read_text(encoding="utf-8")
    # Componentes adaptados no markup e no JS gerado
    for slot in ['data-slot="sidebar"', 'data-slot="sidebar-menu-button"',
                 'data-slot="button"', 'data-slot="input"',
                 'data-slot="dialog-content"']:
        assert slot in html, f"slot {slot} ausente no HTML"
    # O JS gera markup com aspas simples; aceitar as duas formas
    for slot in ["tabs-trigger", "tabs-content", "table", "badge"]:
        assert (f'data-slot="{slot}"' in js or f"data-slot='{slot}'" in js), \
            f"slot data-slot='{slot}' ausente no JS"
    for slot in ['[data-slot="button"]', '[data-slot="card"]', '[data-slot="badge"',
                 '[data-slot="table"]', '[data-slot="tabs"]',
                 '[data-slot="sidebar"]', 'dialog[data-slot="dialog-content"]']:
        assert slot in css, f"regra {slot} ausente no CSS"
    # Config do MCP do shadcn (registry padrão shadcn/ui, sem registry custom)
    mcp = json.loads((ROOT / ".mcp.json").read_text(encoding="utf-8"))
    assert mcp["mcpServers"]["shadcn"]["args"] == ["shadcn@latest", "mcp"]
    vscode = json.loads((ROOT / ".vscode" / "mcp.json").read_text(encoding="utf-8"))
    assert vscode["servers"]["shadcn"]["command"] == "npx"
    components = json.loads((ROOT / "components.json").read_text(encoding="utf-8"))
    assert components["style"] == "new-york"
    assert components["aliases"]["ui"] == "web/components/ui"
    assert (ROOT / "web" / "components" / "ui" / "README.md").exists()


def test_health_without_key():
    server, base = _start_server()
    try:
        status, body = _get(base, "/health")
        data = json.loads(body)
        assert status == 200
        assert data["status"] == "ok"
        assert data["dry_run_default"] is True
    finally:
        server.shutdown()


def test_api_packs_costs_dashboard_library():
    server, base = _start_server()
    try:
        _, body = _get(base, "/api/packs")
        packs = json.loads(body)["packs"]
        assert any(p["path"] == "examples/prompt-pack-exemplo.json" for p in packs)
        _, body = _get(base, "/api/costs?currency=USD")
        costs = json.loads(body)
        assert costs["ok"] is True
        assert "summary" in costs and "budget_usd" in costs
        _, body = _get(base, "/api/dashboard")
        dash = json.loads(body)
        assert "library" in dash and "blocked" in dash and "next_steps" in dash
        _, body = _get(base, "/api/library")
        assert "items" in json.loads(body)
        _, body = _get(base, "/api/decks")
        assert any(d["name"] == "por-que-o-ceu-e-azul.pptx" for d in json.loads(body)["decks"])
    finally:
        server.shutdown()


def test_api_slides_with_example_deck():
    server, base = _start_server()
    try:
        status, data = _post(base, "/api/slides", {
            "deck": "examples/slides-exemplo/por-que-o-ceu-e-azul.pptx",
            "aspect": "16:9",
        })
        assert status == 200
        assert data["ok"] is True
        assert len(data["scenes"]) == 3
        assert data["total_chars"] > 0
    finally:
        server.shutdown()


def test_api_audit_example_pack():
    server, base = _start_server()
    try:
        _, data = _post(base, "/api/audit", {"pack": "examples/prompt-pack-exemplo.json"})
        assert data["ok"] is True
        assert any(c["passed"] for c in data["checks"])
    finally:
        server.shutdown()


def test_api_brief_without_approve_returns_compliance():
    server, base = _start_server()
    try:
        _, data = _post(base, "/api/brief", {
            "niche": "desenvolvimento",
            "topic": "Quanto custa narrar um video dark",
            "thesis": "O custo da narracao nao decide se o video vale a pena",
            "insights": "insight um\ninsight dois\ninsight tres",
            "audience": "criadores",
            "duration_min": 3,
            "video_type": "long",
            "structure": "tese-antitese",
            "approve": False,
        })
        assert data["approved"] is False
        assert len(data["compliance"]) == 16
        assert any(c["id"] == "Y10" for c in data["compliance"])
        assert "Y10" in (data.get("note") or "")
    finally:
        server.shutdown()


def test_api_generate_requires_approve():
    server, base = _start_server()
    try:
        req = urllib.request.Request(
            base + "/api/generate",
            data=json.dumps({"pack": "examples/prompt-pack-exemplo.json", "style": "documentary-illustrated"}).encode(),
            headers={"Content-Type": "application/json"},
            method="POST",
        )
        try:
            urllib.request.urlopen(req, timeout=10)
        except urllib.error.HTTPError as exc:
            assert exc.code == 400
            assert "aprova" in exc.read().decode("utf-8").lower()
        else:
            raise AssertionError("gerar sem aprovação deveria falhar com 400")
    finally:
        server.shutdown()
