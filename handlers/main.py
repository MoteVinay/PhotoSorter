import logging
from pathlib import Path
from typing import Optional

from database.face_db import FaceDB
from pipeline.process_dataset import FaceProcessingPipeline


logger = logging.getLogger(__name__)


def handle_dataset_upload(
    dataset_uid: str,
    input_dir: Path,
    output_dir: Path,
    zip_path: Optional[Path] = None,
) -> None:
    """Process a queued ZIP or directory dataset and persist its result."""
    db = FaceDB()

    try:
        db.update_dataset_processing_status(
            dataset_uid,
            status="running",
        )
        pipeline = FaceProcessingPipeline(
            dataset_uid=dataset_uid,
            zip_path=zip_path,
            input_dir=input_dir,
            output_dir=output_dir,
        )
        results = pipeline.run()

        db.update_dataset_processing_status(
            dataset_uid,
            status="completed",
            cluster_count=len(results),
        )
    except Exception:
        logger.exception(
            "Dataset processing failed for UID %s",
            dataset_uid,
        )
        db.update_dataset_processing_status(
            dataset_uid,
            status="failed",
            error="Dataset processing failed; check server logs.",
        )
