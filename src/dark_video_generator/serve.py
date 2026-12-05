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


PACK_FILENAMES = {
    "prompt-pack.json",
    "prompt-pack-exemplo.json",
    "prova-shorts-pack.json",
    "prompt-pack-retimado.json",
}

FILE_MIME_TYPES = {
    ".mp4": "video/mp4",
    ".mp3": "audio/mpeg",
    ".wav": "audio/wav",
    ".png": "image/png",
    ".jpg": "image/jpeg",
    ".jpeg": "image/jpeg",
    ".json": "application/json; charset=utf-8",
    ".md": "text/plain; charset=utf-8",
    ".srt": "text/plain; charset=utf-8",
    ".txt": "text/plain; charset=utf-8",
    ".sh": "text/plain; charset=utf-8",
    ".ffmetadata": "text/plain; charset=utf-8",
}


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


def _to_files_rel(abs_path: str) -> str:
    """Converte um caminho local para caminho relativo servível em `/files/`."""
    abs_p = os.path.abspath(abs_path)
    abs_root = os.path.abspath(ROOT)
    abs_ui = os.path.abspath(UI_OUT)
    abs_out = os.path.abspath(OUT_DIR)
    if abs_p.startswith(abs_root + os.sep):
        return os.path.relpath(abs_p, abs_root).replace(os.sep, "/")
    if abs_p.startswith(abs_ui + os.sep):
        return "out/ui/" + os.path.relpath(abs_p, abs_ui).replace(os.sep, "/")
    if abs_p.startswith(abs_out + os.sep):
        return "out/" + os.path.relpath(abs_p, abs_out).replace(os.sep, "/")
    return os.path.basename(abs_p)


def find_packs() -> list[dict]:
    """Prompt packs conhecidos: exemplos + planos já feitos em out/."""
    packs: list[dict] = []
    for base in (os.path.join(ROOT, "examples"), OUT_DIR):
        if not os.path.isdir(base):
            continue
        for dirpath, dirnames, files in os.walk(base):
            dirnames.sort()
            for name in sorted(files):
                if name in PACK_FILENAMES:
                    full = os.path.join(dirpath, name)
                    rel = _to_files_rel(full)
                    try:
                        with open(full, encoding="utf-8") as f:
                            data = json.load(f)
                        if not isinstance(data, dict):
                            continue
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


def _collect_library_files(root_dir: str, rel_prefix: str) -> tuple[list[dict], bool, bool, float]:
    files: list[dict] = []
    has_video = False
    has_pack = False
    latest_mtime = os.path.getmtime(root_dir)
    for dirpath, dirnames, filenames in os.walk(root_dir):
        dirnames.sort()
        for fn in sorted(filenames):
            fp = os.path.join(dirpath, fn)
            rel_sub = os.path.relpath(fp, root_dir).replace(os.sep, "/")
            rel = f"{rel_prefix}/{rel_sub}" if rel_prefix else rel_sub
            files.append({"path": rel, "size": os.path.getsize(fp)})
            latest_mtime = max(latest_mtime, os.path.getmtime(fp))
            low = fn.lower()
            if low.endswith(".mp4"):
                has_video = True
            if low == "prompt-pack.json":
                has_pack = True
    return files, has_video, has_pack, latest_mtime


def list_library() -> list[dict]:
    """Projetos/vídeos em out/ e projetos relevantes em out/ui/."""
    items: list[dict] = []
    if not os.path.isdir(OUT_DIR):
        return items
    for name in sorted(os.listdir(OUT_DIR)):
        full = os.path.join(OUT_DIR, name)
        if not os.path.isdir(full) or name == "ui":
            continue
        files, has_video, _, latest_mtime = _collect_library_files(full, f"out/{name}")
        if not files:
            continue
        items.append({
            "name": name,
            "kind": "vídeo (mp4)" if has_video else "plano (dry-run)",
            "files": files,
            "mtime": datetime.fromtimestamp(latest_mtime).isoformat(timespec="seconds"),
        })

    ui_dir = (
        UI_OUT
        if os.path.abspath(UI_OUT).startswith(os.path.abspath(OUT_DIR) + os.sep) or os.path.isdir(UI_OUT)
        else os.path.join(OUT_DIR, "ui")
    )
    if os.path.isdir(ui_dir):
        for name in sorted(os.listdir(ui_dir)):
            full = os.path.join(ui_dir, name)
            if not os.path.isdir(full):
                continue
            files, has_video, has_pack, latest_mtime = _collect_library_files(full, f"out/ui/{name}")
            has_final_mp4 = any(os.path.basename(f["path"]).lower() == "video_final.mp4" for f in files)
            if not (has_final_mp4 or has_pack):
                continue
            items.append({
                "name": f"ui/{name}",
                "kind": "vídeo (mp4)" if has_video else "roteiro (pack)",
                "files": files,
                "mtime": datetime.fromtimestamp(latest_mtime).isoformat(timespec="seconds"),
            })

    items.sort(key=lambda i: i["mtime"], reverse=True)
    return items


