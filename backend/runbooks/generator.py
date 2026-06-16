# ---------------------------------------------------------------------------
# backend/runbooks/generator.py
#
# Responsibility: assemble a complete Runbook from a cluster of incidents
# and the scored steps extracted by the LLM, then persist it to disk.
#
# Flow (called from pipeline/run_pipeline.py):
#   1. Receive: cluster_id, list of Incident objects, raw LLM extraction
#   2. Derive runbook metadata (title, severity, tags) from the cluster
#   3. Score the steps via scorer.py
#   4. Build the Runbook Pydantic object
#   5. Save it as JSON to backend/data/generated_runbooks/<runbook_id>.json
#   6. Return the Runbook object
# ---------------------------------------------------------------------------

import json
import uuid
from collections import Counter
from datetime import datetime, timezone
from pathlib import Path

from ingestion.schema import Incident
from runbooks.models import Runbook
from runbooks.scorer import score_steps


# Where generated runbook JSON files are stored.
# Path is relative to this file: backend/runbooks/ → backend/data/generated_runbooks/
RUNBOOKS_DIR = Path(__file__).resolve().parent.parent / "data" / "generated_runbooks"


def _majority_severity(incidents: list[Incident]) -> str:
    """
    Return the most common severity across incidents in the cluster.
    If there's a tie, returns the most severe (P1 > P2 > P3).
    """
    SEVERITY_RANK = {"P1": 0, "P2": 1, "P3": 2}

    counts = Counter(inc.severity for inc in incidents)
    # Sort by (count desc, severity rank asc) so ties go to most severe
    sorted_severities = sorted(
        counts.items(),
        key=lambda x: (-x[1], SEVERITY_RANK.get(x[0], 99))
    )
    return sorted_severities[0][0]


def _union_tags(incidents: list[Incident]) -> list[str]:
    """
    Collect all unique tags across incidents in the cluster.
    Sorted alphabetically for consistency.
    """
    all_tags: set[str] = set()
    for inc in incidents:
        all_tags.update(inc.tags)
    return sorted(all_tags)


def _build_title(incidents: list[Incident], cluster_id: str) -> str:
    """
    Generate a human-readable runbook title.

    Strategy: use the most common tags to form the title.
    e.g. tags ["database", "postgres", "timeout"] → "Runbook: database / postgres"
    Falls back to cluster_id if no tags exist.
    """
    # Count tag frequency across all incidents
    tag_counts = Counter()
    for inc in incidents:
        tag_counts.update(inc.tags)

    # Take top 2 most common tags
    top_tags = [tag for tag, _ in tag_counts.most_common(2)]

    if top_tags:
        return "Runbook: " + " / ".join(top_tags)
    return f"Runbook: cluster-{cluster_id}"


def generate_runbook(
    cluster_id: str,
    incidents: list[Incident],
    llm_extraction: dict,
) -> Runbook:
    """
    Assemble a Runbook from a cluster of incidents and the LLM's extracted steps.

    Args:
        cluster_id:      Identifier for this cluster (e.g. "0", "1", "noise")
        incidents:       All Incident objects in this cluster
        llm_extraction:  The parsed JSON dict returned by the LLM extractor.
                         Expected shape:
                         {
                           "steps": [{"order": 1, "action": "...", "appeared_in": N}],
                           "total_incidents": N
                         }

    Returns:
        A fully assembled Runbook object (also saved to disk as JSON).
    """
    RUNBOOKS_DIR.mkdir(parents=True, exist_ok=True)

    total_incidents = llm_extraction.get("total_incidents", len(incidents))
    raw_steps = llm_extraction.get("steps", [])

    # Score each step
    scored_steps = score_steps(raw_steps, total_incidents)

    # Build runbook metadata from the cluster
    runbook_id = str(uuid.uuid4())[:8]  # short ID is fine for file names
    runbook = Runbook(
        id=runbook_id,
        title=_build_title(incidents, cluster_id),
        cluster_id=str(cluster_id),
        severity=_majority_severity(incidents),
        tags=_union_tags(incidents),
        incident_count=len(incidents),
        steps=scored_steps,
        created_at=datetime.now(timezone.utc).isoformat(),
    )

    # Persist to disk
    _save_runbook(runbook)

    return runbook


def _save_runbook(runbook: Runbook) -> Path:
    """
    Save a Runbook object to a JSON file in the generated_runbooks directory.

    File name format: <runbook_id>.json
    Returns the path it was saved to.
    """
    output_path = RUNBOOKS_DIR / f"{runbook.id}.json"

    # model_dump() is the Pydantic v2 way (replaces .dict())
    with open(output_path, "w", encoding="utf-8") as f:
        json.dump(runbook.model_dump(), f, indent=2)

    print(f"[generator] Saved runbook '{runbook.title}' → {output_path}")
    return output_path


def load_all_runbooks() -> list[Runbook]:
    """
    Load every saved runbook JSON from disk and return as Runbook objects.
    Used by the API's GET /api/runbooks endpoint.
    """
    if not RUNBOOKS_DIR.exists():
        return []

    runbooks = []
    for path in sorted(RUNBOOKS_DIR.glob("*.json")):
        try:
            with open(path, "r", encoding="utf-8") as f:
                data = json.load(f)
            runbooks.append(Runbook(**data))
        except Exception as e:
            # Don't crash the whole list if one file is malformed
            print(f"[generator] Warning: could not load {path.name} — {e}")

    return runbooks


def load_runbook_by_id(runbook_id: str) -> Runbook | None:
    """
    Load a single runbook by its ID.
    Returns None if not found.
    Used by GET /api/runbooks/{id}.
    """
    path = RUNBOOKS_DIR / f"{runbook_id}.json"

    if not path.exists():
        return None

    with open(path, "r", encoding="utf-8") as f:
        data = json.load(f)

    return Runbook(**data)