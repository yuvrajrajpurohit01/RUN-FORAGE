import streamlit as st
import sys, os
sys.path.insert(0, os.path.join(os.path.dirname(__file__), ".."))
from api_client import search_runbook
st.set_page_config(page_title="Search - RunForge", layout="wide", initial_sidebar_state="expanded")
CSS = """<style>
html, body, [data-testid="stAppViewContainer"], [data-testid="stMain"], .main, .block-container { background:#09090B !important; color:#FAFAFA !important; font-family:'Inter',sans-serif !important; }
.block-container { padding:0 !important; max-width:100% !important; }
[data-testid="stSidebar"] { background:#0A0A0A !important; border-right:1px solid #1F1F23 !important; }
[data-testid="stSidebarNav"] a span { color:#52525B !important; font-size:13px !important; }
[data-testid="stSidebarNav"] a:hover span { color:#FAFAFA !important; }
[data-testid="stSidebarNav"] a[aria-current="page"] { background:#18181B !important; }
[data-testid="stSidebarNav"] a[aria-current="page"] span { color:#FAFAFA !important; }
#MainMenu, footer, header { visibility:hidden; }
.stButton > button { font-family:'Inter',sans-serif !important; font-size:13px !important; font-weight:500 !important; border-radius:6px !important; padding:0 16px !important; height:36px !important; border:none !important; }
.stButton > button[kind="primary"] { background:#FAFAFA !important; color:#09090B !important; }
.stButton > button[kind="primary"]:hover { background:#E4E4E7 !important; }
.stButton > button[kind="secondary"] { background:transparent !important; color:#71717A !important; border:1px solid #27272A !important; }
.stButton > button[kind="secondary"]:hover { border-color:#52525B !important; color:#FAFAFA !important; }
textarea { background:#18181B !important; color:#FAFAFA !important; border:1px solid #27272A !important; border-radius:8px !important; font-size:14px !important; }
textarea:focus { border-color:#52525B !important; box-shadow:none !important; }
textarea::placeholder { color:#3F3F46 !important; }
[data-testid="stSpinner"] > div { border-top-color:#FAFAFA !important; }
code, pre { font-family:'JetBrains Mono',monospace !important; font-size:12px !important; background:#18181B !important; border:1px solid #27272A !important; border-radius:6px !important; color:#A1A1AA !important; }
a { color:#FAFAFA !important; text-decoration:none !important; }
p { color:#71717A; }
</style>"""
st.markdown(CSS, unsafe_allow_html=True)
st.markdown("""
<div style="max-width:780px;margin:0 auto;padding:72px 48px 32px;">
<div style="font-size:10px;color:#27272A;font-family:'JetBrains Mono',monospace;letter-spacing:0.12em;text-transform:uppercase;margin-bottom:12px;">Search</div>
<h1 style="font-size:28px;font-weight:700;color:#FAFAFA;letter-spacing:-0.03em;margin:0 0 8px;font-family:'Inter',sans-serif;">Find a runbook</h1>
<p style="font-size:14px;color:#52525B;margin:0 0 32px;font-family:'Inter',sans-serif;">Paste a raw incident description. Get back the nearest runbook with confidence-scored steps.</p>
</div>
""", unsafe_allow_html=True)
st.markdown('<div style="max-width:780px;margin:0 auto;padding:0 48px;">', unsafe_allow_html=True)
incident_text = st.text_area("incident", placeholder="e.g. Production database connection pool exhausted. API latency spiking to 8s. PostgreSQL max_connections exceeded...", height=120, label_visibility="collapsed")
c1, c2, _ = st.columns([1,1,6])
with c1:
    search_clicked = st.button("Search", type="primary")
with c2:
    clear_clicked = st.button("Clear", type="secondary")
st.markdown('</div>', unsafe_allow_html=True)
if clear_clicked:
    st.rerun()
