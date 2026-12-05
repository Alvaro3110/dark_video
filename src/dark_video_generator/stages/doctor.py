"""Estágio de diagnóstico — verifica ambiente, provedores e ferramentas.

Inspeciona `.env`, variáveis de ambiente, `config/providers.yaml`,
ferramentas externas (ffmpeg, ffprobe, pdftoppm, node, playwright-core,
chromium, faster-whisper), pacotes Python e motor de roteiro.

Regra de segurança (V02): nenhum valor de chave de API ou segredo é
armazenado no relatório retornado nem exibido na formatação.
"""

from __future__ import annotations

import importlib
import os
import shutil

from dark_video_generator.config import (
    ElevenLabsConfig,
    GoogleConfig,
    is_placeholder,
    load_env_file,
    load_providers_config,
)
from dark_video_generator.providers.registry import default_registry
from dark_video_generator.stages.hyperframes import (
    find_chromium,
    find_node,
    find_playwright_core,
)

NL = chr(10)


def _has_module(module_name: str) -> bool:
    try:
        importlib.import_module(module_name)
        return True
    except Exception:
        return False


def _load_merged_env(
    project_root: str,
    env_override: dict[str, str] | None = None,
) -> tuple[dict[str, str], bool]:
    env_path = os.path.join(project_root, ".env")
    env_present = os.path.isfile(env_path)
    env = dict(os.environ)
    env.update(load_env_file(env_path))
    if env_override:
        env.update(env_override)
    return env, env_present


def _load_providers_safe(project_root: str) -> dict:
    providers_path = os.path.join(project_root, "config", "providers.yaml")
    try:
        return load_providers_config(providers_path)
    except (FileNotFoundError, RuntimeError):
        return {}


def _check_tools() -> dict[str, bool]:
    return {
        "ffmpeg": bool(shutil.which("ffmpeg")),
        "ffprobe": bool(shutil.which("ffprobe")),
        "pdftoppm": bool(shutil.which("pdftoppm")),
        "node": bool(find_node()),
        "playwright_core": bool(find_playwright_core()),
        "chromium": bool(find_chromium()),
        "faster_whisper": _has_module("faster_whisper"),
    }


def _check_python_packages() -> dict[str, bool]:
    return {
        "pyyaml": _has_module("yaml"),
        "python_pptx": _has_module("pptx"),
        "pillow": _has_module("PIL"),
    }


def _find_dark_script_engine(project_root: str, env: dict[str, str]) -> bool:
    raw = (env.get("DARK_ENGINE_ROOT") or "").strip()
    candidate = raw if raw else os.path.join(os.path.dirname(os.path.abspath(project_root)), "dark-script-engine")
    return os.path.isdir(candidate)


def _collect_missing(
    el_cfg: ElevenLabsConfig,
    google_cfg: GoogleConfig,
    google_tts_ok: bool,
    piper_ok: bool,
    tools: dict[str, bool],
) -> tuple[list[str], list[str]]:
    recommended_env: list[str] = []
    if is_placeholder(el_cfg.api_key):
        recommended_env.append("ELEVENLABS_API_KEY")
    if is_placeholder(el_cfg.voice_id):
        recommended_env.append("ELEVENLABS_VOICE_ID")
    if not google_cfg.configured:
        recommended_env.append("GOOGLE_API_KEY")

    missing_full: list[str] = []
    has_alt_narration = piper_ok or google_tts_ok
    if not has_alt_narration:
        if is_placeholder(el_cfg.api_key):
            missing_full.append("ELEVENLABS_API_KEY")
        if is_placeholder(el_cfg.voice_id):
            missing_full.append("ELEVENLABS_VOICE_ID")
    if not google_cfg.configured:
        missing_full.append("GOOGLE_API_KEY")
    if not tools["ffmpeg"]:
        missing_full.append("ffmpeg")
    if not tools["ffprobe"]:
        missing_full.append("ffprobe")
    return missing_full, recommended_env


def check_environment(
    project_root: str,
    env_override: dict[str, str] | None = None,
) -> dict:
    """Diagnostica provedores, ferramentas, pacotes e prontidão do ambiente."""
    root = os.path.abspath(project_root)
    env, env_file_present = _load_merged_env(root, env_override)
    providers_yaml = _load_providers_safe(root)

    el_cfg = ElevenLabsConfig.from_env_and_yaml(env, providers_yaml)
    google_cfg = GoogleConfig.from_env(env)
    piper_model = (env.get("PIPER_VOICE_MODEL") or "").strip() or None
    registry = default_registry(el_cfg, google_cfg.api_key, piper_model)

    el_prov = registry.get("elevenlabs")
    gtts_prov = registry.get("google-tts")
    img_prov = registry.get("image")
    vid_prov = registry.get("video")
    piper_prov = registry.get("piper-tts")

    el_ok = bool(el_prov and el_prov.is_available())
    gtts_ok = bool(gtts_prov and gtts_prov.is_available())
    img_ok = bool(img_prov and img_prov.is_available())
    vid_ok = bool(vid_prov and vid_prov.is_available())
    piper_ok = bool(piper_model) and bool(piper_prov and piper_prov.is_available())

    tools = _check_tools()
    python_packages = _check_python_packages()
    dark_engine_found = _find_dark_script_engine(root, env)

    ready_for_narration = el_ok or gtts_ok or piper_ok
    ready_for_visuals = img_ok
    ready_for_render = tools["ffmpeg"] and tools["ffprobe"]
    ready_for_full = ready_for_narration and ready_for_visuals and ready_for_render
    missing_full, recommended_env = _collect_missing(
        el_cfg, google_cfg, gtts_ok, piper_ok, tools,
    )

    return {
        "env_file_present": env_file_present,
        "providers": {
            "elevenlabs": {
                "configured": el_ok,
                "model_id": el_cfg.model_id,
                "voice_configured": not is_placeholder(el_cfg.voice_id),
            },
            "google_tts": {
                "configured": gtts_ok,
                "voice": google_cfg.tts_voice,
            },
            "google_imagen": {
                "configured": img_ok,
                "model": google_cfg.imagen_model,
            },
            "google_veo": {
                "configured": vid_ok,
                "model": google_cfg.veo_model,
            },
            "piper_tts": {
                "configured": piper_ok,
            },
        },
        "tools": tools,
        "python_packages": python_packages,
        "dark_script_engine_found": dark_engine_found,
        "brief_fallback_available": True,
        "ready_for_narration": ready_for_narration,
        "ready_for_visuals": ready_for_visuals,
        "ready_for_render": ready_for_render,
        "ready_for_full_production": ready_for_full,
        "missing_for_full_production": missing_full,
        "recommended_env_vars": recommended_env,
    }


