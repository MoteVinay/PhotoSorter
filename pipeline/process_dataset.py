from __future__ import annotations

import logging
from pathlib import Path
from typing import Any, Dict, List, Optional

import cv2
import numpy as np
from pipeline.unzip import DatasetExtractor
from face.detect_face import InsightFaceDetector
from face.cluster_faces import FaceClusterer

from database.face_db import FaceDB


# -----------------------------------------------------------------------------
# LOGGING
# -----------------------------------------------------------------------------

logging.basicConfig(
    level=logging.INFO,
    format="%(asctime)s | %(levelname)s | %(message)s"
)

logger = logging.getLogger(__name__)


# -----------------------------------------------------------------------------
# MAIN PIPELINE
# -----------------------------------------------------------------------------

class FaceProcessingPipeline:
    """
    End-to-end pipeline for a ZIP archive or an existing image directory:

    ZIP → Extract → Photos DB → Face Detection →
    Clustering → Cluster DB → Mapping → Visualization
    """

    def __init__(
        self,
        dataset_uid: str,
        zip_path: Optional[str | Path] = None,
        input_dir: str | Path = "input",
        output_dir: str | Path = "output",
    ) -> None:
        """Configure paths for a ZIP archive or an existing image directory."""
        self.dataset_uid = dataset_uid
        self.zip_path = None if zip_path == None else Path(zip_path).resolve()
        self.input_dir = Path(input_dir).resolve()
        self.output_dir = Path(output_dir).resolve()

        self.db = FaceDB()

        self.extractor = DatasetExtractor(
            extract_dir=self.input_dir
        )

        self.detector = InsightFaceDetector()

        self.clusterer = FaceClusterer()
        print("Pipeline initialized with source:", zip_path or input_dir)
    # -------------------------------------------------------------------------
    # RUN PIPELINE
    # -------------------------------------------------------------------------

    def run(self) -> List[Dict[str, Any]]:
        """Analyze the dataset, persist clusters and mappings, and create its grid.

        Returns:
            Face records with their assigned cluster IDs.
        """

        # ---------------------------------------------------------------------
        # 1. EXTRACT ZIP
        # ---------------------------------------------------------------------

        if self.zip_path is not None:
            logger.info("Step 1: Extracting dataset...")
            dataset_path = self.extractor.extract(self.zip_path)
            print(f"Extracted dataset to: {dataset_path}")
        else:
            logger.info("Step 1: Using the provided dataset directory...")
            if not self.input_dir.is_dir():
                raise FileNotFoundError(
                    f"Dataset directory not found: {self.input_dir}"
                )
            dataset_path = self.input_dir
        # ---------------------------------------------------------------------
        # 2. INGEST PHOTOS INTO DB
        # ---------------------------------------------------------------------

        logger.info("Step 2: Inserting photos into DB...")

        photo_map = self._insert_photos(dataset_path)

        # ---------------------------------------------------------------------
        # 3. FACE DETECTION
        # ---------------------------------------------------------------------

        logger.info("Step 3: Detecting faces...")

        all_faces = self._detect_faces(dataset_path)

       
        logger.info("Total faces detected: %d in %d images", len(all_faces), len(photo_map))


        # ---------------------------------------------------------------------
        # 4. CLUSTERING
        # ---------------------------------------------------------------------

        logger.info("Step 4: Clustering faces...")

        clustered, reps, embeddings = self.clusterer.fit_predict(all_faces)

        clustered, reps, embeddings = self.clusterer.assign_singleton_outliers(
            clustered,
            reps,
            embeddings
        )
        # print((f"{reps[0]}\n embeddings example: {embeddings[0]} \n clustered example: {clustered[0]} \n total clustered faces: {len(clustered)}"))
        # print("#"*30)
        # print(f"Clustered results example: {clustered[0]}  __________ {clustered[-1]}  'Total clusters' {len(clustered)}")
        # ---------------------------------------------------------------------
        # 5. PERSIST CLUSTERS
        # ---------------------------------------------------------------------
        self.db.update_dataset_counts(uid = self.dataset_uid, images = len(photo_map), faces = len(reps))
        
        logger.info("Step 5: Saving clusters to DB...")
        self._save_clusters(
            reps,
            embeddings,
            photo_map
        )

        # ---------------------------------------------------------------------
        # 6. PERSIST MAPPINGS
        # ---------------------------------------------------------------------

        logger.info("Step 6: Saving mappings...")

        self._save_mappings(
            clustered,
            photo_map
        )

        # ---------------------------------------------------------------------
        # 7. VISUALIZATION
        # ---------------------------------------------------------------------

        logger.info("Step 7: Generating cluster grid...")

        self._generate_grid(reps)

        logger.info("Pipeline completed successfully.")

        return clustered

    # -------------------------------------------------------------------------
    # STEP 2: PHOTO INGESTION
    # -------------------------------------------------------------------------

    def _insert_photos(self, dataset_path: Path) -> Dict[str, int]:
        """Register supported image files found under the extracted dataset directory.

        Returns:
            A mapping from each resolved image path to its database photo ID.
        """

        photo_map = {}

        image_paths = list(dataset_path.rglob("*"))

        for path in image_paths:

            if path.is_file() and path.suffix.lower() in {
                ".jpg", ".jpeg", ".png", ".webp"
            }:

                normalized_path = str(path.resolve())
                photo_id = self.db.insert_photo(normalized_path)
                photo_map[normalized_path] = photo_id

        logger.info("Inserted %d photos", len(photo_map))

        return photo_map

    # -------------------------------------------------------------------------
    # STEP 3: FACE DETECTION
    # -------------------------------------------------------------------------

    def _detect_faces(
        self,
        dataset_path: Path
    ) -> List[Dict[str, Any]]:
        """Detect faces in supported image files found recursively under the dataset path."""

        image_paths = [
            p for p in dataset_path.rglob("*")
            if p.is_file()
            and p.suffix.lower() in {
                ".jpg", ".jpeg", ".png", ".webp"
            }
        ]

        return self.detector.process_images(image_paths)

    # -------------------------------------------------------------------------
    # STEP 5: SAVE CLUSTERS
    # -------------------------------------------------------------------------

    def _save_clusters(
        self,
        representative_faces: Dict[int, Dict[str, Any]],
        cluster_embeddings: Dict[int, Dict[str, Any]],
        photo_map: Dict[str, int],
    ) -> None:
        """Save each cluster centroid to disk and insert its representative and metadata in the database."""

        print(f"{representative_faces[0]}\n cluster_embeddings example: {cluster_embeddings[0]} \n photo_map example: {list(photo_map.items())[:1]}")
        
        for cluster_id, face in representative_faces.items():
            print(f"Processing cluster {cluster_id} with representative face: {face}")
            image_path = Path(face["image_path"]).resolve()

            photo_id = photo_map[str(image_path)]

            embedding_path = self.output_dir / "embeddings" / f"cluster_{cluster_id}.npy"

            embedding_path.parent.mkdir(parents=True, exist_ok=True)

            np.save(
                embedding_path,
                cluster_embeddings[cluster_id]["cluster_embedding"]
            )

            self.db.insert_cluster(
                dataset_uid=self.dataset_uid,
                cluster_id=cluster_id,
                rep_photo_id=photo_id,
                x1=face["bbox"]["x1"],
                y1=face["bbox"]["y1"],
                x2=face["bbox"]["x2"],
                y2=face["bbox"]["y2"],
                cluster_embedding_path=str(embedding_path),
            )

    # -------------------------------------------------------------------------
    # STEP 6: SAVE MAPPINGS
    # -------------------------------------------------------------------------

    def _save_mappings(
        self,
        clustered_results: List[Dict[str, Any]],
        photo_map: Dict[str, int],
    ) -> None:
        """Persist distinct photo-to-cluster associations, excluding noise cluster ``-1``."""

        mapping_set = set()

        for r in clustered_results:

            cid = r["cluster_id"]
            image_path = str(Path(r["image_path"]).resolve())

            if image_path not in photo_map:
                logger.warning("Skipping mapping for missing photo path: %s", image_path)
                continue

            photo_id = photo_map[image_path]
            mapping_set.add((cid, photo_id))

        for cid, pid in mapping_set:
            if cid != -1:
                self.db.insert_mapping(
                    self.dataset_uid,
                    cid,
                    pid
                )

        logger.info("Saved %d mappings", len(mapping_set))

    # -------------------------------------------------------------------------
    # STEP 7: VISUALIZATION
    # -------------------------------------------------------------------------


    def save_representative_faces(
        self,
        representative_faces: Dict[int, Dict[str, Any]],
        output_path: str,
        face_size: int = 220,
        padding: int = 20,
        columns: int = 5,
    ) -> None:
        """
        Crop representative faces into labeled tiles and save them in a grid image.

        Missing, unreadable, or empty face crops are skipped. If no valid tiles
        remain, no output image is written.

        Args:
            representative_faces: Representative face records keyed by cluster ID.
            output_path: Destination image path.
            face_size: Width and height in pixels for each face tile.
            padding: Space in pixels between tiles and around the grid.
            columns: Number of tile columns in the output.
        """

        if not representative_faces:
            print("No representative faces found.")
            return

        # -------------------------------------------------------------------------
        # SORT CLUSTERS
        # -------------------------------------------------------------------------

        sorted_faces = sorted(representative_faces.items(), key=lambda x: x[0])

        faces: List[np.ndarray] = []
        face_cluster_ids: List[int] = []
        faces_labled: List[np.ndarray] = []

        # -------------------------------------------------------------------------
        # BUILD FACE TILES
        # -------------------------------------------------------------------------
        output_path = Path(output_path)
        # output_path.parents.mkdir(parents=True, exist_ok=True)

        cluster_images_path = output_path / "clusters"
        cluster_images_path.mkdir(parents=True, exist_ok=True)

        grid_image_path = (output_path/ "cluster_grid.jpg")

        for cluster_id, data in sorted_faces:

            image_path = Path(data["image_path"])

            if not image_path.exists():
                print(f"Missing image: {image_path}")
                continue

            image = cv2.imread(str(image_path))

            if image is None:
                print(f"Failed to read image: {image_path}")
                continue

            bbox = data["bbox"]

            x1 = max(0, int(bbox["x1"]))
            y1 = max(0, int(bbox["y1"]))
            x2 = max(0, int(bbox["x2"]))
            y2 = max(0, int(bbox["y2"]))

            # ---------------------------------------------------------------------
            # SAFE CROP
            # ---------------------------------------------------------------------

            face_crop = image[y1:y2, x1:x2]

            if face_crop.size == 0:
                continue

            # ---------------------------------------------------------------------
            # RESIZE
            # ---------------------------------------------------------------------

            face_crop = cv2.resize(
                face_crop,
                (face_size, face_size)
            )

            faces.append(face_crop.copy())
            face_cluster_ids.append(cluster_id)
            # ---------------------------------------------------------------------
            # LABEL
            # ---------------------------------------------------------------------

            cv2.putText(
                face_crop,
                f"Cluster {cluster_id}",
                (5, 20),
                cv2.FONT_HERSHEY_SIMPLEX,
                0.6,
                (0, 255, 0),
                2
            )

            faces_labled.append(face_crop)
            

        if not faces_labled:
            print("No valid face crops found.")
            return

        # -------------------------------------------------------------------------
        # GRID SIZE CALCULATION
        # -------------------------------------------------------------------------

        num_faces = len(faces_labled)
        rows = int(np.ceil(num_faces / columns))

        grid_width = columns * face_size + (columns + 1) * padding
        grid_height = rows * face_size + (rows + 1) * padding

        # White background
        grid_image = np.ones(
            (grid_height, grid_width, 3),
            dtype=np.uint8
        ) * 255

        # -------------------------------------------------------------------------
        # PLACE TILES
        # -------------------------------------------------------------------------

        for idx, tile in enumerate(faces_labled):

            row = idx // columns
            col = idx % columns

            y_start = padding + row * (face_size + padding)
            x_start = padding + col * (face_size + padding)

            grid_image[
                y_start:y_start + face_size,
                x_start:x_start + face_size
            ] = tile

        # -------------------------------------------------------------------------
        # SAVE OUTPUT
        # -------------------------------------------------------------------------
        cv2.imwrite(str(grid_image_path), grid_image)
        print(f"\nSaved cluster grid -> {grid_image_path}")

        for cluster_id, face in zip(face_cluster_ids, faces):
            if face is None or face.size == 0:
                continue

            if np.issubdtype(face.dtype, np.floating):
                scale = 255.0 if face.max() <= 1.0 else 1.0
                face_to_save = np.clip(face * scale, 0, 255).astype(np.uint8)
            else:
                face_to_save = face.astype(np.uint8, copy=False)

            file_path = cluster_images_path / f"cluster_{cluster_id}.jpg"
            cv2.imwrite(str(file_path), face_to_save)

    def _generate_grid(
        self,
        representative_faces: Dict[int, Dict[str, Any]],
    ) -> None:
        """Generate the dataset's cluster-grid image at the configured output location."""

        

        self.save_representative_faces(
            representative_faces,
            output_path=str(self.output_dir)
        )