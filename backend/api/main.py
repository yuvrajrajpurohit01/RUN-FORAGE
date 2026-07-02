"""
backend/api/main.py
"""

from contextlib import asynccontextmanager

from fastapi import FastAPI
from fastapi.middleware.cors import CORSMiddleware

from api.routes import ingest, pipeline, runbooks, search
from api.dependencies import get_embedder


@asynccontextmanager
async def lifespan(app: FastAPI):
    print("RunForge API starting up...")
    get_embedder()
    print("Embedder loaded and ready.")
    yield
    print("RunForge API shutting down.")


app = FastAPI(
    title="RunForge API",
    description=(
        "AI-powered runbook generation from incident history. "
        "Clusters past incidents, extracts consensus resolution steps, "
        "and returns them via RAG at query time."
    ),
    version="1.0.0",
    docs_url="/docs",
    redoc_url="/redoc",
    lifespan=lifespan,
)

app.add_middleware(
    CORSMiddleware,
    allow_origins=[
        "http://localhost:8501",
        "http://127.0.0.1:8501",
        "*",
    ],
    allow_credentials=True,
    allow_methods=["*"],
    allow_headers=["*"],
)

app.include_router(ingest.router,   prefix="/api", tags=["Ingestion"])
app.include_router(pipeline.router, prefix="/api", tags=["Pipeline"])
app.include_router(runbooks.router, prefix="/api", tags=["Runbooks"])
app.include_router(search.router,   prefix="/api", tags=["Search / RAG"])


@app.get("/health", tags=["Health"])
def health():
    return {"status": "ok", "service": "RunForge API"}


@app.get("/", tags=["Health"])
def root():
    return {"status": "ok", "service": "RunForge API", "docs": "/docs"}