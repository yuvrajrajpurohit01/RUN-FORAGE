import streamlit as st
import sys, os
sys.path.insert(0, os.path.join(os.path.dirname(__file__), ".."))
from api_client import run_pipeline

st.set_page_config(page_title="Pipeline — RunForge", page_icon="", layout="wide")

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
.stButton > button { font-family: 'Geist', sans-serif !important; font-size: 13px !important; font-weight: 500 !important; border-radius: 6px !important; padding: 0 16px !important; height: 36px !important; border: none !important; }
.stButton > button[kind="primary"] { background: #FAFAFA !important; color: #09090B !important; }
.stButton > button[kind="primary"]:hover { background: #E4E4E7 !important; }
[data-testid="stSpinner"] > div { border-top-color: #FAFAFA !important; }
[data-testid="stMetric"] { background: transparent !important; padding: 0 !important; border: none !important; }
[data-testid="stMetric"] label, [data-testid="stMetricValue"], [data-testid="stMetricDelta"] { display: none !important; }
a { color: #FAFAFA !important; text-decoration: none !important; }
p { color: #A1A1AA; }
</style>
""", unsafe_allow_html=True)

STAGES = [
    ("ingest",   "Load incidents"),
    ("embed",    "Generate embeddings"),
    ("cluster",  "Cluster with DBSCAN"),
    ("extract",  "Extract resolution steps"),
    ("generate", "Assemble runbooks"),
]

if "last_run" not in st.session_state:
    st.session_state.last_run = None

run_result = st.session_state.last_run

st.markdown("""
<div style="max-width:800px;margin:0 auto;padding:64px 48px 0;">
    <div style="margin-bottom:32px;">
        <div style="font-size:10px;color:#3F3F46;font-family:'Geist Mono',monospace;letter-spacing:0.1em;text-transform:uppercase;margin-bottom:12px;">Pipeline</div>
        <h1 style="font-size:28px;font-weight:600;color:#FAFAFA;letter-spacing:-0.02em;margin-bottom:8px;font-family:'Geist',sans-serif;">Run pipeline</h1>
        <p style="font-size:14px;color:#71717A;margin:0;font-family:'Geist',sans-serif;">Ingest incidents, cluster them, extract steps, generate runbooks.</p>
    </div>
</div>
""", unsafe_allow_html=True)

st.markdown('<div style="max-width:800px;margin:0 auto;padding:0 48px;">', unsafe_allow_html=True)
run_clicked = st.button("Run pipeline", type="primary")
st.markdown('</div>', unsafe_allow_html=True)

if run_clicked:
    with st.spinner("Running pipeline..."):
        result = run_pipeline(save_to_mongo=False)
    st.session_state.last_run = result
    run_result = result

st.markdown("""
<div style="max-width:800px;margin:0 auto;padding:32px 48px;">
    <div style="border-top:1px solid #27272A;padding-top:32px;">
""", unsafe_allow_html=True)

if run_result is None:
    st.markdown("""
        <div style="padding:48px 0;text-align:center;">
            <div style="font-size:13px;color:#3F3F46;font-family:'Geist Mono',monospace;">No runs yet. Hit the button above.</div>
        </div>
    """, unsafe_allow_html=True)
elif not run_result["ok"]:
    st.markdown(f"""
        <div style="padding:16px;background:#18181B;border:1px solid #27272A;border-radius:8px;font-family:'Geist Mono',monospace;font-size:12px;color:#71717A;">
            <span style="color:#EF4444;">ERROR</span> &nbsp; {run_result['error']}
        </div>
    """, unsafe_allow_html=True)
else:
    data = run_result["data"]
    stages_data = data.get("stages", {})

    # Stage log
    st.markdown("""
        <div style="font-size:10px;color:#3F3F46;font-family:'Geist Mono',monospace;letter-spacing:0.1em;text-transform:uppercase;margin-bottom:12px;">Execution log</div>
        <div style="background:#18181B;border:1px solid #27272A;border-radius:10px;overflow:hidden;margin-bottom:32px;">
    """, unsafe_allow_html=True)

    for key, label in STAGES:
        info   = stages_data.get(key, {})
        status = info.get("status", "pending")
        msg    = info.get("message", "")
        if status == "ok":
            icon = '<span style="color:#22C55E;font-size:12px;">&#10003;</span>'
            text_color = "#FAFAFA"
        elif status == "error":
            icon = '<span style="color:#EF4444;font-size:12px;">&#10007;</span>'
            text_color = "#EF4444"
        else:
            icon = '<span style="color:#3F3F46;font-size:12px;">&#8212;</span>'
            text_color = "#3F3F46"

        msg_html = f'<span style="font-size:11px;color:#3F3F46;font-family:\'Geist Mono\',monospace;">{msg}</span>' if msg else ""
        st.markdown(f"""
            <div style="display:flex;align-items:center;gap:14px;padding:12px 16px;border-bottom:1px solid #27272A;">
                <div style="width:16px;text-align:center;">{icon}</div>
                <div style="flex:1;font-size:13px;color:{text_color};font-family:'Geist',sans-serif;">{label}</div>
                {msg_html}
            </div>
        """, unsafe_allow_html=True)

    st.markdown('</div>', unsafe_allow_html=True)

    # Stats
    incidents = data.get("incidents_loaded", "—")
    clusters  = data.get("clusters_found", "—")
    runbooks  = data.get("runbooks_generated", "—")

    st.markdown(f"""
        <div style="display:grid;grid-template-columns:1fr 1fr 1fr;gap:12px;margin-bottom:24px;">
            <div style="background:#18181B;border:1px solid #27272A;border-radius:10px;padding:20px;">
                <div style="font-size:10px;color:#3F3F46;font-family:'Geist Mono',monospace;letter-spacing:0.08em;text-transform:uppercase;margin-bottom:8px;">Incidents</div>
                <div style="font-size:32px;font-weight:600;color:#FAFAFA;font-family:'Geist',sans-serif;letter-spacing:-0.02em;">{incidents}</div>
            </div>
            <div style="background:#18181B;border:1px solid #27272A;border-radius:10px;padding:20px;">
                <div style="font-size:10px;color:#3F3F46;font-family:'Geist Mono',monospace;letter-spacing:0.08em;text-transform:uppercase;margin-bottom:8px;">Clusters</div>
                <div style="font-size:32px;font-weight:600;color:#FAFAFA;font-family:'Geist',sans-serif;letter-spacing:-0.02em;">{clusters}</div>
            </div>
            <div style="background:#18181B;border:1px solid #27272A;border-radius:10px;padding:20px;">
                <div style="font-size:10px;color:#3F3F46;font-family:'Geist Mono',monospace;letter-spacing:0.08em;text-transform:uppercase;margin-bottom:8px;">Runbooks</div>
                <div style="font-size:32px;font-weight:600;color:#FAFAFA;font-family:'Geist',sans-serif;letter-spacing:-0.02em;">{runbooks}</div>
            </div>
        </div>
        <div style="padding:14px 16px;background:#18181B;border:1px solid #27272A;border-radius:8px;display:flex;align-items:center;gap:8px;">
            <div style="width:6px;height:6px;border-radius:50%;background:#22C55E;flex-shrink:0;"></div>
            <span style="font-size:13px;color:#71717A;font-family:'Geist',sans-serif;">Pipeline complete. Go to <a href="/Search" target="_self" style="color:#FAFAFA;">Search</a> to query your runbooks.</span>
        </div>
    """, unsafe_allow_html=True)

st.markdown('</div></div>', unsafe_allow_html=True)