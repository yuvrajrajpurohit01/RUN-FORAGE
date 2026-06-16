# backend/pipeline/run_pipeline.py
#
# End-to-end pipeline orchestrator for RunForge.
# Call run_pipeline() to go from raw JSON incident files
# all the way to saved runbooks on disk (and MongoDB if configured).
#
# Order of operations:
#   1. Load all incidents from JSON files in backend/data/sample_incidents/
#   2. Embed each incident using sentence-transformers
#   3. Build a FAISS index from those embeddings
#   4. Cluster the embeddings with DBSCAN
#   5. For each cluster → call OpenAI to extract consensus steps
#   6. Score each step by confidence (appeared_in / total_incidents)
#   7. Assemble a Runbook object and save it to disk + MongoDB

import os
import sys
import json
import logging
from datetime import datetime

# ---------------------------------------------------------------------------
# Make sure Python can find backend/ modules when this script is run directly
# ---------------------------------------------------------------------------
sys.path.append(os.path.join(os.path.dirname(__file__), ".."))

from ingestion.loader import load_all_incidents          # step 1
from embeddings.embedder import Embedder                 # step 2
from embeddings.faiss_store import FAISSStore            # step 3
from embeddings.clusterer import cluster_embeddings      # step 4
from extraction.extractor import extract_steps           # step 5
from runbooks.scorer import score_steps                  # step 6
from runbooks.generator import generate_runbook, save_runbook  # step 7

logging.basicConfig(level=logging.INFO, format="%(asctime)s [%(levelname)s] %(message)s")
log = logging.getLogger(__name__)

# ---------------------------------------------------------------------------
# Paths
# ---------------------------------------------------------------------------
DATA_DIR      = os.path.join(os.path.dirname(__file__), "..", "data", "sample_incidents")
FAISS_DIR     = os.path.join(os.path.dirname(__file__), "..", "data", "faiss_index")
RUNBOOKS_DIR  = os.path.join(os.path.dirname(__file__), "..", "data", "generated_runbooks")


