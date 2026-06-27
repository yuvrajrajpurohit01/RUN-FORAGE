# backend/tests/test_rag.py
#
# Tests for the RAG layer — retriever.py and responder.py.
# FAISS, Embedder, and OpenAI are all mocked.

import json
import pytest
import numpy as np
from unittest.mock import MagicMock, patch, mock_open


# ---------------------------------------------------------------------------
# Shared fixtures
# ---------------------------------------------------------------------------

SAMPLE_RUNBOOK = {
    "id": "abc123",
    "title": "Runbook: database / postgres",
    "cluster_id": "cluster_0",
    "severity": "P1",
    "tags": ["database", "postgres"],
    "incident_count": 5,
    "steps": [
        {"order": 1, "action": "Restart connection pool", "confidence": 1.0, "appeared_in": 5, "total_incidents": 5},
        {"order": 2, "action": "Check for slow queries",  "confidence": 0.6, "appeared_in": 3, "total_incidents": 5},
    ],
    "created_at": "2024-01-01T00:00:00+00:00",
}

CLUSTER_MAP = {"0": "cluster_0", "1": "cluster_1", "2": "cluster_0"}


# ---------------------------------------------------------------------------
# Retriever tests
# ---------------------------------------------------------------------------

class TestRetriever:

    def _make_retriever(self, cluster_map=None):
        """Build a Retriever with all external dependencies mocked."""
        if cluster_map is None:
            cluster_map = CLUSTER_MAP

        with patch("rag.retriever.Embedder") as MockEmbedder, \
             patch("rag.retriever.FaissStore") as MockFaiss, \
             patch("rag.retriever.os.path.exists", return_value=True), \
             patch("builtins.open", mock_open(read_data=json.dumps(cluster_map))):

            mock_embedder = MagicMock()
            mock_embedder.encode.return_value = np.zeros((384,), dtype=np.float32)
            MockEmbedder.return_value = mock_embedder

            mock_store = MagicMock()
            mock_store.load.return_value = True
            mock_store.search.return_value = (
                np.array([[0.12]], dtype=np.float32),
                np.array([[0]], dtype=np.int64),
            )
            MockFaiss.return_value = mock_store

            from rag.retriever import Retriever
            retriever = Retriever()
            retriever.embedder = mock_embedder
            retriever.faiss_store = mock_store
            retriever.cluster_map = cluster_map
            return retriever

    def test_find_cluster_returns_string(self):
        retriever = self._make_retriever()
        result = retriever.find_cluster("database connection timeout")
        assert isinstance(result, str)

    def test_find_cluster_returns_correct_cluster(self):
        retriever = self._make_retriever()
        # FAISS returns index 0, cluster_map["0"] = "cluster_0"
        result = retriever.find_cluster("database connection timeout")
        assert result == "cluster_0"

    def test_find_cluster_empty_text_raises(self):
        retriever = self._make_retriever()
        with pytest.raises(ValueError, match="cannot be empty"):
            retriever.find_cluster("")

    def test_find_cluster_whitespace_raises(self):
        retriever = self._make_retriever()
        with pytest.raises(ValueError, match="cannot be empty"):
            retriever.find_cluster("   ")

    def test_find_cluster_faiss_minus_one_raises(self):
        retriever = self._make_retriever()
        retriever.faiss_store.search.return_value = (
            np.array([[0.0]], dtype=np.float32),
            np.array([[-1]], dtype=np.int64),
        )
        with pytest.raises(ValueError, match="no results"):
            retriever.find_cluster("some incident")

    def test_find_cluster_with_score_returns_tuple(self):
        retriever = self._make_retriever()
        result = retriever.find_cluster_with_score("database connection timeout")
        assert isinstance(result, tuple)
        assert len(result) == 2

    def test_find_cluster_with_score_distance_is_float(self):
        retriever = self._make_retriever()
        _, distance = retriever.find_cluster_with_score("database connection timeout")
        assert isinstance(distance, float)

    def test_find_cluster_missing_map_entry_raises(self):
        retriever = self._make_retriever(cluster_map={})
        with pytest.raises(ValueError, match="cluster_map"):
            retriever.find_cluster("some incident")


