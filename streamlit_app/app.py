import streamlit as st
import sys, os
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from api_client import health_check
st.set_page_config(page_title="RunForge", layout="wide", initial_sidebar_state="expanded")
CSS = """<style>
@import url('https://fonts.googleapis.com/css2?family=Inter:wght@400;500;600;700&family=JetBrains+Mono:wght@400;500;600&display=swap');
html, body, [data-testid="stAppViewContainer"], [data-testid="stMain"], .main, .block-container { background:#09090B !important; color:#FAFAFA !important; font-family:'Inter',sans-serif !important; }
.block-container { padding:0 !important; max-width:100% !important; }
[data-testid="stSidebar"] { background:#0A0A0A !important; border-right:1px solid #1F1F23 !important; }
[data-testid="stSidebarNav"] a { border-radius:6px !important; padding:7px 12px !important; margin:1px 6px !important; }
[data-testid="stSidebarNav"] a span { color:#52525B !important; font-size:13px !important; font-weight:500 !important; }
[data-testid="stSidebarNav"] a:hover { background:#18181B !important; }
[data-testid="stSidebarNav"] a:hover span { color:#FAFAFA !important; }
[data-testid="stSidebarNav"] a[aria-current="page"] { background:#18181B !important; }
[data-testid="stSidebarNav"] a[aria-current="page"] span { color:#FAFAFA !important; }
#MainMenu, footer, header { visibility:hidden; }
h1,h2,h3 { font-family:'Inter',sans-serif !important; color:#FAFAFA !important; }
p { color:#71717A; font-family:'Inter',sans-serif; }
a { color:#FAFAFA !important; text-decoration:none !important; }
</style>"""
st.markdown(CSS, unsafe_allow_html=True)
with st.sidebar:
    st.markdown("""
    <div style="padding:20px 16px 16px;">
        <div style="display:flex;align-items:center;gap:9px;margin-bottom:24px;">
            <div style="width:26px;height:26px;background:#FAFAFA;border-radius:5px;display:flex;align-items:center;justify-content:center;flex-shrink:0;">
                <span style="font-size:12px;font-weight:700;color:#09090B;font-family:'JetBrains Mono',monospace;">R</span>
            </div>
            <span style="font-size:14px;font-weight:600;color:#FAFAFA;font-family:'Inter',sans-serif;">RunForge</span>
        </div>
        <div style="font-size:10px;color:#27272A;font-family:'JetBrains Mono',monospace;letter-spacing:0.1em;text-transform:uppercase;padding:0 4px;margin-bottom:4px;">Pages</div>
    </div>
    """, unsafe_allow_html=True)
    is_alive = health_check()
    dot = "#22C55E" if is_alive else "#EF4444"
    label = "API running" if is_alive else "API offline"
    st.markdown(f"""
    <div style="padding:0 16px;margin-top:8px;">
        <div style="border-top:1px solid #1F1F23;padding-top:16px;display:flex;align-items:center;gap:7px;">
            <div style="width:6px;height:6px;border-radius:50%;background:{dot};flex-shrink:0;"></div>
            <span style="font-size:11px;color:#3F3F46;font-family:'JetBrains Mono',monospace;">{label}</span>
        </div>
    </div>
    """, unsafe_allow_html=True)
