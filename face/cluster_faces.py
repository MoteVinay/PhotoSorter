from __future__ import annotations

import logging
from typing import List, Dict, Any, Tuple

import numpy as np
import hdbscan


# -----------------------------------------------------------------------------
# LOGGING
# -----------------------------------------------------------------------------

logger = logging.getLogger(__name__)


# -----------------------------------------------------------------------------
# CLUSTERING CORE
# -----------------------------------------------------------------------------

class FaceClusterer:
    """
    Clusters face embeddings using HDBSCAN
    and selects representative faces per cluster.
    """

    def __init__(
        self,
        min_cluster_size: int = 2,
        min_samples: int = 1,
        metric: str = "xyz",
    ) -> None:
        """Store clustering configuration for this face-clustering instance."""
        self.min_cluster_size = min_cluster_size
        self.min_samples = min_samples
        self.metric = metric

    # -------------------------------------------------------------------------
    # MAIN CLUSTERING FUNCTION
    # -------------------------------------------------------------------------

    def fit_predict(
        self,
        face_results: List[Dict[str, Any]],
    ) -> Tuple[
        List[Dict[str, Any]],
        Dict[int, Dict[str, Any]],
        Dict[int, Dict[str, Any]]
    ]:
        """
        Cluster face embeddings and derive one representative and centroid per cluster.

        Noise faces retain cluster ID ``-1`` and are excluded from the representative
        and centroid mappings. An empty input returns three empty collections.

        Returns:
            The input face records with cluster IDs, representative face records
            keyed by cluster ID, and centroid/size records keyed by cluster ID.
        """

        if not face_results:
            return [], {}, {}

        # ---------------------------------------------------------------------
        # BUILD EMBEDDING MATRIX
        # ---------------------------------------------------------------------

        embeddings = np.array([
            r["embedding"] for r in face_results
        ])
        embeddings = embeddings / np.linalg.norm(
            embeddings,
            axis=1,
            keepdims=True
        )

        # ---------------------------------------------------------------------
        # HDBSCAN
        # ---------------------------------------------------------------------

        # clusterer = hdbscan.HDBSCAN(
        #     allow_single_cluster = True,
        #     min_cluster_size=self.min_cluster_size,
        #     min_samples=self.min_samples,
        #     metric="cosine",
        # )

        clusterer = hdbscan.HDBSCAN(
            metric="euclidean",
            min_cluster_size=2,
            min_samples=1,
            # allow_single_cluster=True
        )

        labels = clusterer.fit_predict(embeddings)

        # ---------------------------------------------------------------------
        # ASSIGN CLUSTER IDS
        # ---------------------------------------------------------------------

        for r, cid in zip(face_results, labels):
            r["cluster_id"] = int(cid)

        # ---------------------------------------------------------------------
        # REPRESENTATIVE FACES
        # ---------------------------------------------------------------------

        representative_faces: Dict[int, Dict[str, Any]] = {}
        cluster_embeddings_map: Dict[int, List[np.ndarray]] = {}

        for r in face_results:

            cid = r["cluster_id"]

            if cid == -1:
                continue  # ignore noise

            # -------------------------------------------------------------
            # COLLECT EMBEDDINGS FOR CENTROID
            # -------------------------------------------------------------

            cluster_embeddings_map.setdefault(cid, []).append(
                r["embedding"]
            )

            # -------------------------------------------------------------
            # SELECT REPRESENTATIVE FACE
            # -------------------------------------------------------------

            if cid not in representative_faces:

                representative_faces[cid] = self._pack_face(r)

            else:

                if r["confidence"] > representative_faces[cid]["confidence"]:
                    representative_faces[cid] = self._pack_face(r)

        # ---------------------------------------------------------------------
        # CLUSTER EMBEDDINGS (CENTROIDS)
        # ---------------------------------------------------------------------

        cluster_embeddings = {}

        for cid, embs in cluster_embeddings_map.items():

            embs = np.array(embs)

            centroid = np.mean(embs, axis=0)

            centroid = self._l2_normalize(centroid)

            cluster_embeddings[cid] = {
                "cluster_embedding": centroid,
                "cluster_size": len(embs),
            }

        return (
            face_results,
            representative_faces,
            cluster_embeddings
        )

    # -------------------------------------------------------------------------
    # OUTLIER HANDLING (OPTIONAL STEP)
    # -------------------------------------------------------------------------

    def assign_singleton_outliers(
        self,
        clustered_results: List[Dict[str, Any]],
        representative_faces: Dict[int, Dict[str, Any]],
        cluster_embeddings,
        confidence_threshold: float = 0.77,
    ) -> Tuple[
        List[Dict[str, Any]],
        Dict[int, Dict[str, Any]],
        Dict[int, Dict[str, Any]]
    ]:
        """
        Promote qualifying noise faces into individual singleton clusters.

        Each face whose cluster ID is ``-1`` and confidence meets the threshold
        receives a new cluster ID, representative record, and normalized embedding.

        Returns:
            The updated face records, representative mapping, and cluster
            embedding mapping.
        """

        # -------------------------------------------------------------------------
        # STEP 1: COLLECT OUTLIERS
        # -------------------------------------------------------------------------

        outliers = [
            r for r in clustered_results
            if r["cluster_id"] == -1
            and r["confidence"] >= confidence_threshold
        ]

        if not outliers:
            return clustered_results, representative_faces, cluster_embeddings

        # -------------------------------------------------------------------------
        # STEP 2: START CLUSTER IDS
        # -------------------------------------------------------------------------

        next_cluster_id = (
            max(representative_faces.keys(), default=-1) + 1
        )

        # -------------------------------------------------------------------------
        # OUTPUT STRUCTURES
        # -------------------------------------------------------------------------

        cluster_embedding_map = {}
        new_representatives = {}

        # -------------------------------------------------------------------------
        # STEP 3: ASSIGN IDS + BUILD STRUCTURES
        # -------------------------------------------------------------------------

        for r in outliers:

            cid = next_cluster_id
            next_cluster_id += 1

            # assign cluster id back
            r["cluster_id"] = cid

            # representative face
            rep = self._pack_face(r)

            new_representatives[cid] = rep

            # collect embedding for centroid
            cluster_embedding_map[cid] = [r["embedding"]]

            logger.info(
                f"Outlier promoted → cluster {cid} "
                f"(face_id={r['face_id']})"
            )

        # -------------------------------------------------------------------------
        # STEP 4: COMPUTE CLUSTER EMBEDDINGS (LIKE YOUR LOGIC)
        # -------------------------------------------------------------------------

        for cid, embs in cluster_embedding_map.items():

            embs = np.array(embs)

            centroid = np.mean(embs, axis=0)

            centroid = self._l2_normalize(centroid)

            cluster_embeddings[cid] = {
                "cluster_embedding": centroid,
                "cluster_size": len(embs),
            }

        # -------------------------------------------------------------------------
        # STEP 5: MERGE REPRESENTATIVES
        # -------------------------------------------------------------------------

        representative_faces.update(new_representatives)

        return (
            clustered_results,
            representative_faces,
            cluster_embeddings
        )
    # -------------------------------------------------------------------------
    # UTILS
    # -------------------------------------------------------------------------

    def _l2_normalize(self, v: np.ndarray) -> np.ndarray:
        """Return a unit-length copy of a vector, leaving a zero vector unchanged."""
        norm = np.linalg.norm(v)
        return v / norm if norm > 0 else v

    def _pack_face(self, r: Dict[str, Any]) -> Dict[str, Any]:
        """Select the image, face ID, confidence, and bounding box for a representative."""

        return {
            "image_path": r["image_path"],
            "face_id": r["face_id"],
            "confidence": r["confidence"],
            "bbox": r["bbox"],
        }