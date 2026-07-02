import streamlit as st
import sys, os
sys.path.insert(0, os.path.join(os.path.dirname(__file__), ".."))
from api_client import get_all_runbooks

st.set_page_config(page_title="Runbooks — RunForge", page_icon="", layout="wide")

st.markdown("""
<style>
@import url('https://fonts.googleapis.com/css2?family=Geist+Mono:wght@400;500;600&family=Geist:wght@400;500;600;700&display=swap');
html, body, [data-testid="stAppViewContainer"], [data-testid="stMain"], .main, .block-container {
    background: #09090B !important; color: #FAFAFA !important; font-family: 'Geist', sans-serif !important;
}
.block-container { padding: 0 !important; max-width: 100% !important; }
[data-testid="stSidebar"] { background: #09090B !important; border-right: 1px solid #27272A !important; }
[data-testid="stSidebarNav"] a span { color: #71717A !important; font-size: 13px !important; }
[data-testid="stSidebarNav"] a:hover span, [data-testid="stSidebarNav"] a[aria-current="page"] span { color: #FAFAFA !important; }
[data-testid="stSidebarNav"] a[aria-current="page"] { background: #18181B !important; }
#MainMenu, footer, header { visibility: hidden; }
.stButton > button { font-family: 'Geist', sans-serif !important; font-size: 13px !important; font-weight: 500 !important; border-radius: 6px !important; padding: 0 16px !important; height: 32px !important; border: none !important; }
.stButton > button[kind="secondary"] { background: transparent !important; color: #71717A !important; border: 1px solid #27272A !important; }
.stButton > button[kind="secondary"]:hover { border-color: #52525B !important; color: #FAFAFA !important; }
[data-baseweb="select"] > div { background: #18181B !important; border: 1px solid #27272A !important; border-radius: 6px !important; color: #FAFAFA !important; font-size: 13px !important; }
[data-baseweb="popover"], [data-baseweb="menu"] { background: #18181B !important; border: 1px solid #27272A !important; }
[data-baseweb="menu"] li { background: #18181B !important; color: #71717A !important; font-size: 13px !important; }
[data-baseweb="menu"] li:hover { background: #27272A !important; color: #FAFAFA !important; }
[data-testid="stExpander"] { background: #18181B !important; border: 1px solid #27272A !important; border-radius: 8px !important; overflow: hidden !important; margin-bottom: 8px !important; }
[data-testid="stExpander"] summary { font-size: 13px !important; color: #71717A !important; padding: 14px 16px !important; background: #18181B !important; }
[data-testid="stExpander"] summary:hover { color: #FAFAFA !important; }
[data-testid="stSpinner"] > div { border-top-color: #FAFAFA !important; }
code, pre { font-family: 'Geist Mono', monospace !important; font-size: 12px !important; background: #18181B !important; border: 1px solid #27272A !important; border-radius: 6px !important; color: #A1A1AA !important; }
a { color: #FAFAFA !important; text-decoration: none !important; }
p { color: #A1A1AA; }
</style>
""", unsafe_allow_html=True)

with st.spinner("Loading runbooks..."):
    result = get_all_runbooks()

if not result["ok"]:
    st.markdown(f"""
    <div style="max-width:800px;margin:64px auto;padding:0 48px;">
        <div style="padding:12px 16px;background:#18181B;border:1px solid #27272A;border-radius:8px;font-family:'Geist Mono',monospace;font-size:12px;">
            <span style="color:#EF4444;">ERROR</span> &nbsp; <span style="color:#71717A;">{result['error']}</span>
        </div>
    </div>
    """, unsafe_allow_html=True)
    st.stop()

runbooks = result["data"]

st.markdown(f"""
<div style="max-width:800px;margin:0 auto;padding:64px 48px 32px;">
    <div style="font-size:10px;color:#3F3F46;font-family:'Geist Mono',monospace;letter-spacing:0.1em;text-transform:uppercase;margin-bottom:12px;">Runbooks</div>
    <div style="display:flex;align-items:center;justify-content:space-between;margin-bottom:32px;">
        <h1 style="font-size:28px;font-weight:600;color:#FAFAFA;letter-spacing:-0.02em;font-family:'Geist',sans-serif;">All runbooks</h1>
        <span style="font-size:12px;color:#3F3F46;font-family:'Geist Mono',monospace;">{len(runbooks)} total</span>
    </div>
</div>
""", unsafe_allow_html=True)

