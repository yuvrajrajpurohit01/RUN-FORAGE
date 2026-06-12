# backend/extraction/prompts.py
#
# All prompt templates for the LLM extraction step.
# Kept separate from extractor.py so you can tune prompts
# without touching any logic.

SYSTEM_PROMPT = """
You are an SRE runbook generator.
Given a set of incident reports, extract ONLY the resolution steps taken.
Output strict JSON. No explanation. No markdown. No extra text.
"""


def build_extraction_prompt(incidents: list[dict]) -> str:
    """
    Builds the user prompt sent to GPT-4o-mini during cluster extraction.

    Each incident dict must have: title, severity, resolution_notes.
    The model is asked to find steps that appear across many incidents
    and rank them by frequency (most common first).

    Args:
        incidents: list of incident dicts from the cluster

    Returns:
        A formatted string ready to be sent as the user message.
    """
    formatted = ""
    for i, inc in enumerate(incidents):
        formatted += f"""
Incident {i + 1}:
Title: {inc['title']}
Severity: {inc['severity']}
Resolution: {inc['resolution_notes']}
---"""

    return f"""
Here are {len(incidents)} similar incidents from the same cluster.

{formatted}

Extract the consensus resolution steps across all these incidents.
Steps that appear in more incidents should come first.

Return ONLY this JSON:
{{
  "steps": [
    {{
      "order": 1,
      "action": "exact step that was taken",
      "appeared_in": 7
    }}
  ],
  "total_incidents": {len(incidents)}
}}
"""


def build_rag_adaptation_prompt(runbook: dict, new_incident: dict) -> str:
    """
    Builds the prompt used at RAG query time.
    Takes an existing runbook + the new incoming incident,
    and asks the LLM to adapt the steps to fit the new context.

    Args:
        runbook:      the matched runbook dict from MongoDB/JSON store
        new_incident: the new incident text/dict being searched

    Returns:
        A formatted string ready to be sent as the user message.
    """
    steps_text = ""
    for step in runbook.get("steps", []):
        confidence_pct = int(step["confidence"] * 100)
        steps_text += f"  Step {step['order']} [{confidence_pct}% confidence]: {step['action']}\n"

    return f"""
A new incident has come in:

Title: {new_incident.get('title', 'Unknown')}
Description: {new_incident.get('description', '')}
Severity: {new_incident.get('severity', 'Unknown')}

The closest matching runbook is:
Title: {runbook.get('title', 'Unknown')}
Based on: {runbook.get('incident_count', 0)} past incidents

Steps from the runbook:
{steps_text}

Adapt these steps to the new incident above.
Keep the confidence scores. Adjust wording where needed to match the new context.
If a step is not relevant, say so briefly and skip it.

Return ONLY this JSON:
{{
  "adapted_steps": [
    {{
      "order": 1,
      "action": "adapted step text",
      "confidence": 0.87,
      "note": "optional short note about why this step applies or was skipped"
    }}
  ],
  "summary": "one sentence summary of what this runbook addresses"
}}
"""