# ---------------------------------------------------------------------------
# Responder tests
# ---------------------------------------------------------------------------

class TestResponder:

    ADAPTED_RESPONSE = json.dumps({
        "runbook_title": "Runbook: database / postgres",
        "summary": "This runbook addresses connection pool exhaustion.",
        "steps": [
            {"order": 1, "action": "Restart connection pool", "confidence": 1.0, "why": "Clears stuck connections"},
        ]
    })

    def _make_responder(self):
        """Build a Responder with OpenAI mocked."""
        with patch("rag.responder.OpenAI") as MockOpenAI:
            mock_client = MagicMock()
            mock_choice = MagicMock()
            mock_choice.message.content = self.ADAPTED_RESPONSE
            mock_client.chat.completions.create.return_value = MagicMock(
                choices=[mock_choice]
            )
            MockOpenAI.return_value = mock_client

            from rag.responder import Responder
            responder = Responder()
            responder.client = mock_client
            return responder

    def test_respond_returns_dict(self, tmp_path):
        responder = self._make_responder()

        runbook_path = tmp_path / "cluster_0.json"
        runbook_path.write_text(json.dumps(SAMPLE_RUNBOOK))

        with patch("rag.responder.RUNBOOKS_DIR", str(tmp_path)):
            result = responder.respond("cluster_0", "database connection pool exhausted")

        assert isinstance(result, dict)

    def test_respond_has_steps(self, tmp_path):
        responder = self._make_responder()

        runbook_path = tmp_path / "cluster_0.json"
        runbook_path.write_text(json.dumps(SAMPLE_RUNBOOK))

        with patch("rag.responder.RUNBOOKS_DIR", str(tmp_path)):
            result = responder.respond("cluster_0", "database connection pool exhausted")

        assert "steps" in result

    def test_respond_has_summary(self, tmp_path):
        responder = self._make_responder()

        runbook_path = tmp_path / "cluster_0.json"
        runbook_path.write_text(json.dumps(SAMPLE_RUNBOOK))

        with patch("rag.responder.RUNBOOKS_DIR", str(tmp_path)):
            result = responder.respond("cluster_0", "database connection pool exhausted")

        assert "summary" in result

    def test_respond_attaches_metadata(self, tmp_path):
        responder = self._make_responder()

        runbook_path = tmp_path / "cluster_0.json"
        runbook_path.write_text(json.dumps(SAMPLE_RUNBOOK))

        with patch("rag.responder.RUNBOOKS_DIR", str(tmp_path)):
            result = responder.respond("cluster_0", "database connection pool exhausted")

        assert result["cluster_id"] == "cluster_0"
        assert result["source_runbook_id"] == "abc123"

    def test_respond_missing_runbook_raises(self, tmp_path):
        responder = self._make_responder()

        with patch("rag.responder.RUNBOOKS_DIR", str(tmp_path)):
            with pytest.raises(FileNotFoundError):
                responder.respond("cluster_99", "some incident")

    def test_respond_handles_markdown_fenced_json(self, tmp_path):
        responder = self._make_responder()
        fenced = f"```json\n{self.ADAPTED_RESPONSE}\n```"
        responder.client.chat.completions.create.return_value = MagicMock(
            choices=[MagicMock(message=MagicMock(content=fenced))]
        )

        runbook_path = tmp_path / "cluster_0.json"
        runbook_path.write_text(json.dumps(SAMPLE_RUNBOOK))

        with patch("rag.responder.RUNBOOKS_DIR", str(tmp_path)):
            result = responder.respond("cluster_0", "database issue")

        assert "steps" in result
