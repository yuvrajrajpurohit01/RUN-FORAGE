# ---------------------------------------------------------------------------
# backend/runbooks/scorer.py
#
# Responsibility: turn raw LLM output into scored RunbookStep objects.
#
# The LLM returns steps like:
#   { "order": 1, "action": "Restart connection pool", "appeared_in": 7 }
#   along with "total_incidents": 9
#
# We compute:
#   confidence = appeared_in / total_incidents   (clamped to [0.0, 1.0])
#
# That's it. No magic. A step that appeared in 7 out of 9 incidents
# gets confidence = 0.78. Evidence-based, not vibes-based.
# ---------------------------------------------------------------------------

from runbooks.models import RunbookStep


def score_steps(raw_steps: list[dict], total_incidents: int) -> list[RunbookStep]:
    """
    Convert raw LLM step dicts into RunbookStep objects with confidence scores.

    Args:
        raw_steps:        List of dicts from the LLM, each with keys:
                          'order', 'action', 'appeared_in'
        total_incidents:  Total number of incidents in the cluster.
                          Used as the denominator for confidence.

    Returns:
        List of RunbookStep, sorted by order.
    """
    if total_incidents <= 0:
        raise ValueError("total_incidents must be > 0 to compute confidence")

    scored = []
    for step in raw_steps:
        appeared_in = step.get("appeared_in", 1)

        # Confidence = how often this step appeared, as a fraction.
        # Clamp to [0.0, 1.0] to guard against bad LLM output.
        confidence = min(max(appeared_in / total_incidents, 0.0), 1.0)

        scored.append(
            RunbookStep(
                order=step["order"],
                action=step["action"],
                confidence=round(confidence, 4),   # 4 decimal places is plenty
                appeared_in=appeared_in,
                total_incidents=total_incidents,
            )
        )

    # Always return steps sorted by order, regardless of LLM output ordering
    scored.sort(key=lambda s: s.order)
    return scored