# backend/pipeline/run_pipeline.py
#
# End-to-end pipeline orchestrator for RunForge.
# Run with:  python -m pipeline.run_pipeline   (from backend/ directory)
#
# Steps:
#   1. Load incidents from JSON files
#   2. Embed each incident (sentence-transformers)
#   3. Build + save FAISS index
#   4. Write cluster_map.json (FAISS position â†’ cluster_id) for RAG layer
#   5. Cluster embeddings with DBSCAN
#   6. For each cluster â†’ call OpenAI to extract consensus steps
#   7. Score + assemble Runbook â†’ save to disk

import os
import sys
import json
import logging
from datetime import datetime

sys.path.insert(0, os.path.dirname(os.path.dirname(__file__)))

from ingestion.loader import load_all_incidents
from ingestion.schema import Incident
from embeddings.embedder import Embedder
from embeddings.faiss_store import FaissStore
from embeddings.clusterer import Clusterer
from extraction.extractor import extract_steps
from runbooks.generator import generate_runbook

logging.basicConfig(level=logging.INFO, format="%(asctime)s [%(levelname)s] %(message)s")
log = logging.getLogger(__name__)

BASE_DIR         = os.path.dirname(os.path.dirname(__file__))
DATA_DIR         = os.path.join(BASE_DIR, "data", "sample_incidents")
FAISS_DIR        = os.path.join(BASE_DIR, "data", "faiss_index")
RUNBOOKS_DIR     = os.path.join(BASE_DIR, "data", "generated_runbooks")
CLUSTER_MAP_PATH = os.path.join(RUNBOOKS_DIR, "cluster_map.json")