def _tag(ok: bool, false_label: str = "FALTA") -> str:
    return "OK" if ok else false_label


def _format_providers_section(providers: dict) -> list[str]:
    el = providers.get("elevenlabs", {})
    gtts = providers.get("google_tts", {})
    imagen = providers.get("google_imagen", {})
    veo = providers.get("google_veo", {})
    piper = providers.get("piper_tts", {})
    voz_el = "sim" if el.get("voice_configured") else "não"
    return [
        "Provedores:",
        f"  - [{_tag(bool(el.get('configured')))}] ElevenLabs "
        f"(modelo: {el.get('model_id', '')}, voz configurada: {voz_el})",
        f"  - [{_tag(bool(gtts.get('configured')))}] Google TTS "
        f"(voz: {gtts.get('voice', '')})",
        f"  - [{_tag(bool(imagen.get('configured')))}] Google Imagen "
        f"(modelo: {imagen.get('model', '')})",
        f"  - [{_tag(bool(veo.get('configured')))}] Google Veo "
        f"(modelo: {veo.get('model', '')})",
        f"  - [{_tag(bool(piper.get('configured')), 'OPCIONAL')}] Piper TTS local "
        "(sem chave; defina PIPER_VOICE_MODEL)",
    ]


def _format_tools_and_packages(report: dict) -> list[str]:
    tools = report.get("tools", {})
    pkgs = report.get("python_packages", {})
    optional_tools = {"pdftoppm", "node", "playwright_core", "chromium", "faster_whisper"}
    lines = ["Ferramentas externas:"]
    for name in ("ffmpeg", "ffprobe", "pdftoppm", "node", "playwright_core", "chromium", "faster_whisper"):
        ok = bool(tools.get(name))
        label = "OPCIONAL" if name in optional_tools else "FALTA"
        lines.append(f"  - [{_tag(ok, label)}] {name}")
    lines.append("")
    lines.append("Pacotes Python:")
    for name in ("pyyaml", "python_pptx", "pillow"):
        lines.append(f"  - [{_tag(bool(pkgs.get(name)))}] {name}")
    return lines


def format_doctor_report(report: dict) -> str:
    """Formata o diagnóstico em relatório pt-BR amigável, sem expor segredos."""
    env_present = bool(report.get("env_file_present"))
    missing = list(report.get("missing_for_full_production") or [])
    recommended = list(report.get("recommended_env_vars") or [])
    engine_ext = bool(report.get("dark_script_engine_found"))
    fallback_ok = bool(report.get("brief_fallback_available", True))

    lines = [
        "Diagnóstico de ambiente — Gerador de Vídeo Dark",
        f"Arquivo .env: {'encontrado' if env_present else 'ausente (copie com: cp .env.example .env)'}",
        "",
    ]
    lines.extend(_format_providers_section(report.get("providers", {})))
    lines.append("")
    lines.extend(_format_tools_and_packages(report))
    lines.extend([
        "",
        "Motor de roteiro (brief):",
        f"  - dark-script-engine externo: {'encontrado' if engine_ext else 'não encontrado'}",
        f"  - motor embutido (fallback): {'disponível' if fallback_ok else 'indisponível'}",
        "",
        "Veredito de prontidão:",
        f"  - Narração: {'PRONTO' if report.get('ready_for_narration') else 'PENDENTE'}",
        f"  - Visuais: {'PRONTO' if report.get('ready_for_visuals') else 'PENDENTE'}",
        f"  - Renderização (ffmpeg + ffprobe): {'PRONTO' if report.get('ready_for_render') else 'PENDENTE'}",
        f"  - Produção completa: {'PRONTO' if report.get('ready_for_full_production') else 'INCOMPLETO'}",
    ])
    if missing:
        lines.append(f"Pendências para produção completa: {', '.join(missing)}")
    if recommended:
        lines.append(f"Variáveis recomendadas no .env: {', '.join(recommended)}")
    if not env_present or missing or recommended:
        lines.extend([
            "",
            "Como configurar o .env (nunca versione nem exponha chaves no código):",
            "  1. cp .env.example .env",
            "  2. Preencha no arquivo .env as variáveis: ELEVENLABS_API_KEY, ELEVENLABS_VOICE_ID e GOOGLE_API_KEY.",
            "  3. Rode novamente o diagnóstico para confirmar a prontidão.",
        ])
    return NL.join(lines)