st.markdown("""
<div style="max-width:780px;margin:0 auto;padding:72px 48px 0;">
    <div style="margin-bottom:56px;">
        <div style="display:inline-flex;align-items:center;gap:7px;background:#18181B;border:1px solid #27272A;border-radius:999px;padding:5px 14px;margin-bottom:28px;">
            <div style="width:5px;height:5px;border-radius:50%;background:#22C55E;"></div>
            <span style="font-size:11px;color:#52525B;font-family:'JetBrains Mono',monospace;letter-spacing:0.04em;">v1.0 &middot; SRE Intelligence</span>
        </div>
        <h1 style="font-size:56px;font-weight:700;color:#FAFAFA;letter-spacing:-0.05em;line-height:1;margin:0 0 20px;font-family:'Inter',sans-serif;">RunForge</h1>
        <p style="font-size:17px;color:#52525B;line-height:1.65;max-width:460px;font-family:'Inter',sans-serif;margin:0 0 36px;">
            Turns incident history into structured runbooks.<br>No more digging through Slack at 2am.
        </p>
        <div style="display:flex;gap:10px;">
            <a href="/Search" target="_self" style="display:inline-flex;align-items:center;height:38px;padding:0 18px;background:#FAFAFA;color:#09090B !important;font-size:13px;font-weight:600;border-radius:7px;font-family:'Inter',sans-serif;gap:6px;">Search runbooks <span style="font-size:15px;">&#8594;</span></a>
            <a href="/Run_Pipeline" target="_self" style="display:inline-flex;align-items:center;height:38px;padding:0 18px;background:transparent;color:#71717A !important;font-size:13px;font-weight:500;border-radius:7px;border:1px solid #27272A;font-family:'Inter',sans-serif;">Run pipeline</a>
        </div>
    </div>
    <div style="border-top:1px solid #1F1F23;padding-top:48px;margin-bottom:48px;">
        <div style="font-size:10px;color:#27272A;font-family:'JetBrains Mono',monospace;letter-spacing:0.12em;text-transform:uppercase;margin-bottom:20px;">How it works</div>
        <div style="display:grid;grid-template-columns:repeat(4,1fr);gap:1px;background:#1F1F23;border:1px solid #1F1F23;border-radius:12px;overflow:hidden;">
            <div style="background:#09090B;padding:22px 20px;">
                <div style="font-size:11px;color:#27272A;font-family:'JetBrains Mono',monospace;margin-bottom:14px;">01</div>
                <div style="font-size:13px;font-weight:600;color:#FAFAFA;margin-bottom:8px;font-family:'Inter',sans-serif;">Ingest</div>
                <div style="font-size:12px;color:#3F3F46;line-height:1.6;font-family:'Inter',sans-serif;">Load incidents from JSON or Jira into a unified schema</div>
            </div>
            <div style="background:#09090B;padding:22px 20px;">
                <div style="font-size:11px;color:#27272A;font-family:'JetBrains Mono',monospace;margin-bottom:14px;">02</div>
                <div style="font-size:13px;font-weight:600;color:#FAFAFA;margin-bottom:8px;font-family:'Inter',sans-serif;">Cluster</div>
                <div style="font-size:12px;color:#3F3F46;line-height:1.6;font-family:'Inter',sans-serif;">Embed with sentence-transformers, group with DBSCAN</div>
            </div>
            <div style="background:#09090B;padding:22px 20px;">
                <div style="font-size:11px;color:#27272A;font-family:'JetBrains Mono',monospace;margin-bottom:14px;">03</div>
                <div style="font-size:13px;font-weight:600;color:#FAFAFA;margin-bottom:8px;font-family:'Inter',sans-serif;">Extract</div>
                <div style="font-size:12px;color:#3F3F46;line-height:1.6;font-family:'Inter',sans-serif;">LLM pulls consensus resolution steps from each cluster</div>
            </div>
            <div style="background:#09090B;padding:22px 20px;">
                <div style="font-size:11px;color:#27272A;font-family:'JetBrains Mono',monospace;margin-bottom:14px;">04</div>
                <div style="font-size:13px;font-weight:600;color:#FAFAFA;margin-bottom:8px;font-family:'Inter',sans-serif;">Retrieve</div>
                <div style="font-size:12px;color:#3F3F46;line-height:1.6;font-family:'Inter',sans-serif;">FAISS finds nearest cluster, LLM adapts runbook live</div>
            </div>
        </div>
    </div>
    <div style="border-top:1px solid #1F1F23;padding-top:40px;margin-bottom:48px;">
        <div style="font-size:10px;color:#27272A;font-family:'JetBrains Mono',monospace;letter-spacing:0.12em;text-transform:uppercase;margin-bottom:16px;">Stack</div>
        <div style="display:flex;flex-wrap:wrap;gap:6px;">
            <span style="font-size:11px;color:#52525B;background:#18181B;border:1px solid #27272A;border-radius:5px;padding:4px 10px;font-family:'JetBrains Mono',monospace;">FastAPI</span>
            <span style="font-size:11px;color:#52525B;background:#18181B;border:1px solid #27272A;border-radius:5px;padding:4px 10px;font-family:'JetBrains Mono',monospace;">sentence-transformers</span>
            <span style="font-size:11px;color:#52525B;background:#18181B;border:1px solid #27272A;border-radius:5px;padding:4px 10px;font-family:'JetBrains Mono',monospace;">FAISS</span>
            <span style="font-size:11px;color:#52525B;background:#18181B;border:1px solid #27272A;border-radius:5px;padding:4px 10px;font-family:'JetBrains Mono',monospace;">DBSCAN</span>
            <span style="font-size:11px;color:#52525B;background:#18181B;border:1px solid #27272A;border-radius:5px;padding:4px 10px;font-family:'JetBrains Mono',monospace;">Groq / llama-3.1-8b</span>
            <span style="font-size:11px;color:#52525B;background:#18181B;border:1px solid #27272A;border-radius:5px;padding:4px 10px;font-family:'JetBrains Mono',monospace;">MongoDB</span>
            <span style="font-size:11px;color:#52525B;background:#18181B;border:1px solid #27272A;border-radius:5px;padding:4px 10px;font-family:'JetBrains Mono',monospace;">Streamlit</span>
        </div>
    </div>
    <div style="border-top:1px solid #1F1F23;padding-top:32px;display:flex;align-items:center;justify-content:space-between;">
        <div>
            <div style="font-size:13px;font-weight:500;color:#FAFAFA;font-family:'Inter',sans-serif;margin-bottom:3px;">Yuvraj Rajpurohit</div>
            <div style="font-size:11px;color:#27272A;font-family:'JetBrains Mono',monospace;">VIT Bhopal &middot; Integrated M.Tech CSE</div>
        </div>
        <div style="font-size:11px;color:#27272A;font-family:'JetBrains Mono',monospace;">RunForge v1.0</div>
    </div>
</div>
""", unsafe_allow_html=True)