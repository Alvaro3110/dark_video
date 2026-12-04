"""Estágio 5 — música e mix: só música original ou licenciada.

Manifesto de trilha (placeholder de faixa original do canal), ducking
sob a narração e alvo de loudness -14 LUFS (normalização do YouTube).
Nunca música com direitos autorais.
"""

from __future__ import annotations

from dark_video_generator.models import PromptPack

LOUDNESS_TARGET_LUFS = -14.0
NARRATION_DUCK_DB = -6.0


def music_manifest(pack: PromptPack) -> dict:
    """Manifesto de música e mix para o vídeo do pack."""
    return {
        "tracks": [
            {
                "name": "Trilha original de piano — tema do canal",
                "license": "original do canal",
                "role": "fundo contínuo, sob a narração",
                "volume_db": -20,
                "ducking_db": NARRATION_DUCK_DB,
                "status": "dry-run",
            }
        ],
        "loudness_target_lufs": LOUDNESS_TARGET_LUFS,
        "mix_notes": [
            "Narração sempre acima da música (ducking de -6 dB sob a voz).",
            "Alvo de loudness -14 LUFS (normalização do YouTube).",
            "Nenhuma música com direitos autorais; só original ou licenciada (V08).",
            "A faixa é um manifesto (placeholder): o arquivo de áudio real "
            "só existe quando o músico do canal o entrega.",
        ],
        "video_type": pack.video_type,
    }
