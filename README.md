# RunForge 🔧

> AI-powered runbook generation from incident history. Built to reduce MTTR.

---

## The Problem

Every time a production incident happens, on-call engineers start from zero.

They dig through old Slack threads, search Jira tickets from 6 months ago, ping
colleagues at 2am asking "did we see this before?" — and eventually piece together
a fix. It works. The incident closes. And then the next engineer faces the exact
same incident and does the exact same thing all over again.

The knowledge exists. It's just buried, unstructured, and invisible at the moment
it's needed most.

---

## The Idea

What if every past incident your team ever resolved automatically became a
structured, ranked, confidence-scored runbook — ready the moment the next
incident hits?

That's RunForge.

RunForge reads your historical incident data, finds patterns across similar
incidents, extracts the steps that actually resolved them, and generates
runbooks that tell the next engineer exactly what to do — with a confidence
score on every step based on how often it worked before.

"Restart the connection pool" — appeared in 87% of P1 database incidents.
That's not a guess. That's evidence.

---

## What RunForge Does

1. Ingests incident tickets from Jira or raw JSON files
2. Converts each incident into a vector embedding using sentence-transformers
3. Clusters similar incidents together using DBSCAN
4. Passes each cluster to an LLM (GPT-4o-mini) with a structured prompt
5. Extracts the consensus resolution steps across all incidents in the cluster
6. Scores each step by frequency — how often it appeared across incidents
7. Assembles a structured runbook and stores it in MongoDB
8. At query time — a new incident comes in, gets embedded, FAISS finds the
   nearest cluster, and the matching runbook is returned instantly
9. The LLM then adapts the runbook to the specific new incident context

---

## The Core Insight

This is not a summarizer.

Most tools summarize. RunForge clusters. There's a big difference.

Summarizing one incident gives you one engineer's account of what happened.
Clustering 50 similar incidents and extracting what they all had in common
gives you ground truth — the steps that actually work, proven across many
real incidents, ranked by how consistently they appeared.

---

## Tech Stack

| Layer | Technology |
|---|---|
| Backend API | FastAPI + Python |
| LLM | OpenAI API (GPT-4o-mini) |
| Embeddings | sentence-transformers (all-MiniLM-L6-v2) |
| Vector Search | FAISS |
| Clustering | Scikit-learn (DBSCAN) |
| Database | MongoDB |
| File Storage | AWS S3 |
| Frontend | Streamlit |
| Deployment | AWS EC2 + Docker |

---

## Architecture
Incident Data (Jira / JSON)
↓
Ingestion Layer
(normalize to schema)
↓
Embedding Layer
(sentence-transformers → vectors)
↓
Clustering Layer
(DBSCAN → incident clusters)
↓
Extraction Layer
(OpenAI API → consensus steps)
↓
Scoring Layer
(confidence % per step)
↓
Runbook Store
(MongoDB + S3)
↓
FastAPI + Streamlit
(search, browse, retrieve)

**RAG at query time:**
New Incident Text
↓
Embed → query vector
↓
FAISS similarity search
↓
Fetch matching runbook from MongoDB
↓
LLM adapts runbook to new incident
↓
Return ranked steps with confidence scores

---

## Project Structure
runforge/
├── backend/
│   ├── ingestion/       # data loading and normalization
│   ├── embeddings/      # sentence-transformers + FAISS
│   ├── extraction/      # LLM prompts and OpenAI calls
│   ├── runbooks/        # runbook assembly and scoring
│   ├── rag/             # retrieval and LLM response
│   ├── api/             # FastAPI routes
│   └── pipeline/        # end-to-end orchestration
│
└── streamlit_app/
├── pages/           # Search, All Runbooks, Run Pipeline
└── components/      # reusable UI components

---

## API Endpoints

| Method | Endpoint | What it does |
|---|---|---|
| POST | `/api/ingest` | Save a new incident |
| POST | `/api/pipeline/run` | Run full clustering + extraction |
| POST | `/api/search` | RAG search — paste incident, get runbook |
| GET | `/api/runbooks` | List all generated runbooks |
| GET | `/api/runbooks/{id}` | Get one full runbook |

---

## Why This Matters

MTTR (Mean Time To Resolve) is the metric every SRE team lives and dies by.
RunForge attacks MTTR directly — not by making engineers faster, but by
making institutional knowledge instantly accessible at the exact moment
it's needed.

---

## Built By

Yuvraj Rajpurohit
AI & ML Engineering | Backend APIs | Cloud Deployment
VIT Bhopal University — Integrated M.Tech in CSE (Computational & Data Science)