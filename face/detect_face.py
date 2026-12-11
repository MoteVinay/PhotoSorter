from __future__ import annotations

import logging
from pathlib import Path
from typing import List, Dict, Any, Optional

import cv2
import numpy as np
from insightface.app import FaceAnalysis


# -----------------------------------------------------------------------------
# LOGGING
# -----------------------------------------------------------------------------

logging.basicConfig(
    level=logging.INFO,
    format="%(asctime)s | %(levelname)s | %(message)s"
)

logger = logging.getLogger(__name__)


# -----------------------------------------------------------------------------
# FACE DETECTOR
# -----------------------------------------------------------------------------

class InsightFaceDetector:
    """
    Production-ready Face Detector + Embedding Extractor
    using InsightFace (buffalo_l).
    """

    def __init__(
        self,
        providers: Optional[List[str]] = None,
        det_size: tuple[int, int] = (640, 640),
        ctx_id: int = 0,
    ) -> None:
        """Load the InsightFace buffalo_l model with the requested execution settings."""
        self.providers = providers or ["CPUExecutionProvider"]

        logger.info("Loading InsightFace (buffalo_l)...")

        self.app = FaceAnalysis(
            name="buffalo_l",
            providers=self.providers
        )

        self.app.prepare(
            ctx_id=ctx_id,
            det_size=det_size
        )

        logger.info("Model loaded successfully.")

    # -------------------------------------------------------------------------
    # INTERNAL UTILS
    # -------------------------------------------------------------------------

    def _normalize(self, emb: np.ndarray) -> np.ndarray:
        """Return a unit-length embedding, preserving a zero vector unchanged."""
        norm = np.linalg.norm(emb)
        return emb / norm if norm > 0 else emb

    def _read_image(self, image_path: Path) -> np.ndarray:
        """Read an image from disk or raise ValueError when OpenCV cannot decode it."""
        image = cv2.imread(str(image_path))
        if image is None:
            raise ValueError(f"Cannot read image: {image_path}")
        return image

    # -------------------------------------------------------------------------
    # MAIN FACE EXTRACTION
    # -------------------------------------------------------------------------

    def process_image(
        self,
        image_path: str | Path,
        normalize_embedding: bool = True,
    ) -> List[Dict[str, Any]]:
        """
        Detect faces in one image and return their boxes, scores, and embeddings.

        Args:
            image_path: Image file to analyze.
            normalize_embedding: Whether to L2-normalize each returned embedding.

        Returns:
            One record per detected face, including the source path, face index,
            bounding-box coordinates and dimensions, confidence, and embedding.

        Raises:
            FileNotFoundError: If the image path does not exist.
            ValueError: If the image exists but cannot be decoded.
        """

        image_path = Path(image_path)

        if not image_path.exists():
            raise FileNotFoundError(f"Image not found: {image_path}")

        image = self._read_image(image_path)

        logger.info(f"Processing: {image_path}")

        faces = self.app.get(image)

        logger.info("Detected %d faces", len(faces))

        results: List[Dict[str, Any]] = []

        # ---------------------------------------------------------------------
        # PROCESS EACH FACE
        # ---------------------------------------------------------------------

        for face_id, face in enumerate(faces):

            x1, y1, x2, y2 = face.bbox.astype(int).tolist()

            confidence = float(face.det_score)

            embedding = face.embedding.astype(np.float32)

            if normalize_embedding:
                embedding = self._normalize(embedding)

            results.append({
                "image_path": str(image_path),
                "face_id": face_id,
                "bbox": {
                    "x1": x1,
                    "y1": y1,
                    "x2": x2,
                    "y2": y2,
                    "width": x2 - x1,
                    "height": y2 - y1,
                },
                "confidence": confidence,
                "embedding": embedding,
            })

        return results

    # -------------------------------------------------------------------------
    # OPTIONAL: PROCESS MULTIPLE IMAGES
    # -------------------------------------------------------------------------

    def process_images(
        self,
        image_paths: List[str | Path],
    ) -> List[Dict[str, Any]]:
        """
        Detect faces in multiple images, logging failures and continuing per image.

        Returns:
            The combined face records from images that were processed successfully.
        """

        all_results: List[Dict[str, Any]] = []

        for path in image_paths:

            try:
                results = self.process_image(path)
                all_results.extend(results)

            except Exception as e:
                logger.error("Failed on %s | %s", path, e)

        return all_results