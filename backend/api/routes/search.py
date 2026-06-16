"""
backend/api/routes/search.py

POST /api/search
  — The main RAG endpoint. This is what Streamlit's Search page calls.
  — Takes a raw incident description (free text)
  — Embeds it, searches FAISS for the nearest runbook cluster
  — Fetches the matching runbook from disk
  — Passes it to the LLM responder which adapts it to the new incident
  — Returns the adapted runbook steps with confidence scores

Flow:
  incident text → Embedder → query vector
                           → FaissStore.search() → cluster_id
                           → load runbook JSON
                           → Responder.adapt() → refined steps
                           → return to Streamlit
"""

from fastapi import APIRouter, Depends, HTTPException, status
from pydantic import BaseModel

from backend.api.dependencies import get_embedder, get_faiss_store
from backend.embeddings.embedder import Embedder
from backend.embeddings.faiss_store import FaissStore

router = APIRouter()


# ── request / response models ─────────────────────────────────────────────────

class SearchRequest(BaseModel):
    incident_text: str              # free-text description of the new incident
    top_k: int = 1                  # how many nearest neighbors to retrieve


class AdaptedStep(BaseModel):
    order: int
    action: str
    confidence: float


class SearchResponse(BaseModel):
    runbook_id: str
    runbook_title: str
    matched_cluster: str
    incident_count: int             # how many incidents trained this runbook
    steps: list[AdaptedStep]
    adapted: bool                   # True if LLM adapted the steps, False if raw


# ── route ─────────────────────────────────────────────────────────────────────

@router.post(
    "/search",
    response_model=SearchResponse,
    summary="RAG search — paste incident, get runbook",
    description=(
        "Embed the incident text, find the nearest runbook cluster via FAISS, "
        "then adapt the runbook to the specific incident using GPT-4o-mini."
    ),
)
def search_runbook(
    body: SearchRequest,
    embedder: Embedder = Depends(get_embedder),
    faiss_store: FaissStore = Depends(get_faiss_store),
) -> SearchResponse:

    if not body.incident_text.strip():
        raise HTTPException(
            status_code=status.HTTP_422_UNPROCESSABLE_ENTITY,
            detail="incident_text cannot be empty.",
        )

    # ── Step 1: embed the incoming incident text ──────────────────────────────
    query_vector = embedder.encode(body.incident_text)  # shape: (1, dim)

    # ── Step 2: search FAISS for the nearest cluster ──────────────────────────
    try:
        results = faiss_store.search(query_vector, top_k=body.top_k)
    except RuntimeError:
        raise HTTPException(
            status_code=status.HTTP_503_SERVICE_UNAVAILABLE,
            detail=(
                "FAISS index is empty. Run POST /api/pipeline/run first "
                "to generate runbooks."
            ),
        )

    if not results:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail="No matching runbook found. Try running the pipeline first.",
        )

    # results[0] = (cluster_id, distance) — take the closest match
    cluster_id, _distance = results[0]

    # ── Step 3: load the runbook for that cluster from disk ───────────────────
    from backend.rag.retriever import load_runbook_for_cluster
    runbook = load_runbook_for_cluster(cluster_id)

    if runbook is None:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail=f"No runbook found for cluster '{cluster_id}'. Re-run the pipeline.",
        )

    # ── Step 4: adapt the runbook to the new incident via LLM ────────────────
    adapted_steps = None
    adapted = False

    try:
        from backend.rag.responder import adapt_runbook
        adapted_steps = adapt_runbook(
            incident_text=body.incident_text,
            runbook=runbook,
        )
        adapted = True
    except Exception:
        # If the LLM call fails, fall back to the raw runbook steps
        adapted_steps = None

    # ── Step 5: build response ────────────────────────────────────────────────
    if adapted and adapted_steps:
        steps = [
            AdaptedStep(
                order=s["order"],
                action=s["action"],
                confidence=s.get("confidence", 0.0),
            )
            for s in adapted_steps
        ]
    else:
        # Raw runbook fallback — use stored steps directly
        steps = [
            AdaptedStep(
                order=s.order,
                action=s.action,
                confidence=s.confidence,
            )
            for s in runbook.steps
        ]

    return SearchResponse(
        runbook_id=runbook.id,
        runbook_title=runbook.title,
        matched_cluster=cluster_id,
        incident_count=runbook.incident_count,
        steps=steps,
        adapted=adapted,
    )