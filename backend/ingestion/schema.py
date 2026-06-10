from pydantic import BaseModel
from typing import Optional

class Incident(BaseModel):
    id: str
    title: str
    description: str
    severity: str                  # P1, P2, P3
    tags: list[str]                # ["database", "postgres", "timeout"]
    resolution_notes: str
    source: str                    # "manual" | "jira"
    created_at: str                # "2024-01-15"


class RunbookStep(BaseModel):
    order: int
    action: str
    confidence: float              # 0.0 to 1.0
    appeared_in: int               # how many incidents had this step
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