if search_clicked:
    text = incident_text.strip()
    if not text:
        st.markdown('<div style="max-width:780px;margin:12px auto 0;padding:0 48px;"><div style="padding:12px 16px;background:#18181B;border:1px solid #27272A;border-radius:8px;font-size:13px;color:#52525B;">Enter an incident description first.</div></div>', unsafe_allow_html=True)
        st.stop()
    with st.spinner("Searching..."):
        result = search_runbook(text)
    if not result["ok"]:
        st.markdown(f'<div style="max-width:780px;margin:12px auto 0;padding:0 48px;"><div style="padding:12px 16px;background:#18181B;border:1px solid #27272A;border-radius:8px;font-family:monospace;font-size:12px;color:#EF4444;">ERROR: {result["error"]}</div></div>', unsafe_allow_html=True)
        st.stop()
    data = result["data"]
    runbook = data.get("runbook") or data
    if not runbook or not runbook.get("steps"):
        st.markdown('<div style="max-width:780px;margin:32px auto;padding:0 48px;text-align:center;"><div style="font-size:13px;color:#3F3F46;font-family:monospace;">No matching runbook found. Run the pipeline first.</div></div>', unsafe_allow_html=True)
        st.stop()
    title    = runbook.get("runbook_title") or runbook.get("title", "Untitled")
    severity = runbook.get("severity", "P3")
    cluster  = runbook.get("matched_cluster") or runbook.get("cluster_id", "")
    count    = runbook.get("incident_count", 0)
    created  = str(runbook.get("created_at", ""))[:10]
    steps    = runbook.get("steps", [])
    tags     = runbook.get("tags", [])
    tag_html = "".join(f'<span style="font-size:10px;color:#52525B;background:#18181B;border:1px solid #27272A;border-radius:4px;padding:2px 8px;font-family:monospace;margin-right:6px;">{t}</span>' for t in tags[:5])
    st.markdown(f"""
    <div style="max-width:780px;margin:32px auto 0;padding:0 48px;">
        <div style="border-top:1px solid #1F1F23;padding-top:32px;margin-bottom:28px;">
            <div style="display:flex;align-items:flex-start;justify-content:space-between;margin-bottom:10px;">
                <div style="font-size:20px;font-weight:700;color:#FAFAFA;font-family:'Inter',sans-serif;">{title}</div>
                <div style="font-size:11px;font-weight:600;color:#FAFAFA;background:#18181B;border:1px solid #27272A;border-radius:4px;padding:4px 10px;font-family:monospace;flex-shrink:0;margin-left:16px;">{severity}</div>
            </div>
            <div style="display:flex;align-items:center;gap:12px;font-size:11px;color:#3F3F46;font-family:monospace;margin-bottom:12px;">
                <span>cluster_{cluster}</span>
                <span style="color:#27272A;">|</span>
                <span>{count} incidents</span>
                <span style="color:#27272A;">|</span>
                <span>{created}</span>
            </div>
            <div>{tag_html}</div>
        </div>
        <div style="font-size:10px;color:#27272A;font-family:monospace;letter-spacing:0.12em;text-transform:uppercase;margin-bottom:12px;">Resolution steps</div>
        <div style="border:1px solid #1F1F23;border-radius:10px;overflow:hidden;margin-bottom:24px;">
    """, unsafe_allow_html=True)
    for step in steps:
        order = step.get("order", 0)
        action = step.get("action", "")
        confidence = step.get("confidence", 0.0)
        appeared = step.get("appeared_in", 0)
        total = step.get("total_incidents", 1)
        pct = int(round(confidence * 100))
        if confidence >= 0.70:
            badge = f'<span style="font-size:10px;font-weight:600;color:#22C55E;border:1px solid #166534;border-radius:4px;padding:2px 7px;font-family:monospace;">{pct}%</span>'
        elif confidence >= 0.40:
            badge = f'<span style="font-size:10px;font-weight:600;color:#EAB308;border:1px solid #713F12;border-radius:4px;padding:2px 7px;font-family:monospace;">{pct}%</span>'
        else:
            badge = f'<span style="font-size:10px;font-weight:600;color:#52525B;border:1px solid #27272A;border-radius:4px;padding:2px 7px;font-family:monospace;">{pct}%</span>'
        st.markdown(f"""
        <div style="display:flex;align-items:flex-start;gap:16px;padding:14px 16px;border-bottom:1px solid #1F1F23;">
            <div style="font-size:11px;color:#27272A;font-family:monospace;min-width:20px;padding-top:2px;">{order:02d}</div>
            <div style="flex:1;font-size:13px;color:#E4E4E7;font-family:'Inter',sans-serif;line-height:1.5;">{action}</div>
            <div style="display:flex;flex-direction:column;align-items:flex-end;gap:3px;">
                {badge}
                <span style="font-size:10px;color:#27272A;font-family:monospace;">{appeared}/{total}</span>
            </div>
        </div>
        """, unsafe_allow_html=True)
    st.markdown('</div>', unsafe_allow_html=True)
    plain = f"RUNBOOK: {title}\nSeverity: {severity}\n\n"
    for s in steps:
        plain += f"{s.get('order',0):02d}. {s.get('action','')}  [{int(round(s.get('confidence',0)*100))}%]\n"
    st.markdown('<div style="font-size:10px;color:#27272A;font-family:monospace;letter-spacing:0.12em;text-transform:uppercase;margin-bottom:8px;">Plain text</div>', unsafe_allow_html=True)
    st.code(plain, language=None)
    st.markdown('</div>', unsafe_allow_html=True)