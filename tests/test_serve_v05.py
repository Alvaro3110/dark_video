"""Testes da entrega v0.5.0 do painel web e API (serve.py, api/_lib.py, web/)."""

from __future__ import annotations

import ast
import io
import json
import shutil
import subprocess
import sys
import threading
import urllib.error
import urllib.request
from http.server import ThreadingHTTPServer
from pathlib import Path

from PIL import Image

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "src"))
sys.path.insert(0, str(ROOT))

import api._lib as vercel_lib  # noqa: E402
import dark_video_generator.serve as serve  # noqa: E402
from dark_video_generator.config import CostsConfig  # noqa: E402
from dark_video_generator.models import PromptPack  # noqa: E402
from dark_video_generator.providers.base import BaseProvider  # noqa: E402
from dark_video_generator.providers.registry import ProviderRegistry  # noqa: E402
from dark_video_generator.stages.ingest import validate_pack  # noqa: E402


def _start_server():
    server = ThreadingHTTPServer(("127.0.0.1", 0), serve.Handler)
    thread = threading.Thread(target=server.serve_forever, daemon=True)
    thread.start()
    return server, f"http://127.0.0.1:{server.server_address[1]}"


def _get(base: str, path: str) -> tuple[int, bytes, dict]:
    try:
        with urllib.request.urlopen(base + path, timeout=15) as resp:
            return resp.status, resp.read(), dict(resp.headers.items())
    except urllib.error.HTTPError as exc:
        return exc.code, exc.read(), dict(exc.headers.items())


def _post_json(base: str, path: str, payload: dict) -> tuple[int, dict]:
    req = urllib.request.Request(
        base + path,
        data=json.dumps(payload).encode("utf-8"),
        headers={"Content-Type": "application/json"},
        method="POST",
    )
    try:
        with urllib.request.urlopen(req, timeout=120) as resp:
            return resp.status, json.loads(resp.read().decode("utf-8"))
    except urllib.error.HTTPError as exc:
        return exc.code, json.loads(exc.read().decode("utf-8"))


def _isolate_serve_workspace(monkeypatch, tmp_path: Path) -> Path:
    proj = tmp_path / "proj"
    proj.mkdir(parents=True, exist_ok=True)
    shutil.copytree(ROOT / "config", proj / "config")
    shutil.copytree(ROOT / "examples", proj / "examples")
    out_dir = proj / "out"
    ui_out = out_dir / "ui"
    out_dir.mkdir(parents=True, exist_ok=True)
    ui_out.mkdir(parents=True, exist_ok=True)

    ledger = out_dir / "cost-ledger.jsonl"
    orig_from_yaml = CostsConfig.from_yaml

    def _from_yaml(data: dict) -> CostsConfig:
        cfg = orig_from_yaml(data)
        cfg.ledger_rel_path = str(ledger)
        return cfg

    monkeypatch.setattr(CostsConfig, "from_yaml", staticmethod(_from_yaml))
    monkeypatch.setattr(serve, "ROOT", str(proj))
    monkeypatch.setattr(serve, "OUT_DIR", str(out_dir))
    monkeypatch.setattr(serve, "UI_OUT", str(ui_out))
    return proj


def _clear_provider_env(monkeypatch) -> None:
    for var in (
        "ELEVENLABS_API_KEY",
        "ELEVENLABS_VOICE_ID",
        "GOOGLE_API_KEY",
        "PIPER_VOICE_MODEL",
        "DARK_ENGINE_ROOT",
    ):
        monkeypatch.delenv(var, raising=False)


def _make_mp3_bytes(tmp_path: Path, name: str = "narr", duration_sec: float = 0.8) -> bytes:
    out = tmp_path / f"{name}.mp3"
    subprocess.run(
        [
            "ffmpeg", "-y", "-f", "lavfi",
            "-i", f"sine=frequency=440:duration={duration_sec}",
            "-c:a", "libmp3lame", "-ar", "44100", "-ac", "1",
            str(out),
        ],
        capture_output=True,
        check=True,
    )
    return out.read_bytes()


def _make_png_bytes() -> bytes:
    img = Image.new("RGB", (720, 1280), color=(24, 52, 92))
    buf = io.BytesIO()
    img.save(buf, format="PNG")
    return buf.getvalue()


