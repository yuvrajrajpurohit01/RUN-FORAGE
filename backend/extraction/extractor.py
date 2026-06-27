# backend/extraction/extractor.py
#
# Calls GPT-4o-mini with a cluster of incidents and returns
# structured resolution steps ready for the runbook generator.
#
# This is the only file in the project that talks to OpenAI directly
# for the extraction step. (RAG responses live in rag/responder.py)

import json
import logging
from openai import OpenAI
import os
from extraction.prompts import SYSTEM_PROMPT, build_extraction_prompt

logger = logging.getLogger(__name__)


def extract_steps_from_cluster(
    incidents: list[dict],
    client: OpenAI,
    model: str = "llama-3.1-8b-instant",
) -> dict:
    """
    Takes a cluster of similar incidents, sends them to GPT-4o-mini,
    and returns the parsed JSON with consensus resolution steps.

    Args:
        incidents:  list of incident dicts. Each must have:
                      - title (str)
                      - severity (str)
                      - resolution_notes (str)
        client:     an already-initialized OpenAI client instance
                    (passed in so we don't create a new one per call)
        model:      which OpenAI model to use — default is gpt-4o-mini

    Returns:
        A dict with this shape:
        {
            "steps": [
                {
                    "order": 1,
                    "action": "restart the connection pool",
                    "appeared_in": 7
                },
                ...
            ],
            "total_incidents": 9
        }

    Raises:
        ValueError  — if the LLM returns something that can't be parsed as JSON
        RuntimeError — if the OpenAI call itself fails
    """
    if not incidents:
        logger.warning("extract_steps_from_cluster called with empty incident list")
        return {"steps": [], "total_incidents": 0}

    user_prompt = build_extraction_prompt(incidents)

    logger.info(f"Calling {model} for cluster of {len(incidents)} incidents...")

    try:
        response = client.chat.completions.create(
            model=model,
            messages=[
                {"role": "system", "content": SYSTEM_PROMPT},
                {"role": "user",   "content": user_prompt},
            ],
            temperature=0.2,   # low temp = more deterministic step extraction
            max_tokens=1000,
        )
    except Exception as e:
        logger.error(f"OpenAI API call failed: {e}")
        raise RuntimeError(f"OpenAI call failed: {e}") from e

    raw_text = response.choices[0].message.content.strip()
    logger.debug(f"Raw LLM response:\n{raw_text}")

    parsed = _parse_json_response(raw_text)

    # Basic sanity check — make sure we got something usable
    if "steps" not in parsed:
        raise ValueError(f"LLM response missing 'steps' key. Got: {parsed}")

    logger.info(f"Extracted {len(parsed['steps'])} steps from cluster.")
    return parsed


def _parse_json_response(raw_text: str) -> dict:
    """
    Safely parses the LLM's raw text output into a Python dict.

    The LLM is prompted to return pure JSON, but sometimes it still
    wraps output in markdown fences (```json ... ```).
    This strips those before parsing.

    Args:
        raw_text: the raw string from response.choices[0].message.content

    Returns:
        Parsed dict

    Raises:
        ValueError if parsing fails after cleanup
    """
    # Strip markdown code fences if the model added them anyway
    text = raw_text.strip()
    if text.startswith("```"):
        # Remove opening fence (```json or just ```)
        text = text.split("\n", 1)[-1]
    if text.endswith("```"):
        text = text.rsplit("```", 1)[0]
    text = text.strip()

    try:
        return json.loads(text)
    except json.JSONDecodeError as e:
        logger.error(f"Failed to parse LLM output as JSON.\nRaw:\n{raw_text}")
        raise ValueError(f"LLM returned invalid JSON: {e}") from e

# ---------------------------------------------------------------------------
# Alias used by run_pipeline.py
# run_pipeline calls extract_steps(incidents) without passing a client,
# so we create the client here using the env var automatically.
# ---------------------------------------------------------------------------
def extract_steps(incidents: list[dict], model: str = "llama-3.1-8b-instant") -> list[dict]:
    """
    Convenience wrapper around extract_steps_from_cluster.
    Creates an OpenAI client from OPENAI_API_KEY env var and calls the main function.

    Returns the raw list of step dicts (not the full response dict).
    """
    client = OpenAI(api_key=os.getenv("OPENAI_API_KEY"),
            base_url=os.getenv("OPENAI_BASE_URL", "https://api.groq.com/openai/v1"))  # reads OPENAI_API_KEY from environment
    result = extract_steps_from_cluster(incidents, client=client, model=model)
    return result.get("steps", [])
