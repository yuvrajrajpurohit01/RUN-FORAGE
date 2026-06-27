# backend/embeddings/embedder.py
#
# Responsible for:
#   - Loading the sentence-transformers model (once, on startup)
#   - Converting an incident's text into a single float32 vector
#
# Used by:
#   - faiss_store.py  (to build the index)
#   - rag/retriever.py (to embed a new incoming incident at query time)

from sentence_transformers import SentenceTransformer
import numpy as np


# The model we chose: all-MiniLM-L6-v2
#   - Small and fast (~80MB)
#   - Outputs 384-dimensional vectors
#   - Good enough for semantic similarity on short text
MODEL_NAME = "all-MiniLM-L6-v2"


class Embedder:
    def __init__(self):
        # Load the model once when this object is created.
        # In FastAPI we create one Embedder on startup and reuse it —
        # loading the model on every request would be very slow.
        print(f"[Embedder] Loading model: {MODEL_NAME}")
        self.model = SentenceTransformer(MODEL_NAME)
        print("[Embedder] Model loaded.")

    def embed_incident(self, incident: dict) -> np.ndarray:
        """
        Combine the most meaningful fields of an incident into one string,
        then encode it into a 384-dim float32 vector.

        We combine title + description + resolution_notes because together
        they carry the full context of what happened and how it was fixed.
        Tags are appended as plain text too — they help separate clusters
        like "database" vs "auth" vs "deployment".

        Args:
            incident: a dict with keys matching the Incident schema

        Returns:
            np.ndarray of shape (384,), dtype float32
        """
        # Build a single string that represents the incident
        text = self._build_text(incident)

        # encode() returns a numpy array; we ensure float32 for FAISS
        vector = self.model.encode(text, convert_to_numpy=True).astype(np.float32)

        return vector

    def embed_text(self, text: str) -> np.ndarray:
        """
        Encode any raw string into a vector.
        Used at RAG query time when a user pastes a new incident description.

        Args:
            text: raw incident description string

        Returns:
            np.ndarray of shape (384,), dtype float32
        """
        return self.model.encode(text, convert_to_numpy=True).astype(np.float32)

    def embed_many(self, incidents: list[dict]) -> np.ndarray:
        """
        Embed a list of incidents in one batched call.
        sentence-transformers handles batching internally — much faster
        than calling embed_incident() in a loop.

        Args:
            incidents: list of incident dicts

        Returns:
            np.ndarray of shape (N, 384), dtype float32
        """
        texts = [self._build_text(inc) for inc in incidents]

        # batch_size=32 is a safe default for CPU
        vectors = self.model.encode(texts, batch_size=32, convert_to_numpy=True).astype(np.float32)

        return vectors

    def _build_text(self, incident: dict) -> str:
        """
        Internal helper: concatenates the fields we want the model to see.
        Keeping this in one place means we can tweak the format without
        touching embed_incident() and embed_many() separately.
        """
        title       = incident.get("title", "")
        description = incident.get("description", "")
        resolution  = incident.get("resolution_notes", "")
        tags        = " ".join(incident.get("tags", []))

        return f"{title}. {description}. Resolution: {resolution}. Tags: {tags}"

    def encode(self, text_or_texts) -> np.ndarray:
        """
        Unified encode() alias called by retriever.py and run_pipeline.py.
        Accepts a single string → returns (384,) vector.
        Accepts a list of strings → returns (N, 384) matrix.
        """
        if isinstance(text_or_texts, list):
            vectors = self.model.encode(
                text_or_texts, batch_size=32, convert_to_numpy=True
            ).astype(np.float32)
            return vectors
        return self.embed_text(text_or_texts)