if not runbooks:
    st.markdown("""
    <div style="max-width:800px;margin:0 auto;padding:0 48px;">
        <div style="padding:48px;text-align:center;background:#18181B;border:1px solid #27272A;border-radius:10px;">
            <div style="font-size:13px;color:#3F3F46;font-family:'Geist Mono',monospace;">No runbooks yet. Run the pipeline first.</div>
        </div>
    </div>
    """, unsafe_allow_html=True)
    st.stop()

# Filter
st.markdown('<div style="max-width:800px;margin:0 auto;padding:0 48px 24px;">', unsafe_allow_html=True)
col1, col2 = st.columns([2, 6])
with col1:
    sev = st.selectbox("", ["All", "P1", "P2", "P3"], label_visibility="collapsed")
st.markdown('</div>', unsafe_allow_html=True)

filtered = runbooks if sev == "All" else [r for r in runbooks if r.get("severity","").upper() == sev]

st.markdown('<div style="max-width:800px;margin:0 auto;padding:0 48px;">', unsafe_allow_html=True)

if not filtered:
    st.markdown(f'<div style="font-size:13px;color:#3F3F46;font-family:\'Geist Mono\',monospace;text-align:center;padding:40px 0;">No {sev} runbooks found.</div>', unsafe_allow_html=True)
else:
    for rb in filtered:
        title    = rb.get("title", "Untitled")
        severity = rb.get("severity", "P3")
        tags     = rb.get("tags", [])
        count    = rb.get("incident_count", 0)
        steps    = rb.get("steps", [])
        created  = rb.get("created_at", "—")
        cluster  = rb.get("cluster_id", "—")

        tag_chips = "".join(f'<span style="font-size:10px;color:#52525B;background:#09090B;border:1px solid #27272A;border-radius:4px;padding:2px 8px;font-family:\'Geist Mono\',monospace;">{t}</span>' for t in tags[:4])

        with st.expander(title):
            st.markdown(f"""
            <div style="padding:0 0 16px;">
                <div style="display:flex;align-items:center;gap:12px;margin-bottom:12px;font-size:11px;color:#3F3F46;font-family:'Geist Mono',monospace;">
                    <span style="color:#71717A;font-weight:600;">{severity}</span>
                    <span style="color:#27272A;">|</span>
                    <span>{cluster}</span>
                    <span style="color:#27272A;">|</span>
                    <span>{count} incidents</span>
                    <span style="color:#27272A;">|</span>
                    <span>{len(steps)} steps</span>
                    <span style="color:#27272A;">|</span>
                    <span>{created}</span>
                </div>
                <div style="display:flex;gap:6px;flex-wrap:wrap;margin-bottom:16px;">{tag_chips}</div>
                <div style="border-top:1px solid #27272A;margin-bottom:16px;"></div>
            </div>
            """, unsafe_allow_html=True)

            for step in steps:
                pct = int(round(step.get("confidence", 0) * 100))
                conf = step.get("confidence", 0)
                if conf >= 0.70:
                    badge = f'<span style="font-size:10px;color:#22C55E;font-family:\'Geist Mono\',monospace;font-weight:600;">{pct}%</span>'
                elif conf >= 0.40:
                    badge = f'<span style="font-size:10px;color:#EAB308;font-family:\'Geist Mono\',monospace;font-weight:600;">{pct}%</span>'
                else:
                    badge = f'<span style="font-size:10px;color:#52525B;font-family:\'Geist Mono\',monospace;font-weight:600;">{pct}%</span>'

                st.markdown(f"""
                <div style="display:flex;align-items:flex-start;gap:14px;padding:10px 0;border-bottom:1px solid #27272A;">
                    <span style="font-size:11px;color:#27272A;font-family:'Geist Mono',monospace;min-width:20px;">{step.get('order',0):02d}</span>
                    <span style="flex:1;font-size:13px;color:#E4E4E7;font-family:'Geist',sans-serif;line-height:1.5;">{step.get('action','')}</span>
                    {badge}
                </div>
                """, unsafe_allow_html=True)

st.markdown('</div>', unsafe_allow_html=True)