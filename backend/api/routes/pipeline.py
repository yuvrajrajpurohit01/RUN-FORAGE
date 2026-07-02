"""
backend/api/routes/pipeline.py

POST /api/pipeline/run
  â€” Triggers the full end-to-end pipeline:
      load incidents â†’ embed â†’ cluster â†’ extract â†’ score â†’ save runbooks
  â€” Returns a summary: how many incidents processed, clusters found, runbooks made
  â€” Runs synchronously (blocking) â€” fine for a demo / internal tool
    (In production you'd kick this off as a background task)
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
        "extracts consensus runbooks via LLM, and saves results. "
        "Takes 15â€“60 seconds depending on incident count."
    ),
)
def run_pipeline_route() -> PipelineResponse:
    try:
        from ingestion.loader import load_all_incidents
        from pipeline.run_pipeline import run_pipeline
        import os

        DATA_DIR = os.path.join(
            os.path.dirname(os.path.dirname(os.path.dirname(__file__))),
            "data", "sample_incidents"
        )

        # Count incidents before running so we can report the number
        incidents_loaded = len(load_all_incidents(DATA_DIR))

        # run_pipeline() returns list[Runbook]
        runbooks = run_pipeline(save_to_mongo=False)

        return PipelineResponse(
            message="Pipeline completed successfully.",
            incidents_loaded=incidents_loaded,
            clusters_found=len(runbooks),   # one runbook per cluster
            runbooks_generated=len(runbooks),
        )

    except FileNotFoundError as e:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail=f"Could not find incident data: {e}",
        )
    except Exception as e:
        raise HTTPException(
            status_code=status.HTTP_500_INTERNAL_SERVER_ERROR,
            detail=f"Pipeline failed: {str(e)}",
        )