"""Estágio — execução da narração cena a cena (ElevenLabs, Google TTS ou Piper).

Planeja chunks por cena reutilizando ``stages/narration.py`` (máx. 2.500
caracteres por chunk, sem misturar cenas), estima custo a partir de
``config/providers.yaml`` ou ``GoogleTTSProvider`` (nunca taxas fixas) e
aplica dry-run honesto por padrão (V09/V10/V17). Com ``--approve`` e
provedor disponível, sintetiza um áudio por cena, concatena múltiplos
chunks com ffmpeg e mede a duração real com ffprobe. Ver ``specs/NARRATE.md``.
"""

from __future__ import annotations

import json
import os
import subprocess
import tempfile
from dataclasses import dataclass

from dark_video_generator.config import ElevenLabsConfig
from dark_video_generator.models import NarrationChunk, PromptPack
from dark_video_generator.observability.cost import estimate_elevenlabs_cost
from dark_video_generator.observability.cost_ledger import LedgerEntry, append_entry, utcnow_iso
from dark_video_generator.providers.google_tts import GoogleTTSProvider
from dark_video_generator.providers.registry import ProviderRegistry
from dark_video_generator.stages.narration import chunk_narration
from dark_video_generator.stages.word_srt import ffprobe_duration

NL = chr(10)
VALID_NAMINGS = ("muse", "legacy")
VALID_PROVIDERS = ("auto", "elevenlabs", "google-tts", "piper")


@dataclass
class SceneNarrationPlan:
    scene_index: int
    scene_number: int
    filename: str
    chunks: list[NarrationChunk]
    char_count: int
    estimated_sec: float


@dataclass
class NarrationExecutionPlan:
    title: str
    provider_name: str
    model_id: str
    voice_id: str
    scenes: list[SceneNarrationPlan]
    total_chars: int
    total_chunks: int
    estimated_sec: float
    estimated_cost_usd: float
    budget_usd: float
    budget_exceeded: bool
    verified_at: str


def scene_audio_filename(
    scene_number: int,
    *,
    provider_name: str,
    naming: str = "muse",
) -> str:
    """Devolve o nome do arquivo de áudio da cena (muse ou legacy)."""
    if naming not in VALID_NAMINGS:
        raise ValueError(
            f"padrão de nome inválido: '{naming}' (válidos: {', '.join(VALID_NAMINGS)})"
        )
    if isinstance(scene_number, bool) or scene_number < 1:
        raise ValueError(f"número de cena inválido: {scene_number} (precisa ser >= 1)")
    ext = "wav" if provider_name == "piper-tts" else "mp3"
    if naming == "muse":
        return f"narracao-cena{scene_number:02d}.{ext}"
    return f"narracao_{scene_number:02d}.{ext}"


def resolve_narration_provider(
    requested: str,
    registry: ProviderRegistry,
) -> tuple[str, object | None]:
    """Seleciona o provedor de narração disponível conforme pedido."""
    if requested not in VALID_PROVIDERS:
        raise ValueError(
            f"provedor inválido: '{requested}' (válidos: {', '.join(VALID_PROVIDERS)})"
        )
    if requested == "auto":
        for candidate in ("elevenlabs", "google-tts", "piper-tts"):
            provider = registry.get(candidate)
            if provider is not None and provider.is_available():
                return (candidate, provider)
        return ("none", None)
    target_name = "piper-tts" if requested == "piper" else requested
    provider = registry.get(target_name)
    return (target_name, provider if provider is not None and provider.is_available() else None)


