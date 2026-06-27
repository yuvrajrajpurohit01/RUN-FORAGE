# backend/embeddings/faiss_store.py
#
# Single class: FaissStore
# Handles build, save, load, and search of the FAISS vector index.
#
# Naming note: class is FaissStore everywhere (was FAISSStore in old version).
# Constructor accepts index_dir for convenience — derives file paths internally.

import os
import json
import faiss
import numpy as np

VECTOR_DIM = 384  # all-MiniLM-L6-v2 output size

INDEX_FILENAME  = "index.faiss"
ID_MAP_FILENAME = "id_map.json"  # FAISS position → incident ID


class FaissStore:
    def __init__(self, index_dir: str = "./data/faiss_index"):
        self.index_dir  = index_dir
        self.index_path = os.path.join(index_dir, INDEX_FILENAME)
        self.id_map_path = os.path.join(index_dir, ID_MAP_FILENAME)

        self.index: faiss.IndexFlatL2 | None = None
        self.id_map: list[str] = []  # position i → incident ID string

    # ------------------------------------------------------------------
    # Build
    # ------------------------------------------------------------------

    def build(self, vectors: np.ndarray, incident_ids: list[str]) -> None:
        """Build a flat L2 index from vectors + matching incident ID list."""
        assert vectors.ndim == 2 and vectors.shape[1] == VECTOR_DIM
        assert len(vectors) == len(incident_ids)

        print(f"[FaissStore] Building index with {len(vectors)} vectors...")
        self.index  = faiss.IndexFlatL2(VECTOR_DIM)
        self.id_map = list(incident_ids)
        self.index.add(np.ascontiguousarray(vectors, dtype=np.float32))
        print(f"[FaissStore] Index built. Total vectors: {self.index.ntotal}")

    def add(self, vectors: np.ndarray) -> None:
        """
        Add vectors without explicit IDs — IDs are auto-assigned as '0','1',...
        Used by run_pipeline.py which builds embeddings before knowing IDs.
        """
        ids = [str(i) for i in range(len(vectors))]
        self.build(vectors, ids)

    # ------------------------------------------------------------------
    # Save / Load
    # ------------------------------------------------------------------

    def save(self, index_dir: str | None = None) -> None:
        """Persist index and id_map to disk. Optionally override directory."""
        if index_dir:
            self.index_dir   = index_dir
            self.index_path  = os.path.join(index_dir, INDEX_FILENAME)
            self.id_map_path = os.path.join(index_dir, ID_MAP_FILENAME)

        os.makedirs(self.index_dir, exist_ok=True)
        faiss.write_index(self.index, self.index_path)
        with open(self.id_map_path, "w") as f:
            json.dump(self.id_map, f)

        print(f"[FaissStore] Saved index  → {self.index_path}")
        print(f"[FaissStore] Saved id_map → {self.id_map_path}")

    def load(self, index_dir: str | None = None) -> bool:
        """
        Load index and id_map from disk.
        Returns True on success, False if files don't exist yet.
        """
        if index_dir:
            self.index_dir   = index_dir
            self.index_path  = os.path.join(index_dir, INDEX_FILENAME)
            self.id_map_path = os.path.join(index_dir, ID_MAP_FILENAME)

        if not os.path.exists(self.index_path):
            return False

        self.index = faiss.read_index(self.index_path)
        with open(self.id_map_path, "r") as f:
            self.id_map = json.load(f)

        print(f"[FaissStore] Loaded index with {self.index.ntotal} vectors.")
        return True

    # ------------------------------------------------------------------
    # Search
    # ------------------------------------------------------------------

    def search(self, query_vector: np.ndarray, top_k: int = 5):
        """
        Returns (distances, indices) arrays — shape (1, top_k) each.
        Compatible with both retriever.py and direct pipeline use.
        """
        if self.index is None:
            raise RuntimeError("[FaissStore] Index not loaded. Call load() or build() first.")

        query = np.ascontiguousarray(query_vector.reshape(1, -1), dtype=np.float32)
        distances, indices = self.index.search(query, top_k)
        return distances, indices

    def is_ready(self) -> bool:
        return self.index is not None and self.index.ntotal > 0
