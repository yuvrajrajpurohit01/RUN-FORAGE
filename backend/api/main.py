"""
backend/api/main.py

The FastAPI application. This is what uvicorn runs.

Start with:
    uvicorn backend.api.main:app --reload --port 8000

What happens at startup:
  1. FastAPI app is created with metadata (title, docs URL etc.)
  2. CORS middleware is added so Streamlit (on port 8501) can call us
  3. All four route modules are registered under /api
  4. The embedder is pre-loaded so the first /search request isn't slow
  5. GET / returns a health-check so you can confirm the server is up
"""

from contextlib import asynccontextmanager

from fastapi import FastAPI
from fastapi.middleware.cors import CORSMiddleware

from backend.api.routes import ingest, pipeline, runbooks, search
from backend.api.dependencies import get_embedder


# ── lifespan: runs once at startup, once at shutdown ─────────────────────────

@asynccontextmanager
async def lifespan(app: FastAPI):
    """
    Pre-load the sentence-transformer model when the server starts.
    This means the first search request won't have a 2-second cold start.
    lru_cache in dependencies.py ensures it's only loaded once.
    """
    print("🔧 RunForge API starting up...")
    get_embedder()   # warms the model into the lru_cache
    print("✅ Embedder loaded and ready.")
    yield
    print("🛑 RunForge API shutting down.")


# ── app ───────────────────────────────────────────────────────────────────────

app = FastAPI(
    title="RunForge API",
    description=(
        "AI-powered runbook generation from incident history. "
        "Clusters past incidents, extracts consensus resolution steps, "
        "and returns them via RAG at query time."
    ),
    version="1.0.0",
    docs_url="/docs",        # Swagger UI at http://localhost:8000/docs
    redoc_url="/redoc",      # ReDoc at http://localhost:8000/redoc
    lifespan=lifespan,
)


# ── CORS ──────────────────────────────────────────────────────────────────────
# Streamlit runs on port 8501 by default.
# Without this, the browser will block requests from Streamlit → FastAPI.

app.add_middleware(
    CORSMiddleware,
    allow_origins=[
        "http://localhost:8501",    # local Streamlit dev
        "http://127.0.0.1:8501",
        "*",                        # broad open for demo — tighten in prod
    ],
    allow_credentials=True,
    allow_methods=["*"],
    allow_headers=["*"],
)


# ── routes ────────────────────────────────────────────────────────────────────
# All routes are prefixed with /api to match the spec in README.md

app.include_router(ingest.router,   prefix="/api", tags=["Ingestion"])
app.include_router(pipeline.router, prefix="/api", tags=["Pipeline"])
app.include_router(runbooks.router, prefix="/api", tags=["Runbooks"])
app.include_router(search.router,   prefix="/api", tags=["Search / RAG"])


# ── health check ──────────────────────────────────────────────────────────────

@app.get("/", tags=["Health"])
def root():
    """Quick health-check. curl http://localhost:8000/ should return this."""
    return {
        "status": "ok",
        "service": "RunForge API",
        "docs": "/docs",
    }