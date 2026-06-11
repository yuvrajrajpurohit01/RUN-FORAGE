# backend/embeddings/faiss_store.py
#
# Responsible for:
#   - Building a FAISS index from a batch of incident vectors
#   - Saving and loading the index to/from disk
#   - Searching the index at query time to find the nearest incident cluster
#
# FAISS (Facebook AI Similarity Search) is a library that lets you search
# millions of vectors by cosine/L2 similarity extremely fast.
# For our scale (hundreds of incidents), it's near-instant.
#
# Used by:
#   - pipeline/run_pipeline.py (build + save after clustering)
#   - rag/retriever.py         (load + search at query time)

import os
import faiss
import numpy as np


# Dimension of our vectors — must match the embedding model output.
# all-MiniLM-L6-v2 outputs 384-dimensional vectors.
VECTOR_DIM = 384

# Where to persist the index on disk
DEFAULT_INDEX_PATH = "backend/data/faiss_index/index.faiss"

# Alongside the FAISS index we also save the mapping:
#   FAISS internal integer ID → incident ID string
# Because FAISS only knows integers (0, 1, 2 ...) — not "INC-001"
DEFAULT_ID_MAP_PATH = "backend/data/faiss_index/id_map.npy"


class FAISSStore:
    def __init__(
        self,
        index_path: str = DEFAULT_INDEX_PATH,
        id_map_path: str = DEFAULT_ID_MAP_PATH,
    ):
        self.index_path  = index_path
        self.id_map_path = id_map_path

        # The FAISS index object (built or loaded)
        self.index: faiss.IndexFlatL2 | None = None

        # List where position i holds the incident ID for FAISS vector i
        # e.g. id_map[3] == "INC-007"
        self.id_map: list[str] = []

    # ------------------------------------------------------------------
    # Building the index
    # ------------------------------------------------------------------

    def build(self, vectors: np.ndarray, incident_ids: list[str]) -> None:
        """
        Build a flat L2 index from a batch of vectors.

        'Flat L2' means: no compression, exact nearest-neighbour search
        using Euclidean distance. Fine for our scale. If you ever have
        100k+ incidents you'd switch to IndexIVFFlat, but not now.

        Args:
            vectors:      np.ndarray of shape (N, 384), dtype float32
            incident_ids: list of N incident ID strings, in the same order
        """
        assert vectors.ndim == 2, "vectors must be 2D: (N, 384)"
        assert vectors.shape[1] == VECTOR_DIM, f"Expected dim {VECTOR_DIM}, got {vectors.shape[1]}"
        assert len(vectors) == len(incident_ids), "vectors and incident_ids must have the same length"

        print(f"[FAISSStore] Building index with {len(vectors)} vectors...")

        self.index  = faiss.IndexFlatL2(VECTOR_DIM)
        self.id_map = incident_ids

        # FAISS expects a contiguous float32 array
        self.index.add(np.ascontiguousarray(vectors))

        print(f"[FAISSStore] Index built. Total vectors: {self.index.ntotal}")

    # ------------------------------------------------------------------
    # Saving and loading
    # ------------------------------------------------------------------

    def save(self) -> None:
        """
        Persist the FAISS index and the ID map to disk.
        Call this after build() in the pipeline.
        """
        os.makedirs(os.path.dirname(self.index_path), exist_ok=True)

        faiss.write_index(self.index, self.index_path)
        np.save(self.id_map_path, np.array(self.id_map))

        print(f"[FAISSStore] Saved index  → {self.index_path}")
        print(f"[FAISSStore] Saved id_map → {self.id_map_path}")

    def load(self) -> None:
        """
        Load the FAISS index and ID map from disk.
        Call this in the FastAPI startup event (or RAG retriever).
        Raises FileNotFoundError if the files don't exist yet
        (i.e. the pipeline hasn't been run yet).
        """
        if not os.path.exists(self.index_path):
            raise FileNotFoundError(
                f"[FAISSStore] No index found at {self.index_path}. "
                "Run the pipeline first to generate it."
            )

        self.index  = faiss.read_index(self.index_path)
        self.id_map = np.load(self.id_map_path, allow_pickle=True).tolist()

        print(f"[FAISSStore] Loaded index with {self.index.ntotal} vectors.")

    # ------------------------------------------------------------------
    # Searching
    # ------------------------------------------------------------------

    def search(self, query_vector: np.ndarray, top_k: int = 5) -> list[dict]:
        """
        Find the top_k most similar incidents to a query vector.

        Args:
            query_vector: np.ndarray of shape (384,), dtype float32
                          (the embedding of the new incoming incident)
            top_k:        how many neighbours to return

        Returns:
            list of dicts, each with:
                {
                    "incident_id": "INC-007",   # matched incident
                    "distance":    0.312,        # L2 distance (lower = more similar)
                    "rank":        1             # 1 = closest
                }
            sorted by distance ascending (closest first)
        """
        if self.index is None:
            raise RuntimeError("[FAISSStore] Index not loaded. Call load() first.")

        # FAISS search expects shape (1, 384) — add batch dimension
        query = np.ascontiguousarray(query_vector.reshape(1, -1))

        distances, indices = self.index.search(query, top_k)

        # distances and indices are shape (1, top_k) — flatten them
        results = []
        for rank, (dist, idx) in enumerate(zip(distances[0], indices[0]), start=1):
            if idx == -1:
                # FAISS returns -1 when there aren't enough vectors in the index
                continue
            results.append({
                "incident_id": self.id_map[idx],
                "distance":    float(dist),
                "rank":        rank,
            })

        return results

    # ------------------------------------------------------------------
    # Utility
    # ------------------------------------------------------------------

    def is_ready(self) -> bool:
        """Returns True if an index is loaded and non-empty."""
        return self.index is not None and self.index.ntotal > 0