# backend/rag/retriever.py
#
# Given a raw incident description, finds the best matching cluster_id
# by embedding the text and querying the FAISS index.

import os
import json
import numpy as np

from embeddings.embedder import Embedder
from embeddings.faiss_store import FaissStore

CLUSTER_MAP_PATH = os.path.join(
    os.path.dirname(__file__), "..", "data", "generated_runbooks", "cluster_map.json"
)
FAISS_INDEX_DIR = os.path.join(
    os.path.dirname(__file__), "..", "data", "faiss_index"
)


class Retriever:
    def __init__(self):
        self.embedder = Embedder()
        self.faiss_store = FaissStore(index_dir=FAISS_INDEX_DIR)

        if not self.faiss_store.load():
            raise RuntimeError(
                "FAISS index not found. Run the pipeline first via POST /api/pipeline/run"
            )

        self.cluster_map = self._load_cluster_map()

    def _load_cluster_map(self) -> dict:
        if not os.path.exists(CLUSTER_MAP_PATH):
            raise RuntimeError("cluster_map.json not found. Run the pipeline first.")
        with open(CLUSTER_MAP_PATH, "r") as f:
            return json.load(f)

    def find_cluster(self, incident_text: str, top_k: int = 1) -> str:
        """Embed the text and return the cluster_id of the nearest match."""
        if not incident_text or not incident_text.strip():
            raise ValueError("incident_text cannot be empty")

        # encode() returns (384,) for a single string
        query_vector = self.embedder.encode(incident_text)
        distances, indices = self.faiss_store.search(query_vector, top_k=top_k)

        best_index = int(indices[0][0])
        if best_index == -1:
            raise ValueError("FAISS returned no results. The index may be empty.")

        cluster_id = self.cluster_map.get(str(best_index))
        if cluster_id is None:
            raise ValueError(
                f"FAISS position {best_index} has no entry in cluster_map.json. "
                "Re-run the pipeline."
            )
        return cluster_id

    def find_cluster_with_score(self, incident_text: str) -> tuple[str, float]:
        """Same as find_cluster but also returns the L2 distance."""
        if not incident_text or not incident_text.strip():
            raise ValueError("incident_text cannot be empty")

        query_vector = self.embedder.encode(incident_text)
        distances, indices = self.faiss_store.search(query_vector, top_k=1)

        best_index = int(indices[0][0])
        best_distance = float(distances[0][0])

        if best_index == -1:
            raise ValueError("FAISS returned no results.")

        cluster_id = self.cluster_map.get(str(best_index))
        if cluster_id is None:
            raise ValueError(f"No cluster_map entry for FAISS position {best_index}.")

        return cluster_id, best_distance
