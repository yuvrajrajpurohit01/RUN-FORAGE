<div align="center">

# 🔧 RunForge

### AI-Powered Incident Runbook Generation

*Turn years of buried incident history into structured, confidence-scored runbooks — automatically.*

<p>
  <img src="https://img.shields.io/badge/Python-3.12-3776AB?style=for-the-badge&logo=python&logoColor=white" />
  <img src="https://img.shields.io/badge/FastAPI-Backend-009688?style=for-the-badge&logo=fastapi&logoColor=white" />
  <img src="https://img.shields.io/badge/Streamlit-Frontend-FF4B4B?style=for-the-badge&logo=streamlit&logoColor=white" />
  <img src="https://img.shields.io/badge/MongoDB-Database-47A248?style=for-the-badge&logo=mongodb&logoColor=white" />
  <img src="https://img.shields.io/badge/FAISS-Vector%20Search-4B8BBE?style=for-the-badge" />
  <img src="https://img.shields.io/badge/Groq-Llama%203.1%208B-F97316?style=for-the-badge" />
</p>

<p>
  <img src="https://img.shields.io/badge/status-fully%20operational-22C55E?style=flat-square" />
  <img src="https://img.shields.io/badge/pipeline-9%20layers-7C3AED?style=flat-square" />
  <img src="https://img.shields.io/badge/frontend-Streamlit%20only-FF4B4B?style=flat-square" />
  <img src="https://img.shields.io/badge/license-MIT-lightgrey?style=flat-square" />
</p>

</div>

---

## 📖 Table of Contents

