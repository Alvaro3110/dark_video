"""Testes do estágio de geração de visuais cena a cena (v0.5.0)."""

from __future__ import annotations

import ast
import json
from pathlib import Path

import pytest

from dark_video_generator.models import PromptPack
from dark_video_generator.observability.cost_ledger import load_entries, summarize
from dark_video_generator.providers.base import BaseProvider
from dark_video_generator.stages.storyboard import build_storyboard
from dark_video_generator.stages.visuals_gen import (
    SceneVisualTask,
    VisualsExecutionPlan,
    build_visuals_plan,
    generate_visuals,
    visuals_plan_to_dict,
    visuals_plan_to_markdown,
)
from tests.conftest import make_pack_dict

ROOT = Path(__file__).resolve().parents[1]


class _StubImageProvider(BaseProvider):
    name = "image"

    def __init__(self, *, available: bool = True, payload: bytes = b"PNG-STUB") -> None:
        super().__init__(api_key="stub-key" if available else None)
        self._available = available
        self._payload = payload
        self.calls: list[dict] = []

    def is_available(self) -> bool:
        return self._available

    def estimate_cost_usd(self, char_count: int) -> float:
        return 0.0

    def synthesize(self, text: str, dry_run: bool = True, **kwargs) -> dict:
        self.calls.append({"prompt": text, "dry_run": dry_run, **kwargs})
        if dry_run:
            return {"status": "dry-run", "provider": self.name, "image_produced": False}
        return {
            "status": "ok",
            "provider": self.name,
            "image_produced": True,
            "image_bytes": self._payload,
        }


class _StubVideoProvider(BaseProvider):
    name = "video"

    def __init__(self, *, available: bool = True, payload: bytes = b"MP4-STUB") -> None:
        super().__init__(api_key="stub-key" if available else None)
        self._available = available
        self._payload = payload
        self.calls: list[dict] = []

    def is_available(self) -> bool:
        return self._available

    def estimate_cost_usd(self, char_count: int) -> float:
        return 0.0

    def synthesize(self, text: str, dry_run: bool = True, **kwargs) -> dict:
        self.calls.append({"prompt": text, "dry_run": dry_run, **kwargs})
        if dry_run:
            return {"status": "dry-run", "provider": self.name, "video_produced": False}
        return {
            "status": "ok",
            "provider": self.name,
            "video_produced": True,
            "video_bytes": self._payload,
        }