def build_narration_plan(
    pack: PromptPack,
    *,
    provider_name: str,
    elevenlabs_config: ElevenLabsConfig,
    budget_usd: float = 5.0,
    scene_number: int | None = None,
    naming: str = "muse",
) -> NarrationExecutionPlan:
    """Constrói o plano de narração por cena, com estimativa de custo (V10/V17)."""
    if naming not in VALID_NAMINGS:
        raise ValueError(
            f"padrão de nome inválido: '{naming}' (válidos: {', '.join(VALID_NAMINGS)})"
        )
    scene_count = len(pack.scenes)
    if scene_number is not None:
        if isinstance(scene_number, bool) or not (1 <= scene_number <= scene_count):
            raise ValueError(f"cena inválida: {scene_number} (válidas: 1 a {scene_count})")
        target_indices = [scene_number - 1]
    else:
        target_indices = list(range(scene_count))

    all_chunks = chunk_narration(pack, elevenlabs_config)
    chunks_by_scene: dict[int, list[NarrationChunk]] = {}
    for chunk in all_chunks:
        chunks_by_scene.setdefault(chunk.scene_index, []).append(chunk)

    scenes: list[SceneNarrationPlan] = []
    for scene_index in target_indices:
        num = scene_index + 1
        scene_chunks = chunks_by_scene.get(scene_index, [])
        char_count = sum(c.char_count for c in scene_chunks)
        estimated_sec = round(sum(c.estimated_sec for c in scene_chunks), 1)
        filename = scene_audio_filename(num, provider_name=provider_name, naming=naming)
        scenes.append(
            SceneNarrationPlan(
                scene_index=scene_index,
                scene_number=num,
                filename=filename,
                chunks=scene_chunks,
                char_count=char_count,
                estimated_sec=estimated_sec,
            )
        )

    total_chars = sum(s.char_count for s in scenes)
    total_chunks = sum(len(s.chunks) for s in scenes)
    total_sec = round(sum(s.estimated_sec for s in scenes), 1)
    if provider_name == "piper-tts":
        estimated_cost_usd = 0.0
        model_id = "piper-tts"
        voice_id = os.environ.get("PIPER_VOICE_MODEL", "")
        verified_at = ""
    elif provider_name == "google-tts":
        estimated_cost_usd = GoogleTTSProvider().estimate_cost_usd(total_chars)
        model_id = "google-cloud-tts"
        voice_id = os.environ.get("GOOGLE_TTS_VOICE") or "pt-BR-Neural2-B"
        verified_at = ""
    else:
        cost = estimate_elevenlabs_cost(total_chars, elevenlabs_config)
        estimated_cost_usd = cost.cost_usd
        model_id = cost.model_id
        voice_id = elevenlabs_config.voice_id or ""
        verified_at = cost.verified_at

    return NarrationExecutionPlan(
        title=pack.title,
        provider_name=provider_name,
        model_id=model_id,
        voice_id=voice_id,
        scenes=scenes,
        total_chars=total_chars,
        total_chunks=total_chunks,
        estimated_sec=total_sec,
        estimated_cost_usd=estimated_cost_usd,
        budget_usd=float(budget_usd),
        budget_exceeded=estimated_cost_usd > float(budget_usd),
        verified_at=verified_at,
    )


def _chunk_to_dict(chunk: NarrationChunk) -> dict:
    return {
        "index": chunk.index,
        "scene_index": chunk.scene_index,
        "text": chunk.text,
        "char_count": chunk.char_count,
        "estimated_sec": chunk.estimated_sec,
        "start_sec": chunk.start_sec,
        "voice_id": chunk.voice_id,
        "model_id": chunk.model_id,
    }


def narration_plan_to_dict(plan: NarrationExecutionPlan) -> dict:
    """Serializa o plano de execução de narração em dicionário JSON."""
    return {
        "title": plan.title,
        "provider_name": plan.provider_name,
        "model_id": plan.model_id,
        "voice_id": plan.voice_id,
        "total_chars": plan.total_chars,
        "total_chunks": plan.total_chunks,
        "estimated_sec": plan.estimated_sec,
        "estimated_cost_usd": plan.estimated_cost_usd,
        "budget_usd": plan.budget_usd,
        "budget_exceeded": plan.budget_exceeded,
        "verified_at": plan.verified_at,
        "scenes": [
            {
                "scene_index": s.scene_index,
                "scene_number": s.scene_number,
                "filename": s.filename,
                "char_count": s.char_count,
                "estimated_sec": s.estimated_sec,
                "chunks": [_chunk_to_dict(c) for c in s.chunks],
            }
            for s in plan.scenes
        ],
    }


