"""
components/confidence_badge.py
Monospaced rectangular chips — dark theme.

HIGH >= 0.70  → white text, white border (bright on dark)
MED  0.40–0.69 → gray text, gray border
LOW  < 0.40   → dim text, dim border
"""


def confidence_badge_html(score: float) -> str:
    pct = int(round(score * 100))
    if score >= 0.70:
        style = "color:#F0F0F0; border:1px solid #F0F0F0; background:transparent;"
    elif score >= 0.40:
        style = "color:#888888; border:1px solid #444444; background:transparent;"
    else:
        style = "color:#444444; border:1px solid #2A2A2A; background:transparent;"
    return (
        f'<span style="display:inline-block;'
        f"font-family:'JetBrains Mono','Fira Mono',monospace;"
        f"font-size:10px;font-weight:600;letter-spacing:0.08em;"
        f"padding:2px 7px;border-radius:2px;{style}"
        f'">{pct}% {_tier(score)}</span>'
    )


def severity_badge_html(severity: str) -> str:
    s = severity.upper().strip()
    if s == "P1":
        style = "color:#F0F0F0; border:1px solid #F0F0F0; background:transparent;"
    elif s == "P2":
        style = "color:#888888; border:1px solid #444444; background:transparent;"
    else:
        style = "color:#444444; border:1px solid #2A2A2A; background:transparent;"
    return (
        f'<span style="display:inline-block;'
        f"font-family:'JetBrains Mono','Fira Mono',monospace;"
        f"font-size:10px;font-weight:600;letter-spacing:0.08em;"
        f"padding:2px 7px;border-radius:2px;{style}"
        f'">{s}</span>'
    )


def _tier(score: float) -> str:
    if score >= 0.70:
        return "HIGH"
    if score >= 0.40:
        return "MED"
    return "LOW"