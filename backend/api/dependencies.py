"""
backend/api/dependencies.py

Shared objects that every route needs — embedder, config, runbook dir path.
FastAPI's dependency injection system will call these functions and pass
the return value straight into whatever route asks for it.

Why do this instead of just importing globally?
  - Avoids loading the sentence-transformer model multiple times
  - Makes it easy to swap objects in tests (just override the dependency)
  - Keeps route files clean — they just declare what they need
"""

from functools import lru_cache
from pathlib import Path

from backend.config import Config
from backend.embeddings.embedder import Embedder
from backend.embeddings.faiss_store import FaissStore


@lru_cache(maxsize=1)
def get_config() -> Config:
    """Load .env config once and reuse forever."""
    return Config()


@lru_cache(maxsize=1)
def get_embedder() -> Embedder:
    """
    Load the sentence-transformer model once at startup.
    lru_cache(maxsize=1) means this function runs exactly once —
    every subsequent call gets the same Embedder object back.
    Loading the model takes ~2s, so we never want to do it per-request.
    """
    return Embedder()


@lru_cache(maxsize=1)
def get_faiss_store() -> FaissStore:
    """
    Return the FAISS index store.
    The store loads the saved index from disk on first call.
    If no index exists yet (pipeline hasn't run), it stays empty
    and routes that need it should handle that gracefully.
    """
    config = get_config()
    store = FaissStore(index_dir=config.FAISS_INDEX_DIR)

    # Try to load an existing index from disk — silently skip if none yet
    try:
        store.load()
    except FileNotFoundError:
        pass  # Pipeline hasn't run yet — that's fine

    return store


def get_runbooks_dir() -> Path:
    """Return the path where generated runbook JSON files live."""
    config = get_config()
    path = Path(config.RUNBOOKS_DIR)
    path.mkdir(parents=True, exist_ok=True)
    return path