def narration_plan_to_markdown(plan: NarrationExecutionPlan, *, dry_run: bool = True) -> str:
    """Formata o plano de narração em Markdown legível (dry-run honesto)."""
    lines = [f"# Plano de narração — {plan.title}", ""]
    if dry_run:
        lines.append("Plano de narração (dry-run): nenhum áudio foi produzido.")
    else:
        lines.append("Execução aprovada (--approve): síntese autorizada (V09).")
    lines += [
        "",
        f"- Provedor: {plan.provider_name}",
        f"- Modelo: {plan.model_id or '(não definido)'}",
        f"- Voz (V04): {plan.voice_id or '(não configurada)'} — uma só voz de narrador por canal",
        f"- Cenas planejadas: {len(plan.scenes)} · Chunks: {plan.total_chunks} · Caracteres: {plan.total_chars}",
        f"- Duração estimada: {plan.estimated_sec:.1f} s ({plan.estimated_sec / 60:.1f} min)",
        f"- Custo estimado: US$ {plan.estimated_cost_usd:.2f} (orçamento V17: US$ {plan.budget_usd:.2f})",
    ]
    if plan.verified_at:
        lines.append(
            f"- Taxas verificadas em: {plan.verified_at} (conferir elevenlabs.io/pricing antes de produzir)"
        )
    if plan.budget_exceeded:
        lines.append(
            f"- V17: estimativa US$ {plan.estimated_cost_usd:.2f} acima do orçamento "
            f"US$ {plan.budget_usd:.2f} — execução real exige --approve."
        )
    lines.append("")
    for scene in plan.scenes:
        lines.append(f"## Cena {scene.scene_number:02d} — {scene.filename}")
        lines.append("")
        lines.append(
            f"- Caracteres: {scene.char_count} · Chunks: {len(scene.chunks)} · "
            f"Duração estimada: ~{scene.estimated_sec:.1f} s"
        )
        lines.append("")
        for idx, chunk in enumerate(scene.chunks, start=1):
            lines.append(
                f"### Chunk {idx} ({chunk.char_count} caracteres · ~{chunk.estimated_sec:.1f} s)"
            )
            lines.append("")
            lines.append(chunk.text)
            lines.append("")
    return NL.join(lines)


def _concat_audio_files(part_paths: list[str], final_path: str, scene_number: int) -> None:
    tmp_dir = os.path.dirname(part_paths[0])
    list_path = os.path.join(tmp_dir, "list.txt")
    with open(list_path, "w", encoding="utf-8") as f:
        for path in part_paths:
            escaped = os.path.abspath(path).replace("'", "'\\''")
            f.write(f"file '{escaped}'\n")
    try:
        result = subprocess.run(
            ["ffmpeg", "-y", "-v", "error", "-f", "concat", "-safe", "0", "-i", list_path, "-c", "copy", final_path],
            capture_output=True,
            text=True,
            timeout=300,
        )
    except FileNotFoundError as exc:
        raise RuntimeError(
            "ffmpeg não encontrado no PATH para concatenar chunks de áudio (V12)."
        ) from exc
    if result.returncode != 0 or not os.path.isfile(final_path):
        tail = (result.stderr or "").strip()[:300]
        raise RuntimeError(
            f"ffmpeg falhou ao concatenar áudio da cena {scene_number}: {tail or 'erro desconhecido'}"
        )


def _extract_audio_bytes(response: object, provider_name: str, scene_number: int) -> bytes:
    if not isinstance(response, dict):
        raise RuntimeError(
            f"provedor '{provider_name}' devolveu resposta inválida na cena {scene_number}"
        )
    audio = response.get("audio_bytes")
    if not isinstance(audio, (bytes, bytearray)) or not audio:
        raise RuntimeError(
            f"provedor '{provider_name}' não devolveu audio_bytes válidos na cena {scene_number}"
        )
    return bytes(audio)