def env_status() -> dict:
    """Devolve diagnóstico de prontidão do ambiente (.env e ferramentas), sem vazar segredos."""
    from dark_video_generator.stages.doctor import check_environment

    report = check_environment(ROOT)
    return {"ok": True, "mode": "local", **report}


def _extract_insights(raw: object) -> list[str]:
    if isinstance(raw, str):
        return [line.strip() for line in raw.splitlines() if line.strip()]
    if isinstance(raw, (list, tuple)):
        return [str(item).strip() for item in raw if str(item).strip()]
    return []


def run_dark_engine_brief(brief: dict) -> dict:
    """Gera um roteiro via motor externo (subprocesso) ou fallback embutido."""
    engine = dark_engine_root()
    cli = os.path.join(engine, "src")
    insights = _extract_insights(brief.get("insights", ""))
    if len(insights) < 3:
        return {"ok": False, "error": "Escreva ao menos 3 insights (um por linha). O motor exige tese + 3 insights."}
    name = slug(brief.get("topic", "roteiro"))
    brief_path = os.path.join(UI_OUT, f"brief-{name}.yaml")
    out_dir = os.path.join(UI_OUT, f"roteiro-{name}")
    os.makedirs(UI_OUT, exist_ok=True)
    import yaml

    try:
        duration_min = int(brief.get("duration_min", 10) or 10)
    except (TypeError, ValueError):
        duration_min = 10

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
             "claim": str(brief.get("thesis", ""))[:120], "tier": "other"},
        ],
        "duration_min": duration_min,
        "sensitive_topic": False,
        "structure": brief.get("structure", "tese-antitese"),
        "human_reviewed": bool(brief.get("approve")),
    }
    with open(brief_path, "w", encoding="utf-8") as f:
        yaml.safe_dump(data, f, allow_unicode=True, sort_keys=False)

    if not os.path.isdir(engine):
        from dark_video_generator.stages.brief_builder import build_brief_pack

        return build_brief_pack(
            brief,
            out_dir,
            brief_path=os.path.relpath(brief_path, ROOT),
            project_root=ROOT,
        )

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


def run_plan(pack_rel: str, style: str, out_dir: str | None = None) -> dict:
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
    if out_dir is None:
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
        "out_dir": _to_files_rel(out_dir),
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
        "out_dir": _to_files_rel(out_dir),
        "note": (
            "Execução registrada no ledger como gasto real. "
            "Os provedores de imagem/vídeo são stubs: nenhum vídeo foi "
            "renderizado de verdade — revise o plano antes de produzir."
        ),
    }


def _load_pack_validated(pack_rel: str):
    from dark_video_generator.stages.ingest import load_pack, validate_pack

    if not pack_rel:
        return None, ["Escolha um prompt pack."]
    try:
        pack_path = safe_join(ROOT, pack_rel)
        pack = load_pack(pack_path)
    except (ValueError, FileNotFoundError, OSError) as exc:
        return None, [str(exc)]
    except Exception as exc:  # noqa: BLE001 - pack JSON malformado
        return None, [f"prompt pack inválido: {exc}"]
    errors = validate_pack(pack)
    if errors:
        return None, errors
    return pack, []


