# backend/tests/test_extractor.py
#
# Tests for the extraction layer.
# All OpenAI calls are mocked — no API key needed.

import json
import pytest
from unittest.mock import MagicMock, patch


SAMPLE_INCIDENTS = [
    {
        "id": "INC-001",
        "title": "Postgres connection pool exhausted",
        "description": "All DB connections consumed.",
        "severity": "P1",
        "tags": ["database", "postgres"],
        "resolution_notes": "Restarted pgBouncer. Added query timeout.",
        "source": "manual",
        "created_at": "2024-01-10",
    },
    {
        "id": "INC-002",
        "title": "DB connections not releasing",
        "description": "Connection count climbed steadily.",
        "severity": "P1",
        "tags": ["database", "postgres"],
        "resolution_notes": "Restarted connection pool. Fixed ORM leak.",
        "source": "manual",
        "created_at": "2024-02-03",
    },
]

VALID_LLM_RESPONSE = json.dumps({
    "steps": [
        {"order": 1, "action": "Restart the connection pool", "appeared_in": 2},
        {"order": 2, "action": "Check for slow queries holding connections", "appeared_in": 1},
    ],
    "total_incidents": 2
})


def _make_mock_client(content: str):
    """Build a mock OpenAI client that returns the given content string."""
    mock_client = MagicMock()
    mock_choice = MagicMock()
    mock_choice.message.content = content
    mock_client.chat.completions.create.return_value = MagicMock(
        choices=[mock_choice]
    )
    return mock_client


# ---------------------------------------------------------------------------
# extract_steps_from_cluster
# ---------------------------------------------------------------------------

def test_extract_steps_returns_dict():
    from extraction.extractor import extract_steps_from_cluster
    client = _make_mock_client(VALID_LLM_RESPONSE)
    result = extract_steps_from_cluster(SAMPLE_INCIDENTS, client=client)
    assert isinstance(result, dict)


def test_extract_steps_has_steps_key():
    from extraction.extractor import extract_steps_from_cluster
    client = _make_mock_client(VALID_LLM_RESPONSE)
    result = extract_steps_from_cluster(SAMPLE_INCIDENTS, client=client)
    assert "steps" in result


def test_extract_steps_correct_count():
    from extraction.extractor import extract_steps_from_cluster
    client = _make_mock_client(VALID_LLM_RESPONSE)
    result = extract_steps_from_cluster(SAMPLE_INCIDENTS, client=client)
    assert len(result["steps"]) == 2


def test_extract_steps_step_has_required_fields():
    from extraction.extractor import extract_steps_from_cluster
    client = _make_mock_client(VALID_LLM_RESPONSE)
    result = extract_steps_from_cluster(SAMPLE_INCIDENTS, client=client)
    step = result["steps"][0]
    assert "order" in step
    assert "action" in step
    assert "appeared_in" in step


def test_extract_steps_empty_incidents():
    from extraction.extractor import extract_steps_from_cluster
    client = _make_mock_client(VALID_LLM_RESPONSE)
    result = extract_steps_from_cluster([], client=client)
    assert result == {"steps": [], "total_incidents": 0}


def test_extract_steps_strips_markdown_fences():
    from extraction.extractor import extract_steps_from_cluster
    fenced = f"```json\n{VALID_LLM_RESPONSE}\n```"
    client = _make_mock_client(fenced)
    result = extract_steps_from_cluster(SAMPLE_INCIDENTS, client=client)
    assert "steps" in result


def test_extract_steps_invalid_json_raises():
    from extraction.extractor import extract_steps_from_cluster
    client = _make_mock_client("this is not json at all")
    with pytest.raises(ValueError, match="invalid JSON"):
        extract_steps_from_cluster(SAMPLE_INCIDENTS, client=client)


def test_extract_steps_missing_steps_key_raises():
    from extraction.extractor import extract_steps_from_cluster
    client = _make_mock_client(json.dumps({"total_incidents": 2}))
    with pytest.raises(ValueError, match="missing 'steps'"):
        extract_steps_from_cluster(SAMPLE_INCIDENTS, client=client)


# ---------------------------------------------------------------------------
# _parse_json_response
# ---------------------------------------------------------------------------

def test_parse_json_clean_input():
    from extraction.extractor import _parse_json_response
    result = _parse_json_response(VALID_LLM_RESPONSE)
    assert isinstance(result, dict)
    assert "steps" in result


def test_parse_json_with_fences():
    from extraction.extractor import _parse_json_response
    fenced = f"```json\n{VALID_LLM_RESPONSE}\n```"
    result = _parse_json_response(fenced)
    assert "steps" in result


def test_parse_json_invalid_raises():
    from extraction.extractor import _parse_json_response
    with pytest.raises(ValueError):
        _parse_json_response("not valid json {{{")