def _synthesize_piper_scene(provider: object, scene: SceneNarrationPlan, final_path: str) -> None:
    if len(scene.chunks) == 1:
        provider.synthesize(scene.chunks[0].text, out_path=final_path)  # type: ignore[attr-defined]
        return
    with tempfile.TemporaryDirectory() as tmp_dir:
        part_paths: list[str] = []
        for idx, chunk in enumerate(scene.chunks):
            part_path = os.path.join(tmp_dir, f"part-{idx:03d}.wav")
            provider.synthesize(chunk.text, out_path=part_path)  # type: ignore[attr-defined]
            part_paths.append(part_path)
        _concat_audio_files(part_paths, final_path, scene.scene_number)


def _synthesize_audio_bytes_scene(
    provider: object,
    provider_name: str,
    scene: SceneNarrationPlan,
    final_path: str,
) -> None:
    if len(scene.chunks) == 1:
        resp = provider.synthesize(scene.chunks[0].text, dry_run=False)  # type: ignore[attr-defined]
        audio = _extract_audio_bytes(resp, provider_name, scene.scene_number)
        with open(final_path, "wb") as f:
            f.write(audio)
        return
    ext = os.path.splitext(scene.filename)[1] or ".mp3"
    with tempfile.TemporaryDirectory() as tmp_dir:
        part_paths: list[str] = []
        for idx, chunk in enumerate(scene.chunks):
            resp = provider.synthesize(chunk.text, dry_run=False)  # type: ignore[attr-defined]
            audio = _extract_audio_bytes(resp, provider_name, scene.scene_number)
            part_path = os.path.join(tmp_dir, f"part-{idx:03d}{ext}")
            with open(part_path, "wb") as f:
                f.write(audio)
            part_paths.append(part_path)
        _concat_audio_files(part_paths, final_path, scene.scene_number)


def _measure_audio(measure_fn, path: str) -> float | None:
    try:
        measured = measure_fn(path)
    except RuntimeError:
        return None
    if measured is None:
        return None
    return round(float(measured), 3)


def _record_ledger(ledger_path: str, plan: NarrationExecutionPlan, *, dry_run: bool) -> None:
    if plan.provider_name == "piper-tts":
        total_usd = 0.0
        unit_price = 0.0
        source = "local (piper-tts)"
    elif plan.provider_name == "google-tts":
        total_usd = plan.estimated_cost_usd
        unit_price = round(total_usd / plan.total_chars, 6) if plan.total_chars > 0 else 0.0
        source = "cloud.google.com/text-to-speech/pricing"
    else:
        total_usd = plan.estimated_cost_usd
        unit_price = round(total_usd / plan.total_chars, 6) if plan.total_chars > 0 else 0.0
        source = "elevenlabs.io/pricing"
    append_entry(
        ledger_path,
        LedgerEntry(
            ts=utcnow_iso(),
            video=plan.title,
            project="dark-video-generator",
            provider=plan.provider_name,
            item="narracao",
            quantity=float(plan.total_chars),
            unit="caracteres",
            unit_price_usd=unit_price,
            total_usd=total_usd,
            price_unverified=False,
            dry_run=dry_run,
            source=source,
            verified_at=plan.verified_at,
        ),
    )


