# backend/tests/test_embedder.py
#
# Tests for the Embedder class.
# We mock SentenceTransformer so these tests run without downloading the model.

import numpy as np
import pytest
from unittest.mock import MagicMock, patch


# ---------------------------------------------------------------------------
# Fixtures
# ---------------------------------------------------------------------------

@pytest.fixture
def mock_embedder():
    """
    Return an Embedder instance with SentenceTransformer mocked out.
    The mock model returns a fixed 384-dim zero vector for any input.
    """
    with patch("embeddings.embedder.SentenceTransformer") as MockST:
        mock_model = MagicMock()
        # encode() returns a 384-dim float32 array
        mock_model.encode.return_value = np.zeros((384,), dtype=np.float32)
        MockST.return_value = mock_model

        from embeddings.embedder import Embedder
        embedder = Embedder()
        embedder.model = mock_model
        yield embedder


SAMPLE_INCIDENT = {
    "id": "INC-001",
    "title": "Postgres connection pool exhausted",
    "description": "All DB connections consumed. API latency spiked.",
    "severity": "P1",
    "tags": ["database", "postgres"],
    "resolution_notes": "Restarted pgBouncer. Added query timeout.",
    "source": "manual",
    "created_at": "2024-01-10",
}


# ---------------------------------------------------------------------------
# embed_incident
# ---------------------------------------------------------------------------

def test_embed_incident_returns_ndarray(mock_embedder):
    vector = mock_embedder.embed_incident(SAMPLE_INCIDENT)
    assert isinstance(vector, np.ndarray)


def test_embed_incident_correct_shape(mock_embedder):
    mock_embedder.model.encode.return_value = np.zeros((384,), dtype=np.float32)
    vector = mock_embedder.embed_incident(SAMPLE_INCIDENT)
    assert vector.shape == (384,)


def test_embed_incident_dtype_float32(mock_embedder):
    mock_embedder.model.encode.return_value = np.zeros((384,), dtype=np.float64)
    vector = mock_embedder.embed_incident(SAMPLE_INCIDENT)
    assert vector.dtype == np.float32


# ---------------------------------------------------------------------------
# embed_text
# ---------------------------------------------------------------------------

def test_embed_text_returns_ndarray(mock_embedder):
    mock_embedder.model.encode.return_value = np.zeros((384,), dtype=np.float32)
    vector = mock_embedder.embed_text("database connection timeout")
    assert isinstance(vector, np.ndarray)
    assert vector.shape == (384,)


def test_embed_text_empty_string(mock_embedder):
    mock_embedder.model.encode.return_value = np.zeros((384,), dtype=np.float32)
    # Should not raise — empty string is valid input
    vector = mock_embedder.embed_text("")
    assert vector.shape == (384,)


# ---------------------------------------------------------------------------
# embed_many
# ---------------------------------------------------------------------------

def test_embed_many_returns_matrix(mock_embedder):
    mock_embedder.model.encode.return_value = np.zeros((3, 384), dtype=np.float32)
    incidents = [SAMPLE_INCIDENT, SAMPLE_INCIDENT, SAMPLE_INCIDENT]
    vectors = mock_embedder.embed_many(incidents)
    assert vectors.shape == (3, 384)


def test_embed_many_dtype_float32(mock_embedder):
    mock_embedder.model.encode.return_value = np.zeros((2, 384), dtype=np.float64)
    vectors = mock_embedder.embed_many([SAMPLE_INCIDENT, SAMPLE_INCIDENT])
    assert vectors.dtype == np.float32


# ---------------------------------------------------------------------------
# encode (unified alias)
# ---------------------------------------------------------------------------

def test_encode_single_string(mock_embedder):
    mock_embedder.model.encode.return_value = np.zeros((384,), dtype=np.float32)
    vector = mock_embedder.encode("auth service returning 401")
    assert vector.shape == (384,)


def test_encode_list_of_strings(mock_embedder):
    mock_embedder.model.encode.return_value = np.zeros((2, 384), dtype=np.float32)
    vectors = mock_embedder.encode(["incident one", "incident two"])
    assert vectors.shape == (2, 384)


# ---------------------------------------------------------------------------
# _build_text
# ---------------------------------------------------------------------------

def test_build_text_contains_title(mock_embedder):
    text = mock_embedder._build_text(SAMPLE_INCIDENT)
    assert "Postgres connection pool exhausted" in text


def test_build_text_contains_resolution(mock_embedder):
    text = mock_embedder._build_text(SAMPLE_INCIDENT)
    assert "Restarted pgBouncer" in text


def test_build_text_contains_tags(mock_embedder):
    text = mock_embedder._build_text(SAMPLE_INCIDENT)
    assert "database" in text
    assert "postgres" in text


def test_build_text_missing_fields(mock_embedder):
    # Should not crash on missing optional fields
    text = mock_embedder._build_text({})
    assert isinstance(text, str)