def run_pipeline(save_to_mongo: bool = False) -> list[dict]:
    """
    Execute the full RunForge pipeline.

    Args:
        save_to_mongo: If True, also persist runbooks to MongoDB.
                       Set False by default so the pipeline works
                       without a live MongoDB connection.

    Returns:
        List of runbook dicts that were generated.
    """

    generated = []   # we'll collect finished runbooks here

    # ------------------------------------------------------------------
    # STEP 1 — Load incidents
    # ------------------------------------------------------------------
    log.info("Step 1/7 — Loading incidents from %s", DATA_DIR)
    incidents = load_all_incidents(DATA_DIR)

    if not incidents:
        log.error("No incidents found. Add JSON files to %s", DATA_DIR)
        return []

    log.info("Loaded %d incidents total", len(incidents))

    # ------------------------------------------------------------------
    # STEP 2 — Embed every incident
    # Each incident becomes a 384-dim float32 vector.
    # We embed   title + description + resolution_notes   concatenated,
    # giving the model the full context of each incident.
    # ------------------------------------------------------------------
    log.info("Step 2/7 — Embedding incidents")
    embedder = Embedder()   # loads all-MiniLM-L6-v2 once

    texts = [
        f"{inc['title']} {inc['description']} {inc['resolution_notes']}"
        for inc in incidents
    ]
    embeddings = embedder.encode(texts)   # shape: (n_incidents, 384)
    log.info("Embeddings shape: %s", embeddings.shape)

    # ------------------------------------------------------------------
    # STEP 3 — Build + save FAISS index
    # We save the index so the RAG layer can load it later without
    # re-embedding everything.
    # ------------------------------------------------------------------
    log.info("Step 3/7 — Building FAISS index")
    os.makedirs(FAISS_DIR, exist_ok=True)

    store = FAISSStore(dim=embeddings.shape[1])
    store.add(embeddings)
    store.save(FAISS_DIR)
    log.info("FAISS index saved to %s", FAISS_DIR)

    # ------------------------------------------------------------------
    # STEP 4 — Cluster with DBSCAN
    # cluster_embeddings() returns a list of integer labels,
    # one per incident.  Label -1 means "noise" (no cluster).
    # ------------------------------------------------------------------
    log.info("Step 4/7 — Clustering with DBSCAN")
    labels = cluster_embeddings(embeddings)

    # Group incidents by cluster label
    clusters: dict[int, list[dict]] = {}
    for idx, label in enumerate(labels):
        if label == -1:
            continue   # skip noise points
        clusters.setdefault(label, []).append(incidents[idx])

    log.info("Found %d clusters (noise points excluded)", len(clusters))

    if not clusters:
        log.warning(
            "DBSCAN found no clusters. "
            "Try lowering eps in clusterer.py or adding more incidents."
        )
        return []

    # ------------------------------------------------------------------
    # STEP 5 → 6 → 7 — Per-cluster: extract → score → generate → save
    # ------------------------------------------------------------------
    for cluster_id, cluster_incidents in clusters.items():
        log.info(
            "Processing cluster %d — %d incidents",
            cluster_id, len(cluster_incidents)
        )

        # STEP 5 — Call OpenAI to extract consensus resolution steps
        try:
            raw_steps = extract_steps(cluster_incidents)
            # raw_steps is a list of dicts:
            # [{"order": 1, "action": "...", "appeared_in": 7}, ...]
        except Exception as e:
            log.error("Extraction failed for cluster %d: %s", cluster_id, e)
            continue   # don't let one bad cluster kill the whole pipeline

        if not raw_steps:
            log.warning("No steps extracted for cluster %d, skipping", cluster_id)
            continue

        # STEP 6 — Score each step
        # confidence = appeared_in / total_incidents  (clamped 0.0–1.0)
        total = len(cluster_incidents)
        scored_steps = score_steps(raw_steps, total_incidents=total)

        # STEP 7 — Assemble Runbook object
        runbook = generate_runbook(
            cluster_id=str(cluster_id),
            incidents=cluster_incidents,
            scored_steps=scored_steps,
        )

        # Save to disk as JSON
        os.makedirs(RUNBOOKS_DIR, exist_ok=True)
        save_runbook(runbook, output_dir=RUNBOOKS_DIR)
        log.info("Runbook saved: %s", runbook["id"])

        # Optionally persist to MongoDB
        if save_to_mongo:
            _save_to_mongo(runbook)

        generated.append(runbook)

    log.info("Pipeline complete. %d runbooks generated.", len(generated))
    return generated


# ---------------------------------------------------------------------------
# Optional MongoDB save — only called when save_to_mongo=True
# ---------------------------------------------------------------------------
def _save_to_mongo(runbook: dict) -> None:
    """
    Upsert a runbook into MongoDB.
    Requires MONGO_URI in environment (set in backend/.env).
    Fails silently with a log warning so the pipeline doesn't crash
    if Mongo isn't running.
    """
    try:
        from pymongo import MongoClient
        uri = os.getenv("MONGO_URI", "mongodb://localhost:27017")
        client = MongoClient(uri, serverSelectionTimeoutMS=3000)
        db = client["runforge"]
        db["runbooks"].update_one(
            {"id": runbook["id"]},
            {"$set": runbook},
            upsert=True,
        )
        log.info("Runbook upserted to MongoDB: %s", runbook["id"])
    except Exception as e:
        log.warning("MongoDB save failed (skipping): %s", e)


# ---------------------------------------------------------------------------
# Run directly:  python backend/pipeline/run_pipeline.py
# ---------------------------------------------------------------------------
if __name__ == "__main__":
    results = run_pipeline(save_to_mongo=False)
    print(f"\n✅ Done. {len(results)} runbooks generated.\n")
    for rb in results:
        print(f"  • [{rb['cluster_id']}] {rb['title']}  ({rb['incident_count']} incidents, {len(rb['steps'])} steps)")