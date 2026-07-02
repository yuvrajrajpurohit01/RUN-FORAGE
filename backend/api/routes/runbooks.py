"""
backend/api/routes/runbooks.py

GET /api/runbooks
  Ã¢â‚¬â€ Returns a list of all generated runbooks (summary view, no steps)
  Ã¢â‚¬â€ Supports optional ?severity=P1 and ?tag=database query filters

GET /api/runbooks/{id}
  Ã¢â‚¬â€ Returns one full runbook including all steps with confidence scores

Runbooks are stored as individual JSON files in backend/data/generated_runbooks/.
Each file is named {runbook_id}.json. We just read from disk Ã¢â‚¬â€ no DB needed.
"""

import json
from pathlib import Path
from typing import Optional

from fastapi import APIRouter, HTTPException, Query, status
from pydantic import BaseModel

from ingestion.schema import Runbook

router = APIRouter()

RUNBOOKS_DIR = Path(__file__).parent.parent.parent / "data" / "generated_runbooks"


# Ã¢â€â‚¬Ã¢â€â‚¬ response models Ã¢â€â‚¬Ã¢â€â‚¬Ã¢â€â‚¬Ã¢â€â‚¬Ã¢â€â‚¬Ã¢â€â‚¬Ã¢â€â‚¬Ã¢â€â‚¬Ã¢â€â‚¬Ã¢â€â‚¬Ã¢â€â‚¬Ã¢â€â‚¬Ã¢â€â‚¬Ã¢â€â‚¬Ã¢â€â‚¬Ã¢â€â‚¬Ã¢â€â‚¬Ã¢â€â‚¬Ã¢â€â‚¬Ã¢â€â‚¬Ã¢â€â‚¬Ã¢â€â‚¬Ã¢â€â‚¬Ã¢â€â‚¬Ã¢â€â‚¬Ã¢â€â‚¬Ã¢â€â‚¬Ã¢â€â‚¬Ã¢â€â‚¬Ã¢â€â‚¬Ã¢â€â‚¬Ã¢â€â‚¬Ã¢â€â‚¬Ã¢â€â‚¬Ã¢â€â‚¬Ã¢â€â‚¬Ã¢â€â‚¬Ã¢â€â‚¬Ã¢â€â‚¬Ã¢â€â‚¬Ã¢â€â‚¬Ã¢â€â‚¬Ã¢â€â‚¬Ã¢â€â‚¬Ã¢â€â‚¬Ã¢â€â‚¬Ã¢â€â‚¬Ã¢â€â‚¬Ã¢â€â‚¬Ã¢â€â‚¬Ã¢â€â‚¬Ã¢â€â‚¬Ã¢â€â‚¬Ã¢â€â‚¬Ã¢â€â‚¬Ã¢â€â‚¬Ã¢â€â‚¬Ã¢â€â‚¬

class RunbookSummary(BaseModel):
    """Lightweight view returned in the list endpoint Ã¢â‚¬â€ no steps included."""
    id: str
    title: str
    severity: str
    tags: list[str]
    incident_count: int
    step_count: int
    created_at: str


class RunbookListResponse(BaseModel):
    total: int
    runbooks: list[RunbookSummary]


# Ã¢â€â‚¬Ã¢â€â‚¬ helpers Ã¢â€â‚¬Ã¢â€â‚¬Ã¢â€â‚¬Ã¢â€â‚¬Ã¢â€â‚¬Ã¢â€â‚¬Ã¢â€â‚¬Ã¢â€â‚¬Ã¢â€â‚¬Ã¢â€â‚¬Ã¢â€â‚¬Ã¢â€â‚¬Ã¢â€â‚¬Ã¢â€â‚¬Ã¢â€â‚¬Ã¢â€â‚¬Ã¢â€â‚¬Ã¢â€â‚¬Ã¢â€â‚¬Ã¢â€â‚¬Ã¢â€â‚¬Ã¢â€â‚¬Ã¢â€â‚¬Ã¢â€â‚¬Ã¢â€â‚¬Ã¢â€â‚¬Ã¢â€â‚¬Ã¢â€â‚¬Ã¢â€â‚¬Ã¢â€â‚¬Ã¢â€â‚¬Ã¢â€â‚¬Ã¢â€â‚¬Ã¢â€â‚¬Ã¢â€â‚¬Ã¢â€â‚¬Ã¢â€â‚¬Ã¢â€â‚¬Ã¢â€â‚¬Ã¢â€â‚¬Ã¢â€â‚¬Ã¢â€â‚¬Ã¢â€â‚¬Ã¢â€â‚¬Ã¢â€â‚¬Ã¢â€â‚¬Ã¢â€â‚¬Ã¢â€â‚¬Ã¢â€â‚¬Ã¢â€â‚¬Ã¢â€â‚¬Ã¢â€â‚¬Ã¢â€â‚¬Ã¢â€â‚¬Ã¢â€â‚¬Ã¢â€â‚¬Ã¢â€â‚¬Ã¢â€â‚¬Ã¢â€â‚¬Ã¢â€â‚¬Ã¢â€â‚¬Ã¢â€â‚¬Ã¢â€â‚¬Ã¢â€â‚¬Ã¢â€â‚¬Ã¢â€â‚¬Ã¢â€â‚¬

