"""
backend/api/routes/ingest.py

POST /api/ingest
  â€” Accepts a single incident in JSON body
  â€” Validates it against the Incident schema
  â€” Appends it to a local JSON file (one file per source tag)
  â€” Returns the saved incident with a 201 Created

Why save to JSON and not MongoDB?
  The folder structure uses JSON files as the primary store
  (backend/data/sample_incidents/). MongoDB is optional/future.
  Keeping it file-based makes the project work with zero infra.
"""

import json
import uuid
from datetime import datetime, timezone
from pathlib import Path

from fastapi import APIRouter, HTTPException, status
from pydantic import BaseModel, Field
from typing import Optional

from ingestion.schema import Incident

router = APIRouter()

# Where ingested incidents land on disk
INCIDENTS_DIR = Path("backend/data/sample_incidents")
INCIDENTS_DIR.mkdir(parents=True, exist_ok=True)


class IngestRequest(BaseModel):
    """
    Request body for POST /api/ingest.
    id and created_at are optional â€” we auto-generate them if missing.
    Everything else is required (mirrors the Incident schema).
    """
    title: str
    description: str
    severity: str = Field(..., pattern="^P[123]$")   # must be P1, P2, or P3
    tags: list[str]
    resolution_notes: str
    source: str = "manual"
    id: Optional[str] = None
    created_at: Optional[str] = None


class IngestResponse(BaseModel):
    message: str
    incident_id: str
    saved_to: str


@router.post(
    "/ingest",
    response_model=IngestResponse,
    status_code=status.HTTP_201_CREATED,
    summary="Save a new incident",
    description="Ingest a single incident and append it to the local JSON store.",
)
def ingest_incident(body: IngestRequest) -> IngestResponse:
    # Fill in auto-generated fields if caller didn't supply them
    incident_id = body.id or str(uuid.uuid4())[:8]
    created_at = body.created_at or datetime.now(timezone.utc).strftime("%Y-%m-%d")

    incident = Incident(
        id=incident_id,
        title=body.title,
        description=body.description,
        severity=body.severity,
        tags=body.tags,
        resolution_notes=body.resolution_notes,
        source=body.source,
        created_at=created_at,
    )

    # Pick a filename based on the first tag, fallback to "manual"
    # e.g. tags=["database","postgres"] â†’ saves to db_incidents.json
    primary_tag = body.tags[0].lower().replace(" ", "_") if body.tags else "manual"
    target_file = INCIDENTS_DIR / f"{primary_tag}_incidents.json"

    # Load existing incidents from that file (or start fresh)
    existing: list[dict] = []
    if target_file.exists():
        try:
            existing = json.loads(target_file.read_text(encoding="utf-8"))
        except json.JSONDecodeError:
            existing = []

    # Guard against duplicate IDs
    if any(inc.get("id") == incident_id for inc in existing):
        raise HTTPException(
            status_code=status.HTTP_409_CONFLICT,
            detail=f"Incident with id '{incident_id}' already exists.",
        )

    existing.append(incident.model_dump())
    target_file.write_text(
        json.dumps(existing, indent=2, ensure_ascii=False), encoding="utf-8"
    )

    return IngestResponse(
        message="Incident saved successfully.",
        incident_id=incident_id,
        saved_to=str(target_file),
    )