- [The Problem](#-the-problem)
- [The Idea](#-the-idea)
- [Architecture](#️-architecture)
- [Why Groq, Not OpenAI](#-why-groq-not-openai)
- [Screens](#️-screens-streamlit)
- [Tech Stack](#️-tech-stack)
- [Project Structure](#-project-structure)
- [Pipeline Walkthrough](#-pipeline-step-by-step)
- [API Reference](#-api-reference)
- [Data Model](#-data-model)
- [Getting Started](#-getting-started)
- [Engineering Notes & Gotchas](#-engineering-notes--gotchas)
- [Roadmap](#️-roadmap)
- [Author](#-author)

---

## 🧩 The Problem

Every time a production incident happens, on-call engineers start from zero.

They dig through old Slack threads, search Jira tickets from six months ago, ping a colleague at 2am asking *"did we see this before?"* — and eventually piece together a fix. The incident closes. The next engineer hits the same incident and does the exact same thing all over again.

The knowledge exists. It's just buried, unstructured, and invisible at the exact moment it's needed most.

## 💡 The Idea

What if every past incident your team ever resolved automatically became a structured, ranked, confidence-scored runbook — ready the moment the next incident hits?

That's RunForge.

RunForge reads historical incident data, finds patterns across similar incidents, extracts the steps that actually resolved them, and generates runbooks that tell the next engineer exactly what to do — with a confidence score on every step based on how often it worked before.

> *"Restart the connection pool"* — appeared in **87% of P1 database incidents**.
> That's not a guess. That's evidence.

### The core insight

RunForge is **not a summarizer**. Most tools summarize — one engineer's account of one incident. RunForge **clusters**: it groups dozens of similar incidents and extracts what they all had in common. That's ground truth — steps that actually worked, proven across many real incidents, ranked by how consistently they appeared.

---

## 🏗️ Architecture

RunForge is a **9-layer pipeline**, split into an offline generation path (build runbooks from history) and an online RAG path (serve the right runbook to a live incident).

```
                         ┌──────────────────────────┐
                         │    Incident Data Source    │
                         │   local JSON  •  Jira*     │
                         └─────────────┬───────────────┘
                                       │
                                       ▼
                         ┌──────────────────────────┐
                         │      1 · Ingestion         │
                         │  normalize → Incident{}    │
                         └─────────────┬───────────────┘
                                       │
                                       ▼
                         ┌──────────────────────────┐
                         │      2 · Embeddings        │
                         │  sentence-transformers     │
                         │   (all-MiniLM-L6-v2)       │
                         └─────────────┬───────────────┘
                                       │
                                       ▼
                         ┌──────────────────────────┐
                         │      3 · Clustering        │
                         │    DBSCAN (eps = 0.9)      │
                         └─────────────┬───────────────┘
                                       │
                                       ▼
                         ┌──────────────────────────┐
                         │      4 · Extraction        │
                         │  Groq · Llama-3.1-8B       │
                         │  → consensus steps (JSON)  │
                         └─────────────┬───────────────┘
                                       │
                                       ▼
                         ┌──────────────────────────┐
                         │  5 · Scoring + Runbook      │
                         │   confidence % per step     │
                         └─────────────┬───────────────┘
                                       │
                                       ▼
                         ┌──────────────────────────┐
                         │       Runbook Store         │
                         │   MongoDB + local JSON      │
                         └─────────────┬───────────────┘
                                       │
                        ┌──────────────┴───────────────┐
                        ▼                               ▼
          ┌────────────────────────┐      ┌─────────────────────────────┐
          │   6 · FastAPI Layer      │      │   RAG (query-time path)      │
          │  ingest / pipeline /     │      │  new incident → embed →      │
          │  search / runbooks       │      │  FAISS search → fetch        │
          └────────────┬─────────────┘      │  runbook → LLM adapts it     │
                        │                    └─────────────┬─────────────┘
                        ▼                                   │
          ┌─────────────────────────────────────────────────┴───┐
          │              7 · Streamlit Frontend                   │
          │   app.py · Search · All Runbooks · Run Pipeline       │
          └────────────────────────────────────────────────────┘
```

<sub>* Jira ingestion is schema-ready but not yet wired to a live UI — see [Roadmap](#️-roadmap). The ingestion layer already normalizes any source into the standard `Incident` schema, so plugging in Jira later is a loader, not a rebuild.</sub>

---

## ⚡ Why Groq, Not OpenAI

RunForge was originally designed around **OpenAI's GPT-4o-mini** for the extraction layer. It now runs on **Groq's `llama-3.1-8b-instant`** instead.

**Reason:** no active OpenAI billing on this project. Groq offers a free, extremely fast inference API that was a drop-in swap for the extraction step — same JSON-in, JSON-out contract, no LangChain, no framework glue.

This was a config-level swap, not a redesign: `extraction/extractor.py` and `extraction/prompts.py` don't care which provider is behind the API call, as long as it returns strict JSON. Moving back to OpenAI (or to any other OpenAI-compatible endpoint) is a client + model-string change, not a rebuild.

| | Originally Planned | Currently Running |
|---|---|---|
| Provider | OpenAI | **Groq** |
| Model | GPT-4o-mini | **`llama-3.1-8b-instant`** |
| Integration | Direct OpenAI SDK, no LangChain | Direct Groq SDK, no LangChain |
| Extraction temperature | 0.2 | 0.2 (unchanged — deterministic extraction) |

---

## 🖥️ Screens (Streamlit)

RunForge's entire frontend is **Streamlit only** — no React, no custom JS, no raw HTML templating.

| Page | Purpose |
|---|---|
| `app.py` | Landing page, sidebar navigation, project overview |
| `1_Search.py` | Paste a new incident → get a live, RAG-adapted runbook. The main demo page. |
| `2_All_Runbooks.py` | Browse every generated runbook; filter by cluster, severity, tags |
| `3_Run_Pipeline.py` | Trigger the full ingestion → clustering → extraction pipeline and watch it run |

**Design language:** dark developer-tool aesthetic (Vercel / Linear inspired) —
`#09090B` base · `#7C3AED` purple / `#22C55E` green / `#F97316` orange accents · Inter + JetBrains Mono typography. Deliberately built to not read as a default AI-generated UI.

---

## 🛠️ Tech Stack

| Layer | Technology | Notes |
|---|---|---|
| Backend API | **FastAPI** + Python 3.12 | REST layer bridging pipeline ↔ frontend |
| Embeddings | **sentence-transformers** (`all-MiniLM-L6-v2`) | 384-dim vectors over title + description + resolution notes |
| Vector Search | **FAISS** | Nearest-neighbor cluster lookup at query time |
| Clustering | **scikit-learn** — DBSCAN | `eps=0.9`, tuned for 384-dim embedding space |
| LLM Extraction | **Groq** — `llama-3.1-8b-instant` | Direct API calls, no LangChain |
| Database | **MongoDB** | Runbook storage; local JSON also supported for dev (`save_to_mongo=False` by default) |
| Frontend | **Streamlit** | Pure Streamlit + custom CSS, no JS framework |
| Cloud (planned) | **AWS EC2 + S3, Docker** | Deployment target — see [Roadmap](#️-roadmap) |
| Testing | `unittest.mock` + `tmp_path` fixtures | All external calls (Groq, FAISS, file I/O) mocked |

---

## 📁 Project Structure

```
runforge/
├── backend/
│   ├── data/
│   │   ├── sample_incidents/         # db / deploy / auth incident JSON fixtures
│   │   ├── generated_runbooks/       # output runbooks land here
│   │   └── faiss_index/              # persisted FAISS index
│   │
│   ├── ingestion/                    # loader.py normalizes any source → Incident schema
│   │   ├── schema.py
│   │   └── loader.py
│   │
│   ├── embeddings/                   # text → vectors → clusters
│   │   ├── embedder.py
│   │   ├── faiss_store.py
│   │   └── clusterer.py
│   │
│   ├── extraction/                   # the LLM brain — Groq calls live here
│   │   ├── prompts.py
│   │   └── extractor.py
│   │
│   ├── runbooks/                     # assembling + scoring the final output
│   │   ├── models.py
│   │   ├── scorer.py
│   │   └── generator.py
│   │
│   ├── rag/                          # query-time retrieval
│   │   ├── retriever.py
│   │   └── responder.py
│   │
│   ├── api/
│   │   ├── main.py
│   │   ├── dependencies.py
│   │   └── routes/
│   │       ├── ingest.py
│   │       ├── pipeline.py
│   │       ├── runbooks.py
│   │       └── search.py
│   │
│   ├── pipeline/
│   │   └── run_pipeline.py           # load → embed → cluster → extract → score → save
│   │
│   ├── tests/
│   │   ├── test_embedder.py
│   │   ├── test_extractor.py
│   │   ├── test_rag.py
│   │   └── test_api.py
│   │
│   ├── config.py                     # loads all .env variables
│   ├── Dockerfile
│   └── requirements.txt
│
├── streamlit_app/
│   ├── app.py
│   ├── api_client.py
│   ├── pages/
│   │   ├── 1_Search.py
│   │   ├── 2_All_Runbooks.py
│   │   └── 3_Run_Pipeline.py
│   └── components/
│       ├── runbook_card.py
│       ├── confidence_badge.py
│       └── incident_form.py
│
├── docker-compose.yml
└── README.md
```

---

## 🔄 Pipeline, Step by Step

| # | Stage | What happens |
|---|---|---|
| 1 | **Ingest** | Incidents loaded from local JSON (Jira-shaped schema, source-agnostic) |
| 2 | **Embed** | `title + description + resolution_notes` → 384-dim vector via `all-MiniLM-L6-v2` |
| 3 | **Cluster** | DBSCAN (`eps=0.9`) groups similar incidents; noise points (`label == -1`) are dropped |
| 4 | **Extract** | Each cluster's incidents — and *only* that cluster's — go to Groq's Llama-3.1-8B with a strict-JSON prompt to pull consensus resolution steps |
| 5 | **Score** | Each step gets a confidence % based on how many incidents in the cluster it appeared in |
| 6 | **Generate** | Steps assembled into a structured `Runbook`, saved to JSON / MongoDB |
| 7 | **Serve** | FastAPI exposes ingest / pipeline / search / runbook endpoints |
| 8 | **Retrieve (RAG)** | A new incident is embedded, FAISS finds its nearest cluster, matching runbook fetched instantly |
| 9 | **Adapt** | The LLM lightly rewrites the retrieved runbook to fit the specific new incident before returning it |

---

## 📡 API Reference

| Method | Endpoint | Description |
|---|---|---|
| `POST` | `/api/ingest` | Save a new incident |
| `POST` | `/api/pipeline/run` | Run the full clustering + extraction pipeline |
| `POST` | `/api/search` | RAG search — paste an incident, get a runbook back |
| `GET` | `/api/runbooks` | List all generated runbooks |
| `GET` | `/api/runbooks/{id}` | Fetch one full runbook |

---

## 📐 Data Model

```python
class Incident(BaseModel):
    id: str
    title: str
    description: str
    severity: str            # P1, P2, P3
    tags: list[str]          # ["database", "postgres", "timeout"]
    resolution_notes: str
    source: str               # "manual" | "jira"
    created_at: str

class RunbookStep(BaseModel):
    order: int
    action: str
    confidence: float         # 0.0 – 1.0
    appeared_in: int          # incidents that had this step
    total_incidents: int

class Runbook(BaseModel):
    id: str
    title: str
    cluster_id: str
    severity: str
    tags: list[str]
    incident_count: int
    steps: list[RunbookStep]
    created_at: str
```

---

## 🚀 Getting Started

**Requirements:** Python 3.12, a Groq API key, MongoDB (optional — local JSON storage works out of the box).

```bash
git clone https://github.com/<your-username>/runforge.git
cd runforge

# backend
cd backend
python -m venv venv
venv\Scripts\activate          # Windows
pip install -r requirements.txt
```

Create `backend/.env`:

```env
GROQ_API_KEY=your_key_here
MONGO_URI=mongodb://localhost:27017     # optional — defaults to local JSON storage
```

Run it (two terminals):

```bash
# Terminal 1 — backend
cd backend
venv\Scripts\activate
uvicorn api.main:app --reload

# Terminal 2 — frontend
cd runforge
venv\Scripts\activate
streamlit run streamlit_app/app.py
```

---

## 🧠 Engineering Notes & Gotchas

Things that weren't obvious going in — kept here for anyone picking this back up:

- **DBSCAN `eps` must be `0.9`**, not the default `0.5` — at 384 dimensions, `0.5` produces no meaningful clusters.
- **Only pass cluster-specific incidents** into `generate_runbook()`. Passing the full incident list makes every runbook derive identical metadata.
- **Cluster ID prefixing** — store and pass bare IDs internally; add the `cluster_` prefix only at display/filename time, or you get `cluster_cluster_0` bugs.
- **Embed the full text** (title + description + resolution_notes), not just the title — produces meaningfully better clusters.
- **Skip DBSCAN noise** — points labeled `-1` don't belong to any cluster and must be excluded from extraction.
- **Strip markdown fences** from LLM JSON responses defensively before parsing; extraction runs at `temperature=0.2` for determinism.
- **`save_to_mongo` defaults to `False`** in local dev to avoid accidental writes.

---

## 🗺️ Roadmap

- [ ] Push to remote / open-source publicly
- [ ] Live Jira ingestion (loader-only change — schema is already source-agnostic)
- [ ] Docker + AWS EC2/S3 deployment
- [ ] Expand sample incident sets beyond db / deploy / auth
- [ ] Optional: OpenAI-compatible provider switch (Groq ↔ OpenAI via config)

---

## 👤 Author

**Yuvraj Rajpurohit**
VIT Bhopal — Integrated M.Tech, CSE (Computational & Data Science)

<div align="center">
<sub>Built to make institutional incident knowledge instantly accessible — right when it's needed most.</sub>
</div>