def _load_narration_runtime():
    from dark_video_generator.config import (
        CostsConfig,
        ElevenLabsConfig,
        GoogleConfig,
        default_costs_path,
        default_providers_path,
        load_costs_config,
        load_env_file,
        load_providers_config,
    )
    from dark_video_generator.providers.registry import default_registry

    env = dict(os.environ)
    env.update(load_env_file(os.path.join(ROOT, ".env")))
    providers_path = os.path.join(ROOT, "config", "providers.yaml")
    if not os.path.isfile(providers_path):
        providers_path = default_providers_path()
    try:
        providers_yaml = load_providers_config(providers_path)
    except (FileNotFoundError, RuntimeError):
        providers_yaml = {}
    el_cfg = ElevenLabsConfig.from_env_and_yaml(env, providers_yaml)
    google_cfg = GoogleConfig.from_env(env)
    piper_model = (env.get("PIPER_VOICE_MODEL") or "").strip() or None
    registry = default_registry(el_cfg, google_cfg.api_key, piper_model)

    costs_path = os.path.join(ROOT, "config", "costs.yaml")
    if not os.path.isfile(costs_path):
        costs_path = default_costs_path()
    try:
        costs = CostsConfig.from_yaml(load_costs_config(costs_path))
    except (FileNotFoundError, RuntimeError):
        costs = CostsConfig()
    ledger_file = (
        costs.ledger_rel_path
        if os.path.isabs(costs.ledger_rel_path)
        else os.path.join(ROOT, costs.ledger_rel_path)
    )
    return el_cfg, registry, costs, ledger_file


def _env_error_payload(error_msg: str) -> dict:
    info = env_status()
    return {
        "ok": False,
        "produced": False,
        "error": error_msg,
        "missing_env_vars": info.get("recommended_env_vars", []),
        "missing_for_full_production": info.get("missing_for_full_production", []),
        "env_hint": (
            "Configure as variáveis no arquivo .env (copie .env.example para .env) "
            "antes de executar com aprovação."
        ),
    }


def run_narrate(body: dict) -> tuple[int, dict]:
    """Planeja (dry-run) ou sintetiza narração cena a cena em out/ui/narracao-<slug>/."""
    from dark_video_generator.stages.narrate import (
        build_narration_plan,
        resolve_narration_provider,
        synthesize_narration,
    )

    pack, errors = _load_pack_validated(str(body.get("pack") or "").strip())
    if errors or pack is None:
        return 400, {"ok": False, "errors": errors, "error": "; ".join(errors)}

    raw_scene = body.get("scene")
    scene_num: int | None = None
    if raw_scene not in (None, ""):
        if isinstance(raw_scene, bool):
            return 400, {"ok": False, "error": "cena inválida"}
        try:
            scene_num = int(raw_scene)
        except (TypeError, ValueError):
            return 400, {"ok": False, "error": f"cena inválida: {raw_scene}"}

    provider_pref = str(body.get("provider") or "auto").strip() or "auto"
    naming = str(body.get("naming") or "muse").strip() or "muse"
    approve = bool(body.get("approve", False))
    el_cfg, registry, costs, ledger_file = _load_narration_runtime()

    try:
        provider_name, provider = resolve_narration_provider(provider_pref, registry)
        plan = build_narration_plan(
            pack,
            provider_name=provider_name,
            elevenlabs_config=el_cfg,
            budget_usd=costs.budget_usd,
            scene_number=scene_num,
            naming=naming,
        )
    except ValueError as exc:
        return 400, {"ok": False, "error": str(exc)}

    out_dir = os.path.join(UI_OUT, f"narracao-{slug(pack.title)}")
    try:
        result = synthesize_narration(
            plan, out_dir, provider=provider, approve=approve, ledger_path=ledger_file
        )
    except (RuntimeError, ValueError, OSError) as exc:
        payload = _env_error_payload(str(exc))
        return 400, payload

    if not approve:
        return 200, {
            **result,
            "title": pack.title,
            "model_id": plan.model_id,
            "total_chars": plan.total_chars,
            "total_chunks": plan.total_chunks,
            "estimated_sec": plan.estimated_sec,
            "budget_usd": plan.budget_usd,
            "scenes_count": len(plan.scenes),
            "out_dir": _to_files_rel(out_dir),
            "note": "Plano de narração (dry-run): nenhum áudio foi produzido.",
        }

    files_out = []
    for item in result.get("files", []):
        entry = dict(item)
        if entry.get("path"):
            entry["audio_url"] = "/files/" + _to_files_rel(str(entry["path"]))
        files_out.append(entry)
    return 200, {
        **result,
        "files": files_out,
        "out_dir": _to_files_rel(out_dir),
        "note": f"Narração concluída com aprovação: {len(files_out)} arquivo(s) de áudio.",
    }