class _StubAudioProvider(BaseProvider):
    name = "elevenlabs"

    def __init__(self, audio_bytes: bytes) -> None:
        super().__init__(api_key="stub-el-key")
        self._audio_bytes = audio_bytes

    def is_available(self) -> bool:
        return True

    def estimate_cost_usd(self, char_count: int) -> float:
        return round(char_count / 1000.0 * 0.08, 2)

    def synthesize(self, text: str, dry_run: bool = True, **kwargs) -> dict:
        if dry_run:
            return {"status": "dry-run", "provider": self.name, "audio_produced": False}
        return {"status": "ok", "provider": self.name, "audio_produced": True, "audio_bytes": self._audio_bytes}


class _StubImageProvider(BaseProvider):
    name = "image"

    def __init__(self, png_bytes: bytes) -> None:
        super().__init__(api_key="stub-google-key")
        self._png_bytes = png_bytes

    def is_available(self) -> bool:
        return True

    def estimate_cost_usd(self, char_count: int) -> float:
        return 0.0

    def synthesize(self, text: str, dry_run: bool = True, **kwargs) -> dict:
        if dry_run:
            return {"status": "dry-run", "provider": self.name, "image_produced": False}
        return {"status": "ok", "provider": self.name, "image_produced": True, "image_bytes": self._png_bytes}


def test_funcoes_serve_e_api_lib_ate_150_linhas():
    for rel in ("src/dark_video_generator/serve.py", "api/_lib.py"):
        tree = ast.parse((ROOT / rel).read_text(encoding="utf-8"))
        for node in ast.walk(tree):
            if isinstance(node, (ast.FunctionDef, ast.AsyncFunctionDef)):
                span = (node.end_lineno or node.lineno) - node.lineno + 1
                assert span <= 150, f"{rel}:{node.name} tem {span} linhas (máx. 150)"


def test_api_env_status_sem_chaves_e_sem_vazar_segredos(tmp_path, monkeypatch):
    proj = _isolate_serve_workspace(monkeypatch, tmp_path)
    _clear_provider_env(monkeypatch)

    server, base = _start_server()
    try:
        status, raw, _ = _get(base, "/api/env-status")
        assert status == 200
        data = json.loads(raw.decode("utf-8"))
        assert data["ok"] is True
        assert data["mode"] == "local"
        assert data["env_file_present"] is False
        assert data["ready_for_full_production"] is False
        assert "ELEVENLABS_API_KEY" in data["missing_for_full_production"]
        assert "GOOGLE_API_KEY" in data["missing_for_full_production"]
        assert set(data["providers"]) >= {"elevenlabs", "google_tts", "google_imagen", "google_veo", "piper_tts"}
        assert "ffmpeg" in data["tools"]

        # Com .env simulado: atualiza prontidão e nunca vaza os segredos (V02)
        secret_el = "segredo-simulado-el-001"
        secret_voice = "voz-simulada-002"
        secret_gg = "segredo-simulado-gg-003"
        (proj / ".env").write_text(
            "ELEVENLABS_API_KEY=" + secret_el + "\n"
            + "ELEVENLABS_VOICE_ID=" + secret_voice + "\n"
            + "GOOGLE_API_KEY=" + secret_gg + "\n",
            encoding="utf-8",
        )
        status2, raw2, _ = _get(base, "/api/env-status")
        assert status2 == 200
        text2 = raw2.decode("utf-8")
        data2 = json.loads(text2)
        assert data2["env_file_present"] is True
        assert data2["providers"]["elevenlabs"]["configured"] is True
        assert data2["providers"]["google_tts"]["configured"] is True
        assert data2["providers"]["google_imagen"]["configured"] is True
        for secret in (secret_el, secret_voice, secret_gg):
            assert secret not in text2
    finally:
        server.shutdown()


