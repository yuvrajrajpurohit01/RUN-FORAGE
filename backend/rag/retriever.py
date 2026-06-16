"""
backend/rag/retriever.py

Given a raw incident description (plain text), this module:
  1. Embeds it using the same sentence-transformer model used during indexing
  2. Queries the FAISS index to find the nearest cluster vector
  3. Returns the cluster_id of the best match

The cluster_id is then used by responder.py to fetch the right runbook.
"""

import os
import json
import numpy as np

from backend.embeddings.embedder import Embedder
from backend.embeddings.faiss_store import FaissStore


# Path where cluster_id → runbook_id mapping is stored.
# This file is written by the pipeline when it saves runbooks.
CLUSTER_MAP_PATH = os.path.join(
    os.path.dirname(__file__),
    "..",
    "data",
    "generated_runbooks",
    "cluster_map.json"
)

FAISS_INDEX_DIR = os.path.join(
    os.path.dirname(__file__),
    "..",
    "data",
    "faiss_index"
)


class Retriever:
    """
    Embeds a new incident and finds the most relevant runbook cluster.

    Usage:
        retriever = Retriever()
        cluster_id = retriever.find_cluster("database connection pool is timing out")
    """

    def __init__(self):
        self.embedder = Embedder()
        self.faiss_store = FaissStore(index_dir=FAISS_INDEX_DIR)

        # Load the FAISS index that was built during the pipeline run.
        # If it doesn't exist yet, the pipeline hasn't been run — raise clearly.
        if not self.faiss_store.load():
            raise RuntimeError(
                "FAISS index not found. Run the pipeline first via POST /api/pipeline/run"
            )

        # cluster_map maps FAISS position → cluster_id
        # e.g. { "0": "cluster_0", "1": "cluster_1", ... }
        self.cluster_map = self._load_cluster_map()

    def _load_cluster_map(self) -> dict:
        """Load the position → cluster_id mapping saved by the pipeline."""
        if not os.path.exists(CLUSTER_MAP_PATH):
            raise RuntimeError(
                "cluster_map.json not found. Run the pipeline first."
            )
        with open(CLUSTER_MAP_PATH, "r") as f:
            return json.load(f)

    def find_cluster(self, incident_text: str, top_k: int = 1) -> str:
        """
        Embed the incident text and return the cluster_id of the nearest match.

        Args:
            incident_text: Raw description of the new incident.
            top_k: How many nearest neighbors to retrieve (we use top 1 by default).

        Returns:
            cluster_id string, e.g. "cluster_0"

        Raises:
            ValueError: If the FAISS index is empty or no match is found.
        """
        if not incident_text or not incident_text.strip():
            raise ValueError("incident_text cannot be empty")

        # Embed the query — returns shape (1, embedding_dim)
        query_vector = self.embedder.encode(incident_text)

        # FAISS expects float32 numpy array with shape (n_queries, dim)
        query_vector = np.array([query_vector], dtype=np.float32)

        # Search returns (distances, indices) — indices are positions in the FAISS index
        distances, indices = self.faiss_store.search(query_vector, top_k=top_k)

        best_index = indices[0][0]  # top result, position in FAISS

        if best_index == -1:
            # FAISS returns -1 when the index is empty or search fails
            raise ValueError("FAISS returned no results. The index may be empty.")

        # Map FAISS position back to cluster_id
        cluster_id = self.cluster_map.get(str(best_index))

        if cluster_id is None:
            raise ValueError(
                f"FAISS index position {best_index} has no entry in cluster_map.json. "
                "The index and cluster map may be out of sync — re-run the pipeline."
            )

        return cluster_id

    def find_cluster_with_score(self, incident_text: str) -> tuple[str, float]:
        """
        Same as find_cluster but also returns the similarity distance.

        Lower distance = more similar (L2 distance in FAISS by default).
        Useful for showing a confidence hint in the UI.

        Returns:
            (cluster_id, distance)
        """
        if not incident_text or not incident_text.strip():
            raise ValueError("incident_text cannot be empty")

        query_vector = np.array(
            [self.embedder.encode(incident_text)], dtype=np.float32
        )

        distances, indices = self.faiss_store.search(query_vector, top_k=1)

        best_index = int(indices[0][0])
        best_distance = float(distances[0][0])

        if best_index == -1:
            raise ValueError("FAISS returned no results.")

        cluster_id = self.cluster_map.get(str(best_index))
        if cluster_id is None:
            raise ValueError(f"No cluster_map entry for FAISS position {best_index}.")

        return cluster_id, best_distance