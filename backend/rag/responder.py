"""
backend/rag/responder.py

Given a cluster_id (from retriever.py) and the new incident text, this module:
  1. Loads the matching runbook from disk (JSON file saved by the pipeline)
  2. Calls GPT-4o-mini to adapt the generic runbook to the specific incident
  3. Returns a structured response with the adapted steps + confidence scores

This is the final step of the RAG pipeline — what the Streamlit UI displays.
"""

import os
import json
from openai import OpenAI
from runbooks.models import Runbook  # your Pydantic model

# Where all generated runbooks live (one JSON file per cluster)
RUNBOOKS_DIR = os.path.join(
    os.path.dirname(__file__),
    "..",
    "data",
    "generated_runbooks"
)

# The system role for the RAG adaptation call — different from extraction prompt.
# Here we are adapting an existing runbook, not extracting from raw incidents.
RAG_SYSTEM_PROMPT = """
You are an expert SRE assistant helping an on-call engineer resolve an incident.

You will be given:
1. A new incident description
2. A pre-generated runbook based on similar past incidents

Your job is to adapt the runbook steps to fit the specific context of the new incident.
- Keep steps that are clearly relevant
- Slightly reword steps to reference specifics from the new incident if helpful
- Add a short (1-2 sentence) explanation of WHY each step is relevant to this incident
- Do NOT invent new steps that weren't in the original runbook
- Output strict JSON only. No markdown. No explanation outside the JSON.
"""


def _build_rag_prompt(incident_text: str, runbook: dict) -> str:
    """
    Build the user prompt for the RAG adaptation call.

    Args:
        incident_text: The raw text of the new incident.
        runbook: The runbook dict loaded from JSON.

    Returns:
        A formatted prompt string.
    """
    # Format the steps from the stored runbook for the prompt
    steps_text = ""
    for step in runbook.get("steps", []):
        confidence_pct = round(step["confidence"] * 100)
        steps_text += (
            f"\nStep {step['order']} (confidence: {confidence_pct}%): {step['action']}"
        )

    return f"""
New Incident:
{incident_text.strip()}

---

Matching Runbook: "{runbook.get('title', 'Untitled')}"
Based on {runbook.get('incident_count', '?')} similar past incidents.
Tags: {', '.join(runbook.get('tags', []))}

Steps from past incidents:
{steps_text}

---

Adapt these steps to the new incident above.

Return ONLY this JSON:
{{
  "runbook_title": "original title or slightly adapted",
  "summary": "1-2 sentences: why this runbook matches this incident",
  "steps": [
    {{
      "order": 1,
      "action": "adapted step text",
      "confidence": 0.87,
      "why": "brief explanation of why this step applies here"
    }}
  ]
}}
"""


class Responder:
    """
    Fetches a runbook by cluster_id and adapts it to a new incident using GPT-4o-mini.

    Usage:
        responder = Responder()
        result = responder.respond(
            cluster_id="cluster_0",
            incident_text="auth service is returning 401 for all users"
        )
    """

    def __init__(self):
        # OpenAI client — reads OPENAI_API_KEY from environment automatically
        self.client = OpenAI(api_key=os.getenv("OPENAI_API_KEY"),
            base_url=os.getenv("OPENAI_BASE_URL", "https://api.groq.com/openai/v1"))

    def _load_runbook(self, cluster_id: str) -> dict:
        """
        Load the runbook JSON file for a given cluster_id.

        The pipeline saves runbooks as:
            data/generated_runbooks/{cluster_id}.json

        Args:
            cluster_id: e.g. "cluster_0"

        Returns:
            Runbook as a plain dict.

        Raises:
            FileNotFoundError: If no runbook exists for this cluster.
        """
        path = os.path.join(RUNBOOKS_DIR, f"{cluster_id}.json")

        if not os.path.exists(path):
            raise FileNotFoundError(
                f"No runbook found for cluster '{cluster_id}' at {path}. "
                "Run the pipeline first."
            )

        with open(path, "r") as f:
            return json.load(f)

    def respond(self, cluster_id: str, incident_text: str) -> dict:
        """
        Full RAG response: load runbook → adapt with LLM → return result.

        Args:
            cluster_id: The cluster matched by retriever.py
            incident_text: Raw description of the new incident

        Returns:
            A dict with keys:
                - runbook_title (str)
                - summary (str)
                - steps (list of adapted step dicts)
                - source_runbook_id (str) — the original runbook id
                - cluster_id (str)

        Raises:
            FileNotFoundError: If the runbook file doesn't exist.
            ValueError: If the LLM returns unparseable JSON.
        """
        # Step 1: Load the matching runbook from disk
        runbook = self._load_runbook(cluster_id)

        # Step 2: Build prompt and call GPT-4o-mini
        user_prompt = _build_rag_prompt(incident_text, runbook)

        try:
            response = self.client.chat.completions.create(
                model="gpt-4o-mini",
                messages=[
                    {"role": "system", "content": RAG_SYSTEM_PROMPT},
                    {"role": "user", "content": user_prompt},
                ],
                temperature=0.2,      # low temp = consistent, factual output
                max_tokens=1500,
            )
        except Exception as e:
            raise RuntimeError(f"OpenAI API call failed: {e}")

        raw_output = response.choices[0].message.content.strip()

        # Step 3: Parse the JSON response
        try:
            adapted = json.loads(raw_output)
        except json.JSONDecodeError:
            # Sometimes the model wraps output in ```json ... ``` despite instructions
            # Strip fences and try again
            cleaned = raw_output.replace("```json", "").replace("```", "").strip()
            try:
                adapted = json.loads(cleaned)
            except json.JSONDecodeError:
                raise ValueError(
                    f"LLM returned non-JSON output:\n{raw_output}"
                )

        # Step 4: Attach metadata so the API route / UI has full context
        adapted["source_runbook_id"] = runbook.get("id", cluster_id)
        adapted["cluster_id"] = cluster_id
        adapted["original_incident_count"] = runbook.get("incident_count", 0)
        adapted["tags"] = runbook.get("tags", [])

        return adapted