def test_api_brief_fallback_approve_false_e_approve_true(tmp_path, monkeypatch):
    proj = _isolate_serve_workspace(monkeypatch, tmp_path)
    _clear_provider_env(monkeypatch)
    monkeypatch.setenv("DARK_ENGINE_ROOT", str(tmp_path / "motor-ausente"))

    server, base = _start_server()
    try:
        base_payload = {
            "niche": "historia",
            "topic": "A biblioteca de Alexandria na pratica",
            "thesis": "O declinio de uma instituicao cientifica costuma ser gradual, nao um evento unico.",
            "insights": "Fontes antigas divergem sobre a data exata\nCortes de financiamento pesaram mais\nCopias em outros centros preservaram parte do acervo",
            "audience": "adultos curiosos",
            "duration_min": 5,
            "video_type": "long",
            "structure": "tese-antitese",
        }
        status_block, blocked = _post_json(base, "/api/brief", {**base_payload, "approve": False})
        assert status_block == 200
        assert blocked["approved"] is False
        assert len(blocked["compliance"]) == 16
        assert "Y10" in (blocked.get("note") or "")
        assert blocked["artifacts"] == []

        status_ok, approved = _post_json(base, "/api/brief", {**base_payload, "approve": True})
        assert status_ok == 200
        assert approved["ok"] is True
        assert approved["approved"] is True
        assert "prompt-pack.json" in approved["artifacts"]

        pack_file = proj / approved["out_dir"] / "prompt-pack.json"
        assert pack_file.is_file()
        pack_data = json.loads(pack_file.read_text(encoding="utf-8"))
        assert validate_pack(PromptPack.from_dict(pack_data)) == []

        # find_packs() e list_library() enxergam o roteiro exportado
        packs = serve.find_packs()
        assert any(p["path"].endswith("prompt-pack.json") for p in packs)
        lib = serve.list_library()
        assert any(item["name"].startswith("ui/roteiro-") for item in lib)
    finally:
        server.shutdown()


def test_find_packs_inclui_prova_shorts_e_retimado(tmp_path, monkeypatch):
    packs_real = serve.find_packs()
    paths_real = {p["path"] for p in packs_real}
    assert "examples/prompt-pack-exemplo.json" in paths_real
    assert "examples/prova-shorts-pack.json" in paths_real

    proj = _isolate_serve_workspace(monkeypatch, tmp_path)
    sample = json.loads((proj / "examples" / "prova-shorts-pack.json").read_text(encoding="utf-8"))
    retime_dir = proj / "out" / "retime-teste"
    retime_dir.mkdir(parents=True)
    (retime_dir / "prompt-pack-retimado.json").write_text(json.dumps(sample), encoding="utf-8")

    found = {p["path"] for p in serve.find_packs()}
    assert "examples/prova-shorts-pack.json" in found
    assert "out/retime-teste/prompt-pack-retimado.json" in found


def test_api_narrate_dry_run_approve_sem_chave_e_com_stub(tmp_path, monkeypatch):
    proj = _isolate_serve_workspace(monkeypatch, tmp_path)
    _clear_provider_env(monkeypatch)

    server, base = _start_server()
    try:
        # 1) dry-run sem chaves
        status_dry, dry = _post_json(base, "/api/narrate", {
            "pack": "examples/prova-shorts-pack.json",
            "provider": "auto",
            "scene": None,
            "approve": False,
        })
        assert status_dry == 200
        assert dry["ok"] is True
        assert dry["dry_run"] is True
        assert dry["produced"] is False
        assert dry["files"] == []
        assert "gerado" not in json.dumps(dry, ensure_ascii=False).lower()
        assert (proj / dry["out_dir"] / "narrate-plan.json").is_file()

        # 2) approve=True sem chave -> HTTP 400 honesto instruindo .env
        status_err, err = _post_json(base, "/api/narrate", {
            "pack": "examples/prova-shorts-pack.json",
            "provider": "auto",
            "scene": None,
            "approve": True,
        })
        assert status_err == 400
        assert err["ok"] is False
        assert ".env" in err["error"]
        assert "ELEVENLABS_API_KEY" in err["missing_env_vars"]

        # 3) approve=True com stub de provedor -> produz mp3 e audio_url servível
        mp3_bytes = _make_mp3_bytes(tmp_path, "stub-narr", duration_sec=0.6)
        reg = ProviderRegistry()
        reg.register(_StubAudioProvider(mp3_bytes))
        monkeypatch.setattr(
            "dark_video_generator.providers.registry.default_registry",
            lambda *a, **kw: reg,
        )
        status_ok, ok_res = _post_json(base, "/api/narrate", {
            "pack": "examples/prova-shorts-pack.json",
            "provider": "auto",
            "scene": 1,
            "approve": True,
        })
        assert status_ok == 200
        assert ok_res["ok"] is True
        assert ok_res["produced"] is True
        assert len(ok_res["files"]) == 1
        audio_url = ok_res["files"][0]["audio_url"]
        assert audio_url.startswith("/files/out/ui/narracao-")
        f_status, _, f_hdrs = _get(base, audio_url)
        assert f_status == 200
        assert f_hdrs.get("Content-Type") == "audio/mpeg"
    finally:
        server.shutdown()


