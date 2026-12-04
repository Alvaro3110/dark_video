"""Visuais por código (estilo Argon): animação sem mídia externa.

Lição do vídeo "Building Real-Time Animation with Gemini 4 Argon"
(canal oficial Google Antigravity, 2026-12-04): animação em tempo
real, áudio generativo e ferramentas criadas por código, sem nenhum
asset de mídia externo. Este módulo gera animações autocontidas
(HTML + CSS + JS inline) para 3 padrões. Regra (V16): o arquivo
precisa rodar offline — nenhum URL externo, nenhum <script src>,
nenhum <link>, nenhuma <img>.
"""

from __future__ import annotations

PATTERNS = ("number-counter", "timeline-sweep", "map-highlight")

NL = chr(10)


def build_code_animation(pattern: str, title: str, data: dict | None = None) -> str:
    """Gera um HTML autocontido com a animação do padrão pedido."""
    if pattern not in PATTERNS:
        raise ValueError(f"padrão de animação desconhecido: '{pattern}' (válidos: {', '.join(PATTERNS)})")
    data = data or {}
    safe_title = str(title).replace("<", "").replace(">", "")
    if pattern == "number-counter":
        label = str(data.get("label", "valor"))
        start = int(data.get("start", 0))
        end = int(data.get("end", 100))
        suffix = str(data.get("suffix", ""))
        body = (
            f'<div class="card"><div class="label">{label}</div>'
            f'<div class="number" id="n">{start}</div>'
            f'<div class="sub">{safe_title}</div></div>'
            f'<script>let v={start};const end={end};const el=document.getElementById("n");'
            f'const step=()=>{{v+=Math.ceil((end-v)/40)||1;if(v>=end){{v=end;}}'
            f'el.textContent=v+"{suffix}";if(v<end){{requestAnimationFrame(step);}}}};'
            f'requestAnimationFrame(step);</script>'
        )
    elif pattern == "timeline-sweep":
        events = data.get("events") or [{"year": "1997", "label": safe_title}]
        items = "".join(
            f'<div class="event"><span class="year">{e.get("year", "")}</span>'
            f'<span>{e.get("label", "")}</span></div>'
            for e in events
        )
        body = (
            f'<div class="timeline"><div class="sweep"></div>{items}</div>'
            f'<div class="sub">{safe_title}</div>'
        )
    else:  # map-highlight
        region = str(data.get("region", safe_title))
        body = (
            '<svg viewBox="0 0 400 240" class="map">'
            '<rect x="20" y="20" width="360" height="200" rx="12" class="land"/>'
            '<circle cx="200" cy="120" r="18" class="pulse"/>'
            f'<text x="200" y="126" class="maplabel">{region}</text></svg>'
            f'<div class="sub">{safe_title}</div>'
        )
    return NL.join(
        [
            "<!DOCTYPE html>",
            '<html lang="pt-BR"><head><meta charset="utf-8">',
            "<style>",
            "body{margin:0;background:#0f172a;color:#f8fafc;font-family:sans-serif;"
            "display:flex;flex-direction:column;align-items:center;justify-content:center;"
            "height:100vh}",
            ".card{text-align:center}.label{font-size:28px;opacity:.8}"
            ".number{font-size:120px;font-weight:700}",
            ".sub{font-size:22px;opacity:.8;margin-top:12px}",
            ".timeline{position:relative;width:80%;border-top:4px solid #38bdf8;padding-top:16px}"
            ".sweep{position:absolute;top:-4px;left:0;height:4px;background:#facc15;"
            "animation:sweep 4s linear infinite}@keyframes sweep{from{width:0}to{width:100%}}",
            ".event{margin:12px 0;font-size:24px}.year{font-weight:700;color:#facc15;margin-right:12px}",
            ".map{width:80%}.land{fill:#1e293b;stroke:#38bdf8;stroke-width:2}"
            ".pulse{fill:#facc15;opacity:.7;animation:pulse 2s ease-in-out infinite}"
            "@keyframes pulse{0%,100%{r:14;opacity:.7}50%{r:26;opacity:.3}}",
            ".maplabel{fill:#f8fafc;font-size:16px;text-anchor:middle}",
            "</style></head><body>",
            body,
            "</body></html>",
        ]
    )


def is_self_contained(html: str) -> bool:
    """True quando o HTML não referencia nenhum asset externo (V16)."""
    lowered = html.lower()
    banned = ("http://", "https://", "<script src", "<link", "<img", "url(", "@import")
    return not any(token in lowered for token in banned)


def code_animation_manifest_entry(scene_index: int, pattern: str, filename: str) -> dict:
    """Entrada do manifesto para uma animação por código."""
    return {
        "scene_index": scene_index,
        "visual_type": "code-animation",
        "pattern": pattern,
        "file": filename,
        "license": "original do canal — gerada por código, sem asset externo (V16)",
        "source": "código (HTML/CSS/JS inline, offline)",
        "status": "dry-run",
    }