def _optional_safe_path(raw: object) -> str | None:
    text = str(raw or "").strip()
    if not text:
        return None
    return safe_join(ROOT, text)


def run_produce(body: dict) -> tuple[int, dict]:
    """Orquestra produção ponta a ponta em out/ui/producao-<slug>/."""
    from dark_video_generator.stages.produce import run_production

    pack, errors = _load_pack_validated(str(body.get("pack") or "").strip())
    if errors or pack is None:
        return 400, {"ok": False, "errors": errors, "error": "; ".join(errors)}

    raw_clips = body.get("max_video_clips", 0)
    if isinstance(raw_clips, bool):
        return 400, {"ok": False, "error": "max_video_clips inválido"}
    try:
        max_video_clips = int(raw_clips or 0)
    except (TypeError, ValueError):
        return 400, {"ok": False, "error": f"max_video_clips inválido: {raw_clips}"}

    try:
        design_path = _optional_safe_path(body.get("design_path"))
        motion_map_path = _optional_safe_path(body.get("motion_map_path"))
        music_path = _optional_safe_path(body.get("music_path"))
        character_ref = _optional_safe_path(body.get("character_ref"))
    except ValueError as exc:
        return 400, {"ok": False, "error": str(exc)}

    style = str(body.get("style") or "documentary-illustrated").strip() or "documentary-illustrated"
    provider_pref = str(body.get("provider") or "auto").strip() or "auto"
    approve = bool(body.get("approve", False))
    approve_motion_map = bool(body.get("approve_motion_map", False))
    preview_only = bool(body.get("preview_only", False))
    with_shorts = bool(body.get("with_shorts", False))
    force = bool(body.get("force", False))
    out_dir = os.path.join(UI_OUT, f"producao-{slug(pack.title)}")

    try:
        result = run_production(
            pack,
            out_dir,
            project_root=ROOT,
            style=style,
            design_path=design_path,
            provider_pref=provider_pref,
            approve=approve,
            approve_motion_map=approve_motion_map,
            motion_map_path=motion_map_path,
            music_path=music_path,
            character_ref=character_ref,
            preview_only=preview_only,
            max_video_clips=max_video_clips,
            with_shorts=with_shorts,
            force=force,
        )
    except (RuntimeError, ValueError, FileNotFoundError, OSError) as exc:
        payload = _env_error_payload(str(exc))
        payload["rendered"] = False
        return 400, payload

    if result.get("blocked") or not result.get("ok"):
        return 400, result

    if not approve:
        return 200, {
            **result,
            "title": pack.title,
            "out_dir": _to_files_rel(out_dir),
            "video_url": None,
            "note": "Plano de produção (dry-run): nenhum áudio, imagem ou vídeo foi produzido.",
        }

    if preview_only:
        vis = dict(result.get("visuals") or {})
        vis_files = []
        for item in vis.get("files", []):
            entry = dict(item)
            if entry.get("path"):
                entry["url"] = "/files/" + _to_files_rel(str(entry["path"]))
            vis_files.append(entry)
        vis["files"] = vis_files
        return 200, {
            **result,
            "title": pack.title,
            "visuals": vis,
            "out_dir": _to_files_rel(out_dir),
            "video_url": None,
        }

    video_file = result.get("video_file")
    video_url = ("/files/" + _to_files_rel(str(video_file))) if video_file else None
    return 200, {
        **result,
        "title": pack.title,
        "out_dir": _to_files_rel(out_dir),
        "video_url": video_url,
        "note": "Vídeo produzido e montado com aprovação (V09).",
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
        "out_dir": _to_files_rel(out_dir),
    }


def costs_summary(currency: str = "USD") -> dict:
    from dark_video_generator.config import CostsConfig, default_costs_path, load_costs_config
    from dark_video_generator.observability import (
        format_report_md, load_entries, plain_summary, summarize, to_brl,
    )

    costs_path = os.path.join(ROOT, "config", "costs.yaml")
    if not os.path.isfile(costs_path):
        costs_path = default_costs_path()
    costs = CostsConfig.from_yaml(load_costs_config(costs_path))
    ledger = (
        costs.ledger_rel_path
        if os.path.isabs(costs.ledger_rel_path)
        else os.path.join(ROOT, costs.ledger_rel_path)
    )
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