def _load_all_runbooks() -> list[dict]:
    """Read every .json file in the runbooks dir and return as a list of dicts."""
    if not RUNBOOKS_DIR.exists():
        return []

    runbooks = []
    for path in sorted(RUNBOOKS_DIR.glob("*.json")):
        if path.name == "cluster_map.json":
            continue
        try:
            data = json.loads(path.read_text(encoding="utf-8"))
            runbooks.append(data)
        except (json.JSONDecodeError, KeyError):
            # Skip corrupted files silently
            continue

    return runbooks


def _load_runbook_by_id(runbook_id: str) -> dict:
    """Load a single runbook file by ID. Raises 404 if not found."""
    path = RUNBOOKS_DIR / f"{runbook_id}.json"
    if not path.exists():
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail=f"Runbook '{runbook_id}' not found.",
        )
    return json.loads(path.read_text(encoding="utf-8"))


# Ã¢â€â‚¬Ã¢â€â‚¬ routes Ã¢â€â‚¬Ã¢â€â‚¬Ã¢â€â‚¬Ã¢â€â‚¬Ã¢â€â‚¬Ã¢â€â‚¬Ã¢â€â‚¬Ã¢â€â‚¬Ã¢â€â‚¬Ã¢â€â‚¬Ã¢â€â‚¬Ã¢â€â‚¬Ã¢â€â‚¬Ã¢â€â‚¬Ã¢â€â‚¬Ã¢â€â‚¬Ã¢â€â‚¬Ã¢â€â‚¬Ã¢â€â‚¬Ã¢â€â‚¬Ã¢â€â‚¬Ã¢â€â‚¬Ã¢â€â‚¬Ã¢â€â‚¬Ã¢â€â‚¬Ã¢â€â‚¬Ã¢â€â‚¬Ã¢â€â‚¬Ã¢â€â‚¬Ã¢â€â‚¬Ã¢â€â‚¬Ã¢â€â‚¬Ã¢â€â‚¬Ã¢â€â‚¬Ã¢â€â‚¬Ã¢â€â‚¬Ã¢â€â‚¬Ã¢â€â‚¬Ã¢â€â‚¬Ã¢â€â‚¬Ã¢â€â‚¬Ã¢â€â‚¬Ã¢â€â‚¬Ã¢â€â‚¬Ã¢â€â‚¬Ã¢â€â‚¬Ã¢â€â‚¬Ã¢â€â‚¬Ã¢â€â‚¬Ã¢â€â‚¬Ã¢â€â‚¬Ã¢â€â‚¬Ã¢â€â‚¬Ã¢â€â‚¬Ã¢â€â‚¬Ã¢â€â‚¬Ã¢â€â‚¬Ã¢â€â‚¬Ã¢â€â‚¬Ã¢â€â‚¬Ã¢â€â‚¬Ã¢â€â‚¬Ã¢â€â‚¬Ã¢â€â‚¬Ã¢â€â‚¬Ã¢â€â‚¬Ã¢â€â‚¬Ã¢â€â‚¬

@router.get(
    "/runbooks",
    response_model=RunbookListResponse,
    summary="List all generated runbooks",
    description="Returns all runbooks. Filter by severity (P1/P2/P3) or tag.",
)
def list_runbooks(
    severity: Optional[str] = Query(default=None, description="Filter by severity: P1, P2, P3"),
    tag: Optional[str] = Query(default=None, description="Filter by tag, e.g. 'database'"),
) -> RunbookListResponse:
    all_runbooks = _load_all_runbooks()

    # Apply optional filters
    if severity:
        all_runbooks = [r for r in all_runbooks if r.get("severity") == severity.upper()]
    if tag:
        all_runbooks = [
            r for r in all_runbooks
            if tag.lower() in [t.lower() for t in r.get("tags", [])]
        ]

    summaries = [
        RunbookSummary(
            id=r["id"],
            title=r["title"],
            severity=r["severity"],
            tags=r["tags"],
            incident_count=r["incident_count"],
            step_count=len(r.get("steps", [])),
            created_at=r["created_at"],
        )
        for r in all_runbooks
    ]

    return RunbookListResponse(total=len(summaries), runbooks=summaries)


@router.get(
    "/runbooks/{runbook_id}",
    response_model=Runbook,
    summary="Get one full runbook",
    description="Returns the full runbook with all steps and confidence scores.",
)
def get_runbook(runbook_id: str) -> Runbook:
    data = _load_runbook_by_id(runbook_id)
    return Runbook(**data)