def _check_provider_available(provider: object | None, provider_name: str) -> None:
    if provider is not None and provider.is_available():  # type: ignore[attr-defined]
        return
    if provider_name == "piper-tts":
        raise RuntimeError(
            "Provedor Piper indisponível: configure PIPER_VOICE_MODEL no .env "
            "ou ambiente com o caminho do modelo .onnx (ou configure ELEVENLABS_API_KEY "
            "e ELEVENLABS_VOICE_ID no .env, ou GOOGLE_API_KEY) — nenhum áudio foi produzido."
        )
    if provider_name == "google-tts":
        raise RuntimeError(
            "Provedor Google TTS indisponível: configure GOOGLE_API_KEY no .env "
            "(ou configure ELEVENLABS_API_KEY e ELEVENLABS_VOICE_ID para ElevenLabs, "
            "ou PIPER_VOICE_MODEL para Piper local) — nenhum áudio foi produzido."
        )
    raise RuntimeError(
        "Provedor de narração indisponível: configure ELEVENLABS_API_KEY e "
        "ELEVENLABS_VOICE_ID no .env (ElevenLabs), GOOGLE_API_KEY (Google TTS) "
        "ou PIPER_VOICE_MODEL com o caminho do modelo .onnx (Piper local) — "
        "nenhum áudio foi produzido."
    )


def synthesize_narration(
    plan: NarrationExecutionPlan,
    out_dir: str,
    *,
    provider: object | None,
    approve: bool = False,
    ledger_path: str | None = None,
    measure_fn=ffprobe_duration,
) -> dict:
    """Executa o plano de narração: dry-run sem --approve; síntese real com --approve."""
    os.makedirs(out_dir, exist_ok=True)
    plan_json_path = os.path.join(out_dir, "narrate-plan.json")
    plan_md_path = os.path.join(out_dir, "narrate-plan.md")
    with open(plan_json_path, "w", encoding="utf-8") as f:
        f.write(json.dumps(narration_plan_to_dict(plan), indent=2, ensure_ascii=False))
    with open(plan_md_path, "w", encoding="utf-8") as f:
        f.write(narration_plan_to_markdown(plan, dry_run=not approve))

    if not approve:
        if ledger_path:
            _record_ledger(ledger_path, plan, dry_run=True)
        return {
            "ok": True,
            "dry_run": True,
            "produced": False,
            "provider": plan.provider_name,
            "estimated_cost_usd": plan.estimated_cost_usd,
            "budget_exceeded": plan.budget_exceeded,
            "files": [],
            "plan_json": plan_json_path,
            "plan_md": plan_md_path,
        }

    _check_provider_available(provider, plan.provider_name)
    if not plan.scenes:
        raise ValueError("plano sem cenas para sintetizar")

    files: list[dict] = []
    for scene in plan.scenes:
        if not scene.chunks:
            raise ValueError(f"cena {scene.scene_number} sem texto para sintetizar")
        final_path = os.path.join(out_dir, scene.filename)
        if plan.provider_name == "piper-tts":
            _synthesize_piper_scene(provider, scene, final_path)  # type: ignore[arg-type]
        else:
            _synthesize_audio_bytes_scene(
                provider, plan.provider_name, scene, final_path  # type: ignore[arg-type]
            )
        files.append(
            {
                "scene_index": scene.scene_index,
                "scene_number": scene.scene_number,
                "filename": scene.filename,
                "path": final_path,
                "chunks": len(scene.chunks),
                "char_count": scene.char_count,
                "estimated_sec": scene.estimated_sec,
                "measured_sec": _measure_audio(measure_fn, final_path),
            }
        )

    if ledger_path:
        _record_ledger(ledger_path, plan, dry_run=False)

    report_json_path = os.path.join(out_dir, "narrate-report.json")
    report = {
        "ok": True,
        "dry_run": False,
        "produced": True,
        "title": plan.title,
        "provider": plan.provider_name,
        "model_id": plan.model_id,
        "voice_id": plan.voice_id,
        "total_chars": plan.total_chars,
        "total_chunks": plan.total_chunks,
        "estimated_sec": plan.estimated_sec,
        "estimated_cost_usd": plan.estimated_cost_usd,
        "budget_usd": plan.budget_usd,
        "budget_exceeded": plan.budget_exceeded,
        "files": files,
        "plan_json": plan_json_path,
        "plan_md": plan_md_path,
        "report_json": report_json_path,
    }
    with open(report_json_path, "w", encoding="utf-8") as f:
        f.write(json.dumps(report, indent=2, ensure_ascii=False))
    return report
