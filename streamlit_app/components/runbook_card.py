"""
components/runbook_card.py
Renders runbook cards and search results — dark theme.
"""

import streamlit as st
from components.confidence_badge import confidence_badge_html, severity_badge_html


def runbook_card(runbook: dict, expanded: bool = False, show_steps: bool = True):
    """Card for All Runbooks browse view."""
    title   = runbook.get("title", "Untitled Runbook")
    severity= runbook.get("severity", "P3")
    tags    = runbook.get("tags", [])
    count   = runbook.get("incident_count", 0)
    steps   = runbook.get("steps", [])
    created = runbook.get("created_at", "—")
    cluster = runbook.get("cluster_id", "—")

    tag_chips = "".join(_tag_chip(t) for t in tags[:5])

    st.markdown(
        f"""
        <div style="
            border:1px solid #1E1E1E; border-radius:8px;
            padding:18px 22px 14px; margin-bottom:12px;
            background:#161616;
        ">
            <div style="display:flex;align-items:flex-start;justify-content:space-between;margin-bottom:8px;">
                <span style="font-size:14px;font-weight:600;color:#F0F0F0;line-height:1.3;flex:1;margin-right:16px;">{title}</span>
                {severity_badge_html(severity)}
            </div>
            <div style="
                display:flex;align-items:center;gap:14px;
                font-family:'JetBrains Mono',monospace;font-size:11px;color:#444444;
                margin-bottom:12px;
            ">
                <span>{cluster}</span>
                <span style="color:#222222;">·</span>
                <span>{count} incidents</span>
                <span style="color:#222222;">·</span>
                <span>{len(steps)} steps</span>
                <span style="color:#222222;">·</span>
                <span>{created}</span>
            </div>
            <div style="display:flex;flex-wrap:wrap;gap:6px;">{tag_chips}</div>
        </div>
        """,
        unsafe_allow_html=True,
    )

    if show_steps and steps:
        with st.expander("Steps", expanded=expanded):
            _render_steps(steps)
            st.markdown(
                "<p style='font-size:11px;color:#444444;margin:16px 0 6px;font-family:\"JetBrains Mono\",monospace;'>PLAIN TEXT</p>",
                unsafe_allow_html=True,
            )
            st.code(_runbook_as_text(title, severity, steps), language=None)


def runbook_search_result(runbook: dict):
    """Full result view for Search page — steps always visible."""
    title   = runbook.get("title", "Untitled Runbook")
    severity= runbook.get("severity", "P3")
    tags    = runbook.get("tags", [])
    count   = runbook.get("incident_count", 0)
    steps   = runbook.get("steps", [])
    created = runbook.get("created_at", "—")
    cluster = runbook.get("cluster_id", "—")

    tag_chips = "".join(_tag_chip(t) for t in tags[:5])

    st.markdown(
        f"""
        <div style="border-bottom:1px solid #1E1E1E;padding-bottom:18px;margin-bottom:24px;">
            <div style="display:flex;align-items:center;gap:12px;margin-bottom:8px;">
                {severity_badge_html(severity)}
                <h2 style="font-size:17px!important;font-weight:600!important;
                    color:#F0F0F0!important;margin:0!important;line-height:1.3;">{title}</h2>
            </div>
            <div style="
                display:flex;align-items:center;gap:14px;
                font-family:'JetBrains Mono',monospace;font-size:11px;color:#444444;
                margin-bottom:12px;
            ">
                <span>{cluster}</span>
                <span style="color:#222222;">·</span>
                <span>{count} incidents</span>
                <span style="color:#222222;">·</span>
                <span>{created}</span>
            </div>
            <div style="display:flex;flex-wrap:wrap;gap:6px;">{tag_chips}</div>
        </div>
        """,
        unsafe_allow_html=True,
    )

    _render_steps(steps)

    st.markdown(
        "<p style='font-size:11px;color:#444444;margin:24px 0 6px;font-family:\"JetBrains Mono\",monospace;'>PLAIN TEXT</p>",
        unsafe_allow_html=True,
    )
    st.code(_runbook_as_text(title, severity, steps), language=None)


# ── Helpers ──────────────────────────────────────────────────────────────────

def _render_steps(steps: list):
    for step in steps:
        order      = step.get("order", 0)
        action     = step.get("action", "")
        confidence = step.get("confidence", 0.0)
        appeared   = step.get("appeared_in", 0)
        total      = step.get("total_incidents", 1)

        st.markdown(
            f"""
            <div style="
                display:flex;align-items:flex-start;gap:16px;
                padding:13px 0;border-bottom:1px solid #1A1A1A;
            ">
                <span style="
                    font-family:'JetBrains Mono',monospace;
                    font-size:11px;color:#333333;min-width:20px;padding-top:2px;
                ">{order:02d}</span>
                <span style="flex:1;font-size:13px;color:#CCCCCC;line-height:1.6;">{action}</span>
                <div style="display:flex;flex-direction:column;align-items:flex-end;gap:4px;min-width:90px;">
                    {confidence_badge_html(confidence)}
                    <span style="
                        font-family:'JetBrains Mono',monospace;
                        font-size:10px;color:#333333;
                    ">{appeared}/{total}</span>
                </div>
            </div>
            """,
            unsafe_allow_html=True,
        )


def _tag_chip(tag: str) -> str:
    return (
        f'<span style="display:inline-block;'
        f"font-family:'JetBrains Mono',monospace;"
        f"font-size:10px;color:#444444;background:#161616;"
        f"border:1px solid #222222;border-radius:2px;padding:2px 8px;"
        f'">{tag}</span>'
    )


def _runbook_as_text(title: str, severity: str, steps: list) -> str:
    lines = [f"RUNBOOK: {title}", f"Severity: {severity}", ""]
    for s in steps:
        pct = int(round(s.get("confidence", 0) * 100))
        lines.append(f"{s.get('order', 0):02d}. {s.get('action', '')}  [{pct}%]")
    return "\n".join(lines)