def test_api_produce_dry_run_bloqueio_motion_map_e_render_mp4(tmp_path, monkeypatch):
    proj = _isolate_serve_workspace(monkeypatch, tmp_path)
    _clear_provider_env(monkeypatch)

    server, base = _start_server()
    try:
        # 1) dry-run sem approve
        status_dry, dry = _post_json(base, "/api/produce", {
            "pack": "examples/prova-shorts-pack.json",
            "style": "documentary-illustrated",
            "provider": "auto",
            "approve": False,
            "approve_motion_map": False,
            "preview_only": False,
            "max_video_clips": 0,
            "with_shorts": False,
        })
        assert status_dry == 200
        assert dry["ok"] is True
        assert dry["dry_run"] is True
        assert dry["produced"] is False
        assert dry["rendered"] is False
        assert dry["video_url"] is None
        assert "gerado" not in json.dumps(dry, ensure_ascii=False).lower()
        assert (proj / dry["out_dir"] / "produce-plan.json").is_file()

        # 2) approve=True sem approve_motion_map -> HTTP 400 + blocked: True
        status_mm, blocked = _post_json(base, "/api/produce", {
            "pack": "examples/prova-shorts-pack.json",
            "style": "documentary-illustrated",
            "provider": "auto",
            "approve": True,
            "approve_motion_map": False,
            "preview_only": False,
            "max_video_clips": 0,
            "with_shorts": False,
        })
        assert status_mm == 400
        assert blocked["ok"] is False
        assert blocked["blocked"] is True
        assert "V09" in blocked["error"]

        # 3) approve=True + approve_motion_map=True sem chaves -> HTTP 400 instruindo .env
        status_nokey, nokey = _post_json(base, "/api/produce", {
            "pack": "examples/prova-shorts-pack.json",
            "style": "documentary-illustrated",
            "provider": "auto",
            "approve": True,
            "approve_motion_map": True,
            "preview_only": False,
            "max_video_clips": 0,
            "with_shorts": False,
        })
        assert status_nokey == 400
        assert nokey["ok"] is False
        assert ".env" in nokey["error"]
        assert "ELEVENLABS_API_KEY" in nokey["missing_env_vars"]

        # 4) approve=True + approve_motion_map=True com stubs reais -> renderiza MP4 e serve em /files/
        reg = ProviderRegistry()
        reg.register(_StubAudioProvider(_make_mp3_bytes(tmp_path, "prod", duration_sec=0.6)))
        reg.register(_StubImageProvider(_make_png_bytes()))
        monkeypatch.setattr(
            "dark_video_generator.stages.produce.default_registry",
            lambda *a, **kw: reg,
        )
        status_ok, prod = _post_json(base, "/api/produce", {
            "pack": "examples/prova-shorts-pack.json",
            "style": "documentary-illustrated",
            "provider": "auto",
            "approve": True,
            "approve_motion_map": True,
            "preview_only": False,
            "max_video_clips": 0,
            "with_shorts": False,
        })
        assert status_ok == 200
        assert prod["ok"] is True
        assert prod["rendered"] is True
        assert prod["video_url"].startswith("/files/out/ui/producao-")
        assert prod["video_url"].endswith("/final/video_final.mp4")

        v_status, v_bytes, v_hdrs = _get(base, prod["video_url"])
        assert v_status == 200
        assert v_hdrs.get("Content-Type") == "video/mp4"
        assert len(v_bytes) > 0

        l_status, l_raw, _ = _get(base, "/api/library")
        assert l_status == 200
        lib_items = json.loads(l_raw.decode("utf-8"))["items"]
        assert any(i["name"].startswith("ui/producao-") and i["kind"] == "vídeo (mp4)" for i in lib_items)
    finally:
        server.shutdown()


