"""Testes do motor embutido de fallback (brief -> roteiro + prompt-pack v2.0)."""

from __future__ import annotations

import json
import sys
from pathlib import Path

import yaml

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "src"))

from dark_video_generator.models import PromptPack  # noqa: E402
from dark_video_generator.stages.brief_builder import (  # noqa: E402
    SENSITIVE_NICHES,
    VALID_NICHES,
    VALID_STRUCTURES,
    build_brief_pack,
    evaluate_brief_compliance,
)
from dark_video_generator.stages.ingest import validate_pack  # noqa: E402

ROOT = Path(__file__).resolve().parents[1]


def _sample_brief(**overrides) -> dict:
    brief = {
        "niche": "desenvolvimento",
        "topic": "Quanto custa narrar um documentário dark",
        "thesis": "O custo da narração importa menos do que a retenção e o roteiro bem estruturado.",
        "insights": "insight um sobre planejamento\ninsight dois sobre ritmo\ninsight tres sobre áudio",
        "audience": "criadores independentes",
        "duration_min": 3,
        "video_type": "long",
        "structure": "tese-antitese",
        "approve": True,
    }
    brief.update(overrides)
    return brief


def test_constantes_definidas():
    assert SENSITIVE_NICHES == {"financas", "saude", "geopolitica"}
    assert "historia" in VALID_NICHES and "geopolitica" in VALID_NICHES
    assert "tese-antitese" in VALID_STRUCTURES
    assert "pessoa-contra-sistema" in VALID_STRUCTURES
    assert len(VALID_STRUCTURES) == 6


def test_menos_de_3_insights_retorna_erro_sem_escrever(tmp_path):
    out_dir = tmp_path / "roteiro-curto"
    res = build_brief_pack(_sample_brief(insights="apenas um\napenas dois"), str(out_dir))
    assert res["ok"] is False
    assert "3 insights" in res["error"]
    assert not out_dir.exists()

    res_list = build_brief_pack(_sample_brief(insights=["um", "   ", "dois"]), str(out_dir))
    assert res_list["ok"] is False
    assert not out_dir.exists()


def test_approve_false_bloqueia_com_16_itens_e_zero_arquivos(tmp_path):
    out_dir = tmp_path / "out" / "ui" / "roteiro-teste"
    res = build_brief_pack(
        _sample_brief(approve=False),
        str(out_dir),
        brief_path="out/ui/brief-teste.yaml",
        project_root=str(tmp_path),
    )
    assert res["ok"] is False
    assert res["approved"] is False
    assert len(res["compliance"]) == 16
    assert [c["id"] for c in res["compliance"]] == [f"Y{i:02d}" for i in range(1, 17)]
    y10 = next(c for c in res["compliance"] if c["id"] == "Y10")
    assert y10["passed"] is False
    assert "aprova" in y10["reason"].lower()
    assert "Y10" in res["note"]
    assert res["artifacts"] == []
    assert res["word_count"] > 0
    assert res["chapters"][0]["time"] == "00:00"
    assert res["chapters"][0]["start_sec"] == 0
    assert res["out_dir"] == "out/ui/roteiro-teste"
    assert res["brief_path"] == "out/ui/brief-teste.yaml"
    assert not out_dir.exists()


def test_approve_true_long_16_9_exporta_e_valida_100_porcento(tmp_path):
    out_dir = tmp_path / "out" / "roteiro-long"
    res = build_brief_pack(
        _sample_brief(duration_min=10, video_type="long", approve=True),
        str(out_dir),
        brief_path="out/brief.yaml",
        project_root=str(tmp_path),
    )
    assert res["ok"] is True
    assert res["approved"] is True
    assert all(c["passed"] for c in res["compliance"])
    assert res["artifacts"] == ["narracao.srt", "prompt-pack.json", "roteiro.json", "roteiro.md"]
    assert res["out_dir"] == "out/roteiro-long"
    for name in res["artifacts"]:
        assert (out_dir / name).is_file()

    pack_data = json.loads((out_dir / "prompt-pack.json").read_text(encoding="utf-8"))
    pack = PromptPack.from_dict(pack_data)
    assert validate_pack(pack) == []
    assert pack.version == "2.0"
    assert pack.engine == "dark-script-engine"
    assert pack.aspect == "16:9"
    assert pack.ai_disclosure is True
    assert pack.compliance["overall_passed"] is True
    assert len(pack.scenes) == 5  # 3 insights + 2
    assert pack.scenes[0].start_sec == 0
    assert pack.scenes[0].end_sec <= 30
    assert pack.scenes[-1].end_sec == 600
    assert all(len(s.broll_prompts) >= 1 for s in pack.scenes)
    assert "[fonte:" not in pack.narration
    assert pack.chapters[0].time == "00:00"
    assert pack.chapters[0].start_sec == 0
    assert any(b.tier in ("academic", "official") for b in pack.bibliography)

    roteiro = json.loads((out_dir / "roteiro.json").read_text(encoding="utf-8"))
    assert roteiro["word_count"] == res["word_count"]
    assert len(roteiro["chapters"]) == len(pack.chapters)
    srt = (out_dir / "narracao.srt").read_text(encoding="utf-8")
    assert "00:00:00,000 -->" in srt


