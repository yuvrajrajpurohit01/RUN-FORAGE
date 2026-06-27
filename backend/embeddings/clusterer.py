# backend/embeddings/clusterer.py
#
# Responsible for:
#   - Running DBSCAN on a matrix of incident vectors
#   - Returning cluster assignments (which incident belongs to which cluster)
#   - Grouping incident IDs by cluster so the extraction layer gets clean batches
#
# Why DBSCAN (not K-Means)?
#   - K-Means requires you to decide k (number of clusters) upfront.
#     We don't know how many types of incidents we have.
#   - DBSCAN finds clusters automatically based on density.
#   - It also marks outliers as noise (cluster_id = -1) — lone incidents
#     that don't resemble any others. We skip those; they don't have enough
#     history to generate a useful runbook from.
#
# Used by:
#   - pipeline/run_pipeline.py

import numpy as np
from sklearn.cluster import DBSCAN
from sklearn.preprocessing import normalize


class Clusterer:
    def __init__(self, eps: float = 0.9, min_samples: int = 2):
        """
        Args:
            eps:         The maximum distance between two vectors for them
                         to be considered neighbours.
                         Lower → tighter clusters (fewer but more precise).
                         Higher → looser clusters (more incidents per group).
                         0.5 works well for normalized 384-dim vectors.
                         Tune this if clusters feel too broad or too narrow.

            min_samples: Minimum number of incidents needed to form a cluster.
                         Set to 2 — even 2 similar incidents can produce a
                         useful runbook. You can raise this to 3+ if you want
                         higher confidence in your clusters.
        """
        self.eps        = eps
        self.min_samples = min_samples

    def fit(self, vectors: np.ndarray) -> np.ndarray:
        """
        Run DBSCAN on the incident vectors.

        We L2-normalize the vectors first so that DBSCAN's Euclidean distance
        behaves like cosine similarity. This makes the clustering semantics-aware
        rather than magnitude-aware.

        Args:
            vectors: np.ndarray of shape (N, 384), dtype float32

        Returns:
            labels: np.ndarray of shape (N,) with integer cluster IDs.
                    -1 means the incident is noise (no cluster).
                    0, 1, 2 ... are valid cluster IDs.
        """
        print(f"[Clusterer] Running DBSCAN on {len(vectors)} vectors "
              f"(eps={self.eps}, min_samples={self.min_samples})...")

        # Normalize so distance ≈ cosine dissimilarity
        normed = normalize(vectors, norm="l2")

        db     = DBSCAN(eps=self.eps, min_samples=self.min_samples, metric="euclidean", n_jobs=-1)
        labels = db.fit_predict(normed)

        n_clusters = len(set(labels)) - (1 if -1 in labels else 0)
        n_noise    = np.sum(labels == -1)

        print(f"[Clusterer] Found {n_clusters} clusters, {n_noise} noise points.")

        return labels

    def group_by_cluster(
        self,
        labels: np.ndarray,
        incidents: list[dict],
    ) -> dict[int, list[dict]]:
        """
        Group incidents by their cluster label.
        Noise points (label == -1) are excluded.

        Args:
            labels:    np.ndarray of shape (N,) from fit()
            incidents: list of N incident dicts (same order as vectors passed to fit())

        Returns:
            dict mapping cluster_id (int) → list of incident dicts
            e.g. {
                    0: [inc_A, inc_B, inc_C],
                    1: [inc_D, inc_E],
                 }
        """
        clusters: dict[int, list[dict]] = {}

        for label, incident in zip(labels, incidents):
            if label == -1:
                # Noise — not enough neighbours to form a cluster. Skip.
                continue

            cluster_id = int(label)
            if cluster_id not in clusters:
                clusters[cluster_id] = []
            clusters[cluster_id].append(incident)

        # Log a quick summary
        for cid, incs in clusters.items():
            tags_preview = incs[0].get("tags", [])
            print(f"  Cluster {cid}: {len(incs)} incidents | sample tags: {tags_preview}")

        return clusters