def test_get_files_content_types_list_library_e_bloqueio_dotenv(tmp_path, monkeypatch):
    proj = _isolate_serve_workspace(monkeypatch, tmp_path)
    (proj / ".env").write_text("ELEVENLABS_API_KEY=SUA_CHAVE_ELEVENLABS_AQUI\n", encoding="utf-8")

    sample_dir = proj / "out" / "projeto-midia"
    sample_dir.mkdir(parents=True)
    ui_video_dir = proj / "out" / "ui" / "producao-teste" / "final"
    ui_video_dir.mkdir(parents=True)
    (ui_video_dir / "video_final.mp4").write_bytes(b"fake-mp4")
    ui_ignored = proj / "out" / "ui" / "plano-temporario"
    ui_ignored.mkdir(parents=True)
    (ui_ignored / "storyboard.md").write_text("# plano\n", encoding="utf-8")

    expected = {
        "demo.mp4": "video/mp4",
        "voz.mp3": "audio/mpeg",
        "voz.wav": "audio/wav",
        "quadro.png": "image/png",
        "foto.jpg": "image/jpeg",
        "capa.jpeg": "image/jpeg",
        "dados.json": "application/json; charset=utf-8",
        "notas.md": "text/plain; charset=utf-8",
        "legenda.srt": "text/plain; charset=utf-8",
        "info.txt": "text/plain; charset=utf-8",
        "script.sh": "text/plain; charset=utf-8",
        "caps.ffmetadata": "text/plain; charset=utf-8",
        "outro.bin": "application/octet-stream",
    }
    for fname in expected:
        (sample_dir / fname).write_bytes(b"conteudo")

    lib = serve.list_library()
    names = {item["name"] for item in lib}
    assert "projeto-midia" in names
    assert "ui/producao-teste" in names
    assert "ui/plano-temporario" not in names

    server, base = _start_server()
    try:
        for fname, mime in expected.items():
            st, _, hdrs = _get(base, f"/files/out/projeto-midia/{fname}")
            assert st == 200
            assert hdrs.get("Content-Type") == mime, f"MIME incorreto para {fname}: {hdrs.get('Content-Type')}"

        st_ui, _, hdrs_ui = _get(base, "/files/out/ui/producao-teste/final/video_final.mp4")
        assert st_ui == 200
        assert hdrs_ui.get("Content-Type") == "video/mp4"

        # V02: .env nunca é servido por /files/
        st_env, _, _ = _get(base, "/files/.env")
        assert st_env in (403, 404)
    finally:
        server.shutdown()


def test_vercel_api_lib_v05():
    st_env, env_data = vercel_lib.handle("GET", "/api/env-status")
    assert st_env == 200
    assert env_data["ok"] is True
    assert env_data["mode"] == "vercel"
    assert env_data["ready_for_full_production"] is False
    assert "EXECUCAO_LOCAL_NECESSARIA" in env_data["missing_for_full_production"]

    st_nar, nar_data = vercel_lib.handle("POST", "/api/narrate", body={"pack": "examples/prova-shorts-pack.json"})
    assert st_nar == 501
    assert nar_data["ok"] is False

    st_prod, prod_data = vercel_lib.handle("POST", "/api/produce", body={"pack": "examples/prova-shorts-pack.json"})
    assert st_prod == 501
    assert prod_data["ok"] is False

    st_plan, plan_data = vercel_lib.handle(
        "POST",
        "/api/plan",
        body={"pack": "examples/prova-shorts-pack.json", "style": "documentary-illustrated"},
    )
    assert st_plan == 200
    assert plan_data["ok"] is True


def test_ui_html_js_css_v05():
    html = (ROOT / "web" / "index.html").read_text(encoding="utf-8")
    js = (ROOT / "web" / "app.js").read_text(encoding="utf-8")
    css = (ROOT / "web" / "styles.css").read_text(encoding="utf-8")

    for snippet in (
        "Prontidão do ambiente (.env)",
        'id="video-approve-motion"',
        "Aprovar motion map (V09)",
        'id="video-preview-only"',
        "Só prévia 3 cenas (V14)",
        'id="video-narrate-btn"',
        "Narrar (áudio)",
        'id="video-produce-btn"',
        "Produzir vídeo (MP4)",
    ):
        assert snippet in html, f"Esperado no HTML: {snippet}"

    for js_snippet in ("/api/env-status", "/api/narrate", "/api/produce", "<video controls", "<audio controls"):
        assert js_snippet in js, f"Esperado no JS: {js_snippet}"

    assert ".env-grid" in css
    assert ".video-player" in css