def test_nicho_sensivel_financas_inclui_disclaimer_educacional(tmp_path):
    out_dir = tmp_path / "roteiro-financas"
    brief_yaml = yaml.safe_load((ROOT / "examples" / "brief-documentario.yaml").read_text(encoding="utf-8"))
    brief_yaml["human_reviewed"] = True
    res = build_brief_pack(brief_yaml, str(out_dir))
    assert res["ok"] is True
    assert res["approved"] is True
    y11 = next(c for c in res["compliance"] if c["id"] == "Y11")
    assert y11["passed"] is True
    assert "disclaimer" in y11["reason"].lower()

    pack_data = json.loads((out_dir / "prompt-pack.json").read_text(encoding="utf-8"))
    pack = PromptPack.from_dict(pack_data)
    assert validate_pack(pack) == []
    assert len(pack.scenes) == 6  # 4 insights + 2
    conclusion = pack.scenes[-1].narration.lower()
    assert "educacional" in conclusion
    assert "recomendação" in conclusion
    roteiro_md = (out_dir / "roteiro.md").read_text(encoding="utf-8")
    assert "Aviso educacional" in roteiro_md


def test_shorts_9_16_valido(tmp_path):
    out_dir = tmp_path / "roteiro-shorts"
    res = build_brief_pack(
        _sample_brief(
            niche="ciencia",
            video_type="shorts",
            duration_min=1,
            insights=[
                "A luz azul espalha mais na atmosfera",
                "O espalhamento de Rayleigh explica a cor do céu",
                "No pôr do sol a luz atravessa mais ar",
            ],
            approve=True,
        ),
        str(out_dir),
    )
    assert res["ok"] is True
    pack = PromptPack.from_dict(json.loads((out_dir / "prompt-pack.json").read_text(encoding="utf-8")))
    assert validate_pack(pack) == []
    assert pack.video_type == "shorts"
    assert pack.aspect == "9:16"
    assert pack.total_seconds == 60
    assert pack.scenes[0].end_sec <= 30


def test_regras_compliance_y01_a_y16_e_bloqueio_clickbait(tmp_path):
    bad = _sample_brief(
        topic="Método 100% garantido e infalível",
        thesis="curta",
        structure="invalida",
        audience="",
        duration_min=45,
        video_type="podcast",
        insights="a\nb\nc [fonte: s1]",
        ai_disclosure=False,
        assets=[{"name": "clipe", "license": "tv terceiros"}],
        approve=True,
    )
    items = {c["id"]: c for c in evaluate_brief_compliance(bad)}
    assert len(items) == 16
    assert items["Y01"]["passed"] is False
    assert items["Y03"]["passed"] is False
    assert items["Y04"]["passed"] is False
    assert items["Y05"]["passed"] is False
    assert items["Y06"]["passed"] is False
    assert items["Y07"]["passed"] is False
    assert items["Y08"]["passed"] is False
    assert items["Y09"]["passed"] is False
    assert items["Y10"]["passed"] is True
    assert items["Y13"]["passed"] is False
    assert items["Y16"]["passed"] is False

    out_dir = tmp_path / "nao-deve-existir"
    res = build_brief_pack(bad, str(out_dir))
    assert res["ok"] is False
    assert res["approved"] is False
    assert res["artifacts"] == []
    assert not out_dir.exists()


def test_muitos_insights_respeita_limite_de_12_cenas(tmp_path):
    out_dir = tmp_path / "muitos-insights"
    insights = [f"Insight detalhado número {i} sobre o sistema estudado" for i in range(1, 14)]
    res = build_brief_pack(
        _sample_brief(
            niche="geopolitica",
            video_type="documentary",
            duration_min=15,
            insights=insights,
            sources=[{"id": "s1", "author": "Imprensa", "date": "2025", "reference": "Reportagem", "tier": "press"}],
            approve=True,
        ),
        str(out_dir),
    )
    assert res["ok"] is True
    pack = PromptPack.from_dict(json.loads((out_dir / "prompt-pack.json").read_text(encoding="utf-8")))
    assert validate_pack(pack) == []
    assert len(pack.scenes) == 12
    assert any(b.tier == "official" for b in pack.bibliography)
    assert "educacional" in pack.scenes[-1].narration.lower()


def test_tese_igual_ao_tema_e_nicho_saude_e_audit_7_de_7(tmp_path):
    same = _sample_brief(topic="Por que dormimos menos hoje", thesis="por que dormimos menos hoje")
    items = {c["id"]: c for c in evaluate_brief_compliance(same)}
    assert items["Y01"]["passed"] is False

    out_dir = tmp_path / "roteiro-saude"
    res = build_brief_pack(
        _sample_brief(niche="saude", topic="Sono e ritmo circadiano", approve=True),
        str(out_dir),
    )
    assert res["ok"] is True
    assert res["out_dir"] == str(out_dir)

    pack = PromptPack.from_dict(json.loads((out_dir / "prompt-pack.json").read_text(encoding="utf-8")))
    assert validate_pack(pack) == []
    assert "profissional de saúde" in pack.scenes[-1].narration.lower()

    # Equivalente aos 7 checks do CLI audit / serve.run_audit
    audit_checks = [
        pack.compliance.get("overall_passed") is True,
        pack.ai_disclosure is True,
        bool(pack.chapters),
        any(e.tier in ("academic", "official") for e in pack.bibliography),
        not any("lacuna" in e for e in validate_pack(pack)),
        "[fonte:" not in pack.narration,
        all(scene.broll_prompts for scene in pack.scenes),
    ]
    assert all(audit_checks) and len(audit_checks) == 7