def _make_multi_scene_pack(
    durations: list[int] | None = None,
    *,
    video_type: str = "long",
) -> PromptPack:
    durs = durations or [2, 30, 45, 60]
    scenes = []
    cursor = 0
    for idx, dur in enumerate(durs):
        scenes.append(
            {
                "start_sec": cursor,
                "end_sec": cursor + dur,
                "narration": f"Narração da cena {idx + 1}.",
                "visual_direction": f"Ilustração da cena {idx + 1}.",
                "broll_prompts": [f"broll cena {idx + 1}"],
            }
        )
        cursor += dur
    data = make_pack_dict(
        video_type=video_type,
        aspect="9:16" if video_type == "shorts" else "16:9",
        duration_min=max(1, (cursor + 59) // 60),
        chapters=[{"time": "00:00", "title": "Início", "start_sec": 0}],
        scenes=scenes,
    )
    return PromptPack.from_dict(data)


def test_build_visuals_plan_padrao_e_shorts():
    long_pack = _make_multi_scene_pack([20, 30, 40])
    long_sb = build_storyboard(long_pack)
    plan = build_visuals_plan(long_pack, long_sb)

    assert isinstance(plan, VisualsExecutionPlan)
    assert plan.title == long_pack.title
    assert plan.style == "documentary-illustrated"
    assert plan.aspect_ratio == "16:9"
    assert plan.preview_only is False
    assert plan.max_video_clips == 0
    assert plan.character_ref is None
    assert len(plan.tasks) == 3
    for idx, task in enumerate(plan.tasks):
        assert isinstance(task, SceneVisualTask)
        assert task.scene_index == idx
        assert task.scene_number == idx + 1
        assert task.filename == f"cena{idx + 1:02d}.png"
        assert task.kind == "image"
        assert task.aspect_ratio == "16:9"
        assert task.duration_sec == 0

    shorts_pack = _make_multi_scene_pack([15, 20], video_type="shorts")
    shorts_plan = build_visuals_plan(shorts_pack, build_storyboard(shorts_pack), style="news-explainer")
    assert shorts_plan.aspect_ratio == "9:16"
    assert shorts_plan.style == "news-explainer"
    assert all(task.aspect_ratio == "9:16" for task in shorts_plan.tasks)


def test_v13_rejeita_max_video_clips_fora_da_faixa_e_limita_abertura_fecho():
    pack = _make_multi_scene_pack([2, 30, 45, 60])
    storyboard = build_storyboard(pack)

    for invalid in (-1, 3, 5, True):
        with pytest.raises(ValueError, match="V13"):
            build_visuals_plan(pack, storyboard, max_video_clips=invalid)

    plan_1 = build_visuals_plan(pack, storyboard, max_video_clips=1)
    assert [t.kind for t in plan_1.tasks] == ["video", "image", "image", "image"]
    assert plan_1.tasks[0].filename == "cena01.mp4"
    assert plan_1.tasks[0].duration_sec == 4  # clamp mínimo de 2s -> 4s
    assert plan_1.tasks[1].filename == "cena02.png"
    assert plan_1.tasks[1].duration_sec == 0

    plan_2 = build_visuals_plan(pack, storyboard, max_video_clips=2)
    assert [t.kind for t in plan_2.tasks] == ["video", "image", "image", "video"]
    assert [t.filename for t in plan_2.tasks] == [
        "cena01.mp4",
        "cena02.png",
        "cena03.png",
        "cena04.mp4",
    ]
    assert plan_2.tasks[0].duration_sec == 4
    assert plan_2.tasks[3].duration_sec == 8  # clamp máximo V13 de 60s -> 8s
    assert all(t.duration_sec <= 8 for t in plan_2.tasks if t.kind == "video")

    # Pack com apenas 1 cena mantém imagem mesmo com max_video_clips=2
    one_scene_pack = _make_multi_scene_pack([10])
    one_plan = build_visuals_plan(one_scene_pack, build_storyboard(one_scene_pack), max_video_clips=2)
    assert len(one_plan.tasks) == 1
    assert one_plan.tasks[0].kind == "image"
    assert one_plan.tasks[0].filename == "cena01.png"


def test_v14_preview_only_seleciona_ate_3_cenas_como_imagens():
    pack = _make_multi_scene_pack([15, 20, 25, 30, 35])
    storyboard = build_storyboard(pack)

    plan = build_visuals_plan(pack, storyboard, preview_only=True, max_video_clips=2)
    assert plan.preview_only is True
    assert len(plan.tasks) == 3
    assert [t.scene_number for t in plan.tasks] == [1, 2, 3]
    assert all(t.kind == "image" for t in plan.tasks)
    assert [t.filename for t in plan.tasks] == ["cena01.png", "cena02.png", "cena03.png"]


def test_v19_character_ref_incorpora_instrucao_quando_arquivo_existe(tmp_path):
    pack = _make_multi_scene_pack([15, 25])
    storyboard = build_storyboard(pack)

    # Vazio ou só espaços -> None
    plan_empty = build_visuals_plan(pack, storyboard, character_ref="   ")
    assert plan_empty.character_ref is None
    assert not plan_empty.tasks[0].prompt.startswith("Manter exatamente o mesmo personagem")

    # Caminho não existente -> registrado em plan.character_ref, sem prefixo
    missing = tmp_path / "inexistente.png"
    plan_missing = build_visuals_plan(pack, storyboard, character_ref=str(missing))
    assert plan_missing.character_ref == str(missing)
    assert not plan_missing.tasks[0].prompt.startswith("Manter exatamente o mesmo personagem")

    # Arquivo existente -> instrução no início de cada prompt
    ref_file = tmp_path / "personagem-ref.png"
    ref_file.write_bytes(b"PNG-REF-PERSONAGEM")
    plan_with_ref = build_visuals_plan(pack, storyboard, character_ref=str(ref_file))
    assert plan_with_ref.character_ref == str(ref_file)
    for task in plan_with_ref.tasks:
        assert task.prompt.startswith("Manter exatamente o mesmo personagem da referência")


def test_dry_run_honesto_nao_chama_provedor_nem_usa_gerado_e_grava_ledger(tmp_path):
    pack = _make_multi_scene_pack([10, 20, 30])
    plan = build_visuals_plan(pack, build_storyboard(pack), preview_only=True, max_video_clips=1)
    img_stub = _StubImageProvider(available=True)
    vid_stub = _StubVideoProvider(available=True)
    out_dir = tmp_path / "visuais-dry"
    ledger = tmp_path / "cost-ledger.jsonl"

    result = generate_visuals(
        plan,
        str(out_dir),
        image_provider=img_stub,
        video_provider=vid_stub,
        approve=False,
        ledger_path=str(ledger),
    )

    assert result["ok"] is True
    assert result["dry_run"] is True
    assert result["produced"] is False
    assert result["preview_only"] is True
    assert result["files"] == []
    assert img_stub.calls == []
    assert vid_stub.calls == []

    plan_md = Path(result["plan_md"]).read_text(encoding="utf-8")
    plan_json = json.loads(Path(result["plan_json"]).read_text(encoding="utf-8"))
    assert "Plano de visuais (dry-run): nenhuma imagem ou vídeo foi produzido." in plan_md
    assert "gerado" not in plan_md.lower()
    assert "gerado" not in json.dumps(plan_json, ensure_ascii=False).lower()
    assert "gerado" not in json.dumps(result, ensure_ascii=False).lower()
    assert plan_json == visuals_plan_to_dict(plan)
    assert not (out_dir / "cena01.png").exists()
    assert not (out_dir / "visuals-report.json").exists()

    md_approved = visuals_plan_to_markdown(plan, dry_run=False)
    assert "Plano de visuais (dry-run): nenhuma imagem ou vídeo foi produzido." not in md_approved
    assert "gerado" not in md_approved.lower()

    entries = load_entries(str(ledger))
    assert len(entries) == 1
    assert entries[0].provider == "image"
    assert entries[0].item == "visuais-plano"
    assert entries[0].quantity == 3.0
    assert entries[0].unit == "ativos"
    assert entries[0].unit_price_usd is None
    assert entries[0].total_usd == 0.0
    assert entries[0].price_unverified is True
    assert entries[0].dry_run is True
    assert summarize(entries)["total_real_usd"] == 0.0


def test_approve_sem_provedor_disponivel_falha_com_runtime_error(tmp_path):
    pack = _make_multi_scene_pack([6, 20, 8])
    storyboard = build_storyboard(pack)

    # Falta image_provider
    plan_img = build_visuals_plan(pack, storyboard, max_video_clips=0)
    with pytest.raises(RuntimeError, match="GOOGLE_API_KEY"):
        generate_visuals(
            plan_img,
            str(tmp_path / "sem-img"),
            image_provider=None,
            approve=True,
        )

    with pytest.raises(RuntimeError, match=r"GOOGLE_API_KEY.*\.env"):
        generate_visuals(
            plan_img,
            str(tmp_path / "img-indisp"),
            image_provider=_StubImageProvider(available=False),
            approve=True,
        )

    # Falta video_provider quando existe task "video"
    plan_vid = build_visuals_plan(pack, storyboard, max_video_clips=1)
    img_ok = _StubImageProvider(available=True)
    with pytest.raises(RuntimeError, match="GOOGLE_API_KEY"):
        generate_visuals(
            plan_vid,
            str(tmp_path / "sem-vid"),
            image_provider=img_ok,
            video_provider=None,
            approve=True,
        )
    assert img_ok.calls == []  # aborta antes de chamar qualquer provedor
    with pytest.raises(RuntimeError, match=r"GOOGLE_API_KEY.*\.env"):
        generate_visuals(
            plan_vid,
            str(tmp_path / "vid-indisp"),
            image_provider=img_ok,
            video_provider=_StubVideoProvider(available=False),
            approve=True,
        )


def test_approve_produz_imagens_videos_passa_v19_e_registra_ledger(tmp_path):
    ref_file = tmp_path / "personagem.png"
    ref_bytes = b"\x89PNG-PERSONAGEM-TRAVADO"
    ref_file.write_bytes(ref_bytes)

    pack = _make_multi_scene_pack([5, 20, 40, 7])
    storyboard = build_storyboard(pack)
    plan = build_visuals_plan(
        pack,
        storyboard,
        max_video_clips=2,
        character_ref=str(ref_file),
    )

    img_stub = _StubImageProvider(available=True, payload=b"PNG-DATA")
    vid_stub = _StubVideoProvider(available=True, payload=b"MP4-DATA")
    out_dir = tmp_path / "visuais-ok"
    ledger = tmp_path / "cost-ledger.jsonl"

    report = generate_visuals(
        plan,
        str(out_dir),
        image_provider=img_stub,
        video_provider=vid_stub,
        approve=True,
        ledger_path=str(ledger),
    )

    assert report["ok"] is True
    assert report["dry_run"] is False
    assert report["produced"] is True
    assert report["preview_only"] is False
    assert len(report["files"]) == 4
    assert len(img_stub.calls) == 2
    assert len(vid_stub.calls) == 2

    # V19: video_provider recebe image_bytes da referência e prompt com instrução
    for call in vid_stub.calls:
        assert call["dry_run"] is False
        assert call["aspect_ratio"] == "16:9"
        assert call["duration_sec"] <= 8
        assert call["image_bytes"] == ref_bytes
        assert call["prompt"].startswith("Manter exatamente o mesmo personagem da referência")

    assert (out_dir / "cena01.mp4").read_bytes() == b"MP4-DATA"
    assert (out_dir / "cena02.png").read_bytes() == b"PNG-DATA"
    assert (out_dir / "cena03.png").read_bytes() == b"PNG-DATA"
    assert (out_dir / "cena04.mp4").read_bytes() == b"MP4-DATA"
    assert all(item["reused"] is False and item["produced"] is True for item in report["files"])

    saved_report = json.loads(Path(report["report_json"]).read_text(encoding="utf-8"))
    assert saved_report == report

    entries = load_entries(str(ledger))
    assert len(entries) == 2
    assert all(e.dry_run is False and e.price_unverified is True and e.total_usd == 0.0 for e in entries)
    by_provider = {e.provider: e for e in entries}
    assert by_provider["image"].quantity == 2.0
    assert by_provider["video"].quantity == 2.0


def test_retomada_idempotente_e_force_true(tmp_path):
    pack = _make_multi_scene_pack([10, 20, 30])
    plan = build_visuals_plan(pack, build_storyboard(pack), max_video_clips=0)
    out_dir = tmp_path / "retomada"
    out_dir.mkdir(parents=True)
    # Pré-popula cena 1
    (out_dir / "cena01.png").write_bytes(b"EXISTENTE-01")

    img_stub = _StubImageProvider(available=True, payload=b"NOVA-IMAGEM")
    ledger = tmp_path / "cost-ledger.jsonl"

    # 1ª execução (force=False): pula cena 1 e produz cenas 2 e 3
    report1 = generate_visuals(
        plan,
        str(out_dir),
        image_provider=img_stub,
        approve=True,
        force=False,
        ledger_path=str(ledger),
    )
    assert report1["produced"] is True
    assert len(img_stub.calls) == 2
    assert (out_dir / "cena01.png").read_bytes() == b"EXISTENTE-01"
    assert (out_dir / "cena02.png").read_bytes() == b"NOVA-IMAGEM"
    assert (out_dir / "cena03.png").read_bytes() == b"NOVA-IMAGEM"
    assert report1["files"][0]["reused"] is True
    assert report1["files"][0]["produced"] is False
    assert report1["files"][1]["reused"] is False
    assert report1["files"][1]["produced"] is True
    assert report1["files"][2]["reused"] is False
    assert report1["files"][2]["produced"] is True

    entries_after_1 = load_entries(str(ledger))
    assert len(entries_after_1) == 1
    assert entries_after_1[0].quantity == 2.0

    # 2ª execução (force=False): tudo já existe -> 0 chamadas de API, produced=False
    img_stub_idle = _StubImageProvider(available=True, payload=b"OUTRA")
    report2 = generate_visuals(
        plan,
        str(out_dir),
        image_provider=img_stub_idle,
        approve=True,
        force=False,
        ledger_path=str(ledger),
    )
    assert img_stub_idle.calls == []
    assert report2["produced"] is False
    assert all(item["reused"] is True and item["produced"] is False for item in report2["files"])
    assert len(load_entries(str(ledger))) == 1  # nenhum novo ativo produzido

    # 3ª execução (force=True): força re-geração de todas as cenas
    img_stub_force = _StubImageProvider(available=True, payload=b"SOBRESCRITO")
    report3 = generate_visuals(
        plan,
        str(out_dir),
        image_provider=img_stub_force,
        approve=True,
        force=True,
        ledger_path=str(ledger),
    )
    assert len(img_stub_force.calls) == 3
    assert report3["produced"] is True
    assert all(item["reused"] is False and item["produced"] is True for item in report3["files"])
    assert (out_dir / "cena01.png").read_bytes() == b"SOBRESCRITO"

    entries_after_3 = load_entries(str(ledger))
    assert len(entries_after_3) == 2
    assert entries_after_3[1].quantity == 3.0


def test_integracao_com_image_e_video_provider_reais_mockados(tmp_path, monkeypatch):
    import base64
    import urllib.request

    from dark_video_generator.providers.image import ImageProvider
    from dark_video_generator.providers.video import VideoProvider

    class _FakeResp:
        def __init__(self, payload: dict) -> None:
            self._body = json.dumps(payload).encode("utf-8")

        def read(self) -> bytes:
            return self._body

        def __enter__(self):
            return self

        def __exit__(self, *_args) -> bool:
            return False

    seen_requests: list[dict] = []
    expected_png = b"\x89PNG-IMAGEN-REAL"
    expected_mp4 = b"\x00\x00\x00\x18ftypmp42-VEO-REAL"

    def _fake_urlopen(req, timeout=0):
        body = json.loads(req.data.decode("utf-8")) if req.data else None
        seen_requests.append({"url": req.full_url, "body": body})
        if ":predictLongRunning" in req.full_url:
            return _FakeResp({"name": "operations/op-vgen"})
        if "operations/op-vgen" in req.full_url:
            return _FakeResp(
                {
                    "name": "operations/op-vgen",
                    "done": True,
                    "response": {
                        "generateVideoResponse": {
                            "generatedSamples": [
                                {"video": {"bytesBase64Encoded": base64.b64encode(expected_mp4).decode("ascii")}}
                            ]
                        }
                    },
                }
            )
        return _FakeResp(
            {"predictions": [{"bytesBase64Encoded": base64.b64encode(expected_png).decode("ascii")}]}
        )

    monkeypatch.setattr(urllib.request, "urlopen", _fake_urlopen)

    ref_file = tmp_path / "ref.png"
    ref_bytes = b"REF-CHAR-123"
    ref_file.write_bytes(ref_bytes)

    pack = _make_multi_scene_pack([5, 25, 6])
    plan = build_visuals_plan(pack, build_storyboard(pack), max_video_clips=1, character_ref=str(ref_file))

    out_dir = tmp_path / "real-providers"
    report = generate_visuals(
        plan,
        str(out_dir),
        image_provider=ImageProvider(api_key="chave-teste-google"),
        video_provider=VideoProvider(api_key="chave-teste-google"),
        approve=True,
    )
    assert report["produced"] is True
    assert (out_dir / "cena01.mp4").read_bytes() == expected_mp4
    assert (out_dir / "cena02.png").read_bytes() == expected_png
    assert (out_dir / "cena03.png").read_bytes() == expected_png

    veo_req = next(r for r in seen_requests if ":predictLongRunning" in r["url"])
    assert veo_req["body"]["instances"][0]["image"]["bytesBase64Encoded"] == (
        base64.b64encode(ref_bytes).decode("ascii")
    )
    assert veo_req["body"]["parameters"]["durationSeconds"] == 5


def test_resposta_invalida_do_provedor_e_so_video_sem_image_provider(tmp_path):
    # 2 cenas com max_video_clips=2 -> nenhuma task image, image_provider=None permitido
    pack2 = _make_multi_scene_pack([6, 7])
    plan_only_video = build_visuals_plan(pack2, build_storyboard(pack2), max_video_clips=2)
    vid_stub = _StubVideoProvider(available=True, payload=b"VID")
    report = generate_visuals(
        plan_only_video,
        str(tmp_path / "so-video"),
        image_provider=None,
        video_provider=vid_stub,
        approve=True,
    )
    assert report["produced"] is True
    assert len(vid_stub.calls) == 2

    # Resposta malformada levanta RuntimeError claro
    class _BrokenImageProvider(_StubImageProvider):
        def synthesize(self, text: str, dry_run: bool = True, **kwargs) -> dict:
            return {"status": "ok", "image_bytes": b""}

    plan_img = build_visuals_plan(pack2, build_storyboard(pack2), max_video_clips=0)
    with pytest.raises(RuntimeError, match="image_bytes"):
        generate_visuals(
            plan_img,
            str(tmp_path / "broken-img"),
            image_provider=_BrokenImageProvider(available=True),
            approve=True,
        )


def test_visuals_gen_sem_funcoes_acima_de_150_linhas():
    source_path = ROOT / "src" / "dark_video_generator" / "stages" / "visuals_gen.py"
    tree = ast.parse(source_path.read_text(encoding="utf-8"))
    for node in ast.walk(tree):
        if isinstance(node, (ast.FunctionDef, ast.AsyncFunctionDef)):
            length = (node.end_lineno or node.lineno) - node.lineno + 1
            assert length <= 150, f"Função {node.name} tem {length} linhas (> 150)"