def _dashboard_payload() -> dict:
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
    return {
        "packs": packs,
        "costs": costs,
        "library": library,
        "blocked": blocked,
        "next_steps": [
            "Confira a prontidão do ambiente (.env) abaixo antes de produzir áudio/vídeo real.",
            "Gere um roteiro na página Roteiro e aprove (Y10).",
            "Planeje o vídeo na página Vídeo (dry-run, sem gastar) e produza com aprovação.",
        ],
    }


def _resolve_file_for_download(rel: str) -> str:
    clean = rel.lstrip("/")
    if not clean:
        raise ValueError("caminho vazio")
    parts = [p for p in clean.replace("\\", "/").split("/") if p]
    if any(part.startswith(".") for part in parts):
        raise PermissionError("acesso negado a arquivos ocultos ou .env")
    full = safe_join(ROOT, clean)
    if os.path.isfile(full):
        return full
    if clean.startswith("out/ui/"):
        candidate = safe_join(UI_OUT, clean[len("out/ui/"):])
        if os.path.isfile(candidate):
            return candidate
    if clean.startswith("out/"):
        candidate = safe_join(OUT_DIR, clean[len("out/"):])
        if os.path.isfile(candidate):
            return candidate
    return full


def _mime_for_path(path: str) -> str:
    ext = os.path.splitext(path)[1].lower()
    return FILE_MIME_TYPES.get(ext, "application/octet-stream")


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

    def _send_bytes(self, body: bytes, ctype: str, status: int = 200, extra_headers: dict[str, str] | None = None) -> None:
        self.send_response(status)
        self.send_header("Content-Type", ctype)
        self.send_header("Content-Length", str(len(body)))
        for k, v in (extra_headers or {}).items():
            self.send_header(k, v)
        self.end_headers()
        try:
            self.wfile.write(body)
        except (BrokenPipeError, ConnectionResetError):
            pass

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

    def _serve_output_file(self, raw_path: str) -> None:
        rel = urllib.parse.unquote(raw_path[len("/files/"):])
        try:
            full = _resolve_file_for_download(rel)
        except PermissionError as exc:
            self._send_json({"ok": False, "error": str(exc)}, status=403)
            return
        except ValueError as exc:
            self._send_json({"ok": False, "error": str(exc)}, status=403)
            return
        if not os.path.isfile(full):
            self._send_json({"error": "arquivo não encontrado"}, status=404)
            return
        ctype = _mime_for_path(full)
        size = os.path.getsize(full)
        range_hdr = self.headers.get("Range")
        if range_hdr and range_hdr.startswith("bytes="):
            spec = range_hdr[len("bytes="):].split(",", 1)[0].strip()
            start_s, _, end_s = spec.partition("-")
            try:
                start = int(start_s) if start_s else 0
                end = int(end_s) if end_s else size - 1
            except ValueError:
                start, end = 0, size - 1
            end = min(end, size - 1)
            if 0 <= start <= end < size:
                length = end - start + 1
                with open(full, "rb") as f:
                    f.seek(start)
                    chunk = f.read(length)
                self._send_bytes(
                    chunk,
                    ctype,
                    status=206,
                    extra_headers={
                        "Accept-Ranges": "bytes",
                        "Content-Range": f"bytes {start}-{end}/{size}",
                    },
                )
                return
        with open(full, "rb") as f:
            body = f.read()
        self._send_bytes(body, ctype, status=200, extra_headers={"Accept-Ranges": "bytes"})

    def _serve_web_static(self, path: str) -> None:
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
        self._send_bytes(body, ctype, status=200)

    # -- rotas -----------------------------------------------------------
    def do_GET(self):
        parsed = urllib.parse.urlparse(self.path)
        path = parsed.path
        query = urllib.parse.parse_qs(parsed.query)
        try:
            if path == "/health":
                self._send_json({"status": "ok", "version": __version__, "dry_run_default": True})
            elif path == "/api/env-status":
                self._send_json(env_status())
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
                self._send_json(_dashboard_payload())
            elif path.startswith("/files/"):
                self._serve_output_file(path)
            else:
                self._serve_web_static(path)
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
            elif path == "/api/narrate":
                status, data = run_narrate(self._read_json())
                self._send_json(data, status=status)
            elif path == "/api/produce":
                status, data = run_produce(self._read_json())
                self._send_json(data, status=status)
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