def run_pipeline(save_to_mongo: bool = False) -> list:
    """
    Execute the full RunForge pipeline.

    Returns:
        List of Runbook objects generated.
    """
    generated = []

    # ------------------------------------------------------------------
    # STEP 1 â€” Load incidents
    # ------------------------------------------------------------------
    log.info("Step 1/7 â€” Loading incidents from %s", DATA_DIR)
    incidents = load_all_incidents(DATA_DIR)   # list[Incident] (Pydantic objects)

    if not incidents:
        log.error("No incidents found in %s", DATA_DIR)
        return []

    # Convert to dicts for embedding and clustering (sentence-transformers needs strings)
    incident_dicts = [inc.model_dump() for inc in incidents]
    log.info("Loaded %d incidents", len(incident_dicts))

    # ------------------------------------------------------------------
    # STEP 2 â€” Embed
    # ------------------------------------------------------------------
    log.info("Step 2/7 â€” Embedding incidents")
    embedder = Embedder()

    texts = [
        f"{inc['title']} {inc['description']} {inc['resolution_notes']}"
        for inc in incident_dicts
    ]
    embeddings = embedder.encode(texts)   # shape: (N, 384)
    log.info("Embeddings shape: %s", embeddings.shape)

    # ------------------------------------------------------------------
    # STEP 3 â€” Build + save FAISS index
    # ------------------------------------------------------------------
    log.info("Step 3/7 â€” Building FAISS index")
    os.makedirs(FAISS_DIR, exist_ok=True)

    incident_ids = [inc["id"] for inc in incident_dicts]
    store = FaissStore(index_dir=FAISS_DIR)
    store.build(embeddings, incident_ids)
    store.save()
    log.info("FAISS index saved to %s", FAISS_DIR)

    # ------------------------------------------------------------------
    # STEP 4 â€” Cluster with DBSCAN
    # ------------------------------------------------------------------
    log.info("Step 4/7 â€” Clustering with DBSCAN")
    clusterer = Clusterer(eps=0.9, min_samples=2)
    labels = clusterer.fit(embeddings)

    # Group incident DICTS by cluster label (skip noise = -1)
    clustered_dicts: dict[int, list[dict]] = {}
    for idx, label in enumerate(labels):
        if label == -1:
            continue
        clustered_dicts.setdefault(int(label), []).append(incident_dicts[idx])

    log.info("Found %d clusters (noise excluded)", len(clustered_dicts))

    if not clustered_dicts:
        log.warning("DBSCAN found no clusters. Try lowering eps in clusterer.py.")
        return []

    # ------------------------------------------------------------------
    # STEP 5 â€” Write cluster_map.json
    # Maps FAISS vector position â†’ cluster_id string ("0", "1", ...)
    # retriever.py loads this to translate FAISS results back to cluster IDs
    # ------------------------------------------------------------------
    log.info("Step 5/7 â€” Writing cluster_map.json")
    os.makedirs(RUNBOOKS_DIR, exist_ok=True)

    cluster_map = {}
    for faiss_pos, label in enumerate(labels):
        if label != -1:
            # BUG FIX: store bare cluster ID ("0", "1") â€” no "cluster_" prefix here.
            # The prefix is added at display/file-naming time only, not in the map.
            cluster_map[str(faiss_pos)] = str(int(label))

    with open(CLUSTER_MAP_PATH, "w") as f:
        json.dump(cluster_map, f, indent=2)
    log.info("cluster_map.json written â†’ %s", CLUSTER_MAP_PATH)

    # ------------------------------------------------------------------
    # STEP 6+7 â€” Per cluster: extract â†’ generate â†’ save
    # ------------------------------------------------------------------
    for cluster_id, cluster_incident_dicts in clustered_dicts.items():
        log.info("Processing cluster %d â€” %d incidents", cluster_id, len(cluster_incident_dicts))

        # Extract consensus steps via LLM (dicts are fine here)
        try:
            raw_steps = extract_steps(cluster_incident_dicts)
        except Exception as e:
            log.error("Extraction failed for cluster %d: %s", cluster_id, e)
            continue

        if not raw_steps:
            log.warning("No steps extracted for cluster %d, skipping", cluster_id)
            continue

        llm_extraction = {
            "steps": raw_steps,
            "total_incidents": len(cluster_incident_dicts),
        }

        # BUG FIX 1: pass only THIS cluster's incidents, not all 45.
        # generator._build_title(), _majority_severity(), _union_tags() all
        # derive metadata from whatever incidents list you pass in.
        # Passing the full list caused every runbook to show the same
        # dominant tags across all categories ("database / auth").
        #
        # BUG FIX 2: pass bare str(cluster_id) â€” no "cluster_" prefix.
        # The old code passed f"cluster_{cluster_id}" which then got stored
        # as cluster_id="cluster_0", and any code printing f"cluster_{rb.cluster_id}"
        # produced "cluster_cluster_0".
        cluster_incidents_pydantic = [Incident(**d) for d in cluster_incident_dicts]

        try:
            runbook = generate_runbook(
                cluster_id=str(cluster_id),             # "0", "1", "2" â€” clean
                incidents=cluster_incidents_pydantic,   # only THIS cluster's incidents
                llm_extraction=llm_extraction,
            )
        except Exception as e:
            log.error("Runbook generation failed for cluster %d: %s", cluster_id, e)
            continue

        # Save a copy as cluster_<id>.json so responder.py can load by cluster_id
        cluster_file = os.path.join(RUNBOOKS_DIR, f"cluster_{cluster_id}.json")
        with open(cluster_file, "w") as f:
            json.dump(runbook.model_dump(), f, indent=2)
        log.info("Saved runbook â†’ %s", cluster_file)

        if save_to_mongo:
            _save_to_mongo(runbook.model_dump())

        generated.append(runbook)

    log.info("Pipeline complete. %d runbooks generated.", len(generated))
    return generated


def _save_to_mongo(runbook: dict) -> None:
    try:
        from pymongo import MongoClient
        uri = os.getenv("MONGO_URI", "mongodb://localhost:27017")
        client = MongoClient(uri, serverSelectionTimeoutMS=3000)
        db = client["runforge"]
        db["runbooks"].update_one({"id": runbook["id"]}, {"$set": runbook}, upsert=True)
        log.info("Runbook upserted to MongoDB: %s", runbook["id"])
    except Exception as e:
        log.warning("MongoDB save failed (skipping): %s", e)


if __name__ == "__main__":
    results = run_pipeline(save_to_mongo=False)
    print(f"\nâœ… Done. {len(results)} runbooks generated.\n")
    for rb in results:
        # cluster_id is now "0", "1" etc â€” prefix added here for display only
        print(f"  â€¢ [cluster_{rb.cluster_id}] {rb.title}  ({rb.incident_count} incidents, {len(rb.steps)} steps)")