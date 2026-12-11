from __future__ import annotations

import logging
from pathlib import Path
from typing import Optional, List

import cv2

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
# CLUSTER IMAGE EXPORTER
# -----------------------------------------------------------------------------

class ClusterDownloader:
    """
    Export all images (or face crops) belonging to a cluster_id.
    """

    def __init__(self, db: Optional[FaceDB] = None):
        """Use the supplied database adapter or create a default FaceDB instance."""
        self.db = db or FaceDB()

    # -------------------------------------------------------------------------
    # MAIN FUNCTION
    # -------------------------------------------------------------------------

    def download_cluster_images(
        self,
        cluster_id: int,
        output_dir: str = "output/downloads",
        # crop_faces: bool = False,
    ) -> List[str]:
        """
        Save full-resolution source images assigned to a cluster in a subdirectory.

        Args:
            cluster_id: Cluster whose mapped images should be exported.
            output_dir: Parent directory for the ``cluster_<id>`` export folder.

        Returns:
            Paths of successfully written image files. Missing or unreadable
            source images are skipped.
        """

        output_dir = Path(output_dir) / f"cluster_{cluster_id}"
        output_dir.mkdir(parents=True, exist_ok=True)

        # ---------------------------------------------------------------------
        # FETCH FROM DB
        # ---------------------------------------------------------------------

        rows = self.db.get_cluster_images(cluster_id)
        print(rows)
        if not rows:
            logger.warning("No images found for cluster %d", cluster_id)
            return []

        saved_paths: List[str] = []

        # ---------------------------------------------------------------------
        # PROCESS EACH IMAGE
        # ---------------------------------------------------------------------

        for idx, row in enumerate(rows):
            print(row)
            image_path = Path(row["image_path"])
            # bbox = row.get("bbox")

            if not image_path.exists():
                logger.warning("Missing image: %s", image_path)
                continue

            image = cv2.imread(str(image_path))

            if image is None:
                logger.warning("Failed to read image: %s", image_path)
                continue

            # -----------------------------------------------------------------
            # CROP OR FULL IMAGE
            # -----------------------------------------------------------------

            # if crop_faces and bbox:

            #     x1, y1 = max(0, bbox["x1"]), max(0, bbox["y1"])
            #     x2, y2 = bbox["x2"], bbox["y2"]

            #     image = image[y1:y2, x1:x2]

            # -----------------------------------------------------------------
            # SAVE FILE
            # -----------------------------------------------------------------

            save_path = output_dir / f"{cluster_id}_{idx}.jpg"

            cv2.imwrite(str(save_path), image)

            saved_paths.append(str(save_path))

        logger.info(
            "Downloaded %d images for cluster %d",
            len(saved_paths),
            cluster_id
        )

        return saved_paths