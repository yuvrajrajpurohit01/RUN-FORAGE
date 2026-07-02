"""
backend/api/routes/search.py

POST /api/search
  â€” The main RAG endpoint. This is what Streamlit's Search page calls.
  â€” Takes a raw incident description (free text)
  â€” Uses Retriever to embed + FAISS search + cluster_map lookup
  â€” Loads the matching runbook from disk
  â€” Passes it to the LLM responder which adapts it to the new incident
  â€” Returns the adapted runbook steps with confidence scores

Flow:
  incident text â†’ Retriever.find_cluster() â†’ cluster_id
               â†’ load runbook JSON (cluster_<id>.json)
               â†’ Responder.adapt_runbook() â†’ refined steps
               â†’ return to Streamlit
"""

from fastapi import APIRouter, HTTPException, status
from pydantic import BaseModel

router = APIRouter()


# â”€â”€ request / response models â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€

class SearchRequest(BaseModel):
    incident_text: str       # free-text description of the new incident
    top_k: int = 1           # how many nearest neighbors to retrieve


class AdaptedStep(BaseModel):
    order: int
    action: str
    confidence: float


class SearchResponse(BaseModel):
    runbook_id: str
    runbook_title: str
    matched_cluster: str
    incident_count: int      # how many incidents trained this runbook
    steps: list[AdaptedStep]
    adapted: bool            # True if LLM adapted steps, False if raw fallback


# â”€â”€ route â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€

@router.post(
    "/search",
    response_model=SearchResponse,
    summary="RAG search â€” paste incident, get runbook",
    description=(
        "Embed the incident text, find the nearest runbook cluster via FAISS, "
        "then adapt the runbook to the specific incident using the configured LLM."
    ),
)
def search_runbook(body: SearchRequest) -> SearchResponse:

    if not body.incident_text.strip():
        raise HTTPException(
            status_code=status.HTTP_422_UNPROCESSABLE_ENTITY,
            detail="incident_text cannot be empty.",
        )

    # â”€â”€ Step 1: embed + FAISS search + cluster_map lookup â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€
    # Retriever handles all three steps correctly:
    #   encode(text) â†’ query vector
    #   faiss_store.search() â†’ FAISS position index
    #   cluster_map[position] â†’ cluster_id string ("0", "1", ...)
    try:
        from rag.retriever import Retriever
        retriever = Retriever()
        cluster_id = retriever.find_cluster(body.incident_text, top_k=body.top_k)
    except RuntimeError as e:
        # FAISS index or cluster_map missing â€” pipeline hasn't run yet
        raise HTTPException(
            status_code=status.HTTP_503_SERVICE_UNAVAILABLE,
            detail=str(e),
        )
    except ValueError as e:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail=str(e),
        )

    # â”€â”€ Step 2: load the runbook for that cluster from disk â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€
    # Runbooks are saved as cluster_<id>.json by run_pipeline.py
    # cluster_id is now a bare string like "0", "1" â€” no prefix needed here
    import json, os
    from config import Config

    config = Config()
    runbook_path = os.path.join(config.RUNBOOKS_DIR, f"cluster_{cluster_id}.json")

    if not os.path.exists(runbook_path):
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail=f"No runbook found for cluster '{cluster_id}'. Re-run the pipeline.",
        )

    with open(runbook_path, "r", encoding="utf-8") as f:
        runbook_data = json.load(f)

    from ingestion.schema import Runbook
    runbook = Runbook(**runbook_data)

    # â”€â”€ Step 3: adapt the runbook to the new incident via LLM â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€
    adapted_steps = None
    adapted = False

    try:
        from rag.responder import adapt_runbook
        adapted_steps = adapt_runbook(
            incident_text=body.incident_text,
            runbook=runbook,
        )
        adapted = True
    except Exception:
        # LLM call failed â€” fall back to raw runbook steps silently
        adapted_steps = None

    # â”€â”€ Step 4: build response â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€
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