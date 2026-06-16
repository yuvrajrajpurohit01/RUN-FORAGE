"""
backend/api/routes/pipeline.py

POST /api/pipeline/run
  — Triggers the full end-to-end pipeline:
      load incidents → embed → cluster → extract → score → save runbooks
  — Returns a summary: how many incidents processed, clusters found, runbooks made
  — Runs synchronously (blocking) — fine for a demo / internal tool
    (In production you'd kick this off as a background task)

Note: This just calls run_pipeline.py which already has all the logic.
The route's only job is HTTP in → pipeline → HTTP out.
"""

from fastapi import APIRouter, HTTPException, status
from pydantic import BaseModel

router = APIRouter()


class PipelineResponse(BaseModel):
    message: str
    incidents_loaded: int
    clusters_found: int
    runbooks_generated: int


@router.post(
    "/pipeline/run",
    response_model=PipelineResponse,
    summary="Run the full clustering + extraction pipeline",
    description=(
        "Loads all incidents from disk, clusters them with DBSCAN, "
        "extracts consensus runbooks via OpenAI, and saves results. "
        "Takes 15–60 seconds depending on incident count."
    ),
)
def run_pipeline() -> PipelineResponse:
    try:
        # Import here to avoid circular imports at module load time
        from backend.pipeline.run_pipeline import run

        result = run()

        return PipelineResponse(
            message="Pipeline completed successfully.",
            incidents_loaded=result["incidents_loaded"],
            clusters_found=result["clusters_found"],
            runbooks_generated=result["runbooks_generated"],
        )

    except FileNotFoundError as e:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail=f"Could not find incident data: {e}",
        )
    except Exception as e:
        # Broad catch so Streamlit always gets a readable error, not a 500 wall
        raise HTTPException(
            status_code=status.HTTP_500_INTERNAL_SERVER_ERROR,
            detail=f"Pipeline failed: {str(e)}",
        )