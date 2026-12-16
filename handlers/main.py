import logging
from pathlib import Path
from typing import Optional

from fastapi import HTTPException

from database.face_db import FaceDB
from pipeline.process_dataset import FaceProcessingPipeline
from utils.cv import get_images_base64


logger = logging.getLogger(__name__)
SUPPORTED_IMAGE_EXTENSIONS = {".jpg", ".jpeg", ".png", ".webp"}

db = FaceDB()


def _get_dataset(dataset_uid: str) -> dict:
    dataset_rows = db.get_entry(table="datasets", uid=dataset_uid)
    if not dataset_rows:
        raise HTTPException(status_code=404, detail="Dataset not found.")
    return dataset_rows[0]


def _get_dataset_directory(dataset_uid: str, column: str) -> Path:
    dataset = _get_dataset(dataset_uid)
    directory_value = dataset.get(column)
    if not isinstance(directory_value, str) or not directory_value:
        raise HTTPException(
            status_code=404,
            detail=f"Dataset {column} is not available.",
        )

    try:
        directory = Path(directory_value).expanduser().resolve(strict=True)
    except (OSError, RuntimeError) as error:
        raise HTTPException(
            status_code=404,
            detail=f"Dataset {column} does not exist or is inaccessible.",
        ) from error

    if not directory.is_dir():
        raise HTTPException(
            status_code=404,
            detail=f"Dataset {column} is not a directory.",
        )
    return directory


def _resolve_dataset_image(input_dir: Path, image_path: str) -> Path:
    try:
        resolved_path = Path(image_path).expanduser().resolve(strict=True)
        resolved_path.relative_to(input_dir)
    except (OSError, RuntimeError, ValueError) as error:
        raise HTTPException(
            status_code=404,
            detail="Image path is unavailable for this dataset.",
        ) from error

    if (
        not resolved_path.is_file()
        or resolved_path.suffix.lower() not in SUPPORTED_IMAGE_EXTENSIONS
    ):
        raise HTTPException(
            status_code=404,
            detail="Image path is unavailable for this dataset.",
        )
    return resolved_path


def handle_dataset_upload(
    dataset_uid: str,
    input_dir: Path,
    output_dir: Path,
    zip_path: Optional[Path] = None,
) -> None:
    """Process a queued ZIP or directory dataset and persist its result."""
    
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


def handle_get_cluster_previews(dataset_uid: str) -> list[tuple[int, str]]:
    """Return cluster IDs paired with their base64-encoded preview images."""
    output_dir = _get_dataset_directory(dataset_uid, "output_dir")
    clusters_dir = output_dir / "clusters"
    cluster_rows = db.get_dataset_clusters(dataset_uid)
    if not cluster_rows:
        return []
    if not clusters_dir.is_dir():
        raise HTTPException(
            status_code=404,
            detail="Cluster preview directory not found.",
        )

    cluster_ids = {
        int(row["cluster_id"])
        for row in cluster_rows
    }
    image_paths = [
        path
        for path in clusters_dir.iterdir()
        if path.is_file()
        and path.suffix.lower() in SUPPORTED_IMAGE_EXTENSIONS
    ]

    id_named_paths: dict[int, Path] = {}
    legacy_paths: list[Path] = []
    for path in image_paths:
        if path.stem.startswith("cluster_"):
            cluster_id_text = path.stem.removeprefix("cluster_")
            try:
                cluster_id = int(cluster_id_text)
            except ValueError:
                continue
            if cluster_id in cluster_ids:
                id_named_paths[cluster_id] = path
        elif path.stem.isdecimal():
            legacy_paths.append(path)

    preview_paths: list[tuple[int, Path]]
    if id_named_paths:
        preview_paths = [
            (cluster_id, id_named_paths[cluster_id])
            for cluster_id in sorted(id_named_paths)
        ]
    else:
        legacy_paths.sort(key=lambda path: path.name)
        ordered_ids = sorted(cluster_ids)
        if len(legacy_paths) != len(ordered_ids):
            raise HTTPException(
                status_code=500,
                detail="Legacy cluster previews cannot be matched to cluster IDs.",
            )
        preview_paths = list(zip(ordered_ids, legacy_paths))

    previews = []
    for cluster_id, image_path in preview_paths:
        encoded_images = get_images_base64(str(image_path.resolve()))
        if encoded_images:
            previews.append((cluster_id, encoded_images[0]))
    return previews


def handle_get_clusters(dataset_uid: str) -> list[str]:
    """Return cluster previews as base64 strings without cluster metadata."""
    return [
        encoded_image
        for _, encoded_image in handle_get_cluster_previews(dataset_uid)
    ]


def handle_get_images_path(dataset_uid: str) -> list[str]:
    """Return absolute paths for supported images within a dataset input folder."""
    input_dir = _get_dataset_directory(dataset_uid, "input_dir")
    image_paths = (
        path.resolve()
        for path in input_dir.rglob("*")
        if path.is_file()
        and path.suffix.lower() in SUPPORTED_IMAGE_EXTENSIONS
    )
    return sorted(str(path) for path in image_paths)


def handle_get_cluster_images(
    dataset_uid: str,
    cluster_id: int,
) -> list[str]:
    """Return validated absolute image paths associated with one cluster."""
    input_dir = _get_dataset_directory(dataset_uid, "input_dir")
    cluster_ids = {
        int(row["cluster_id"])
        for row in db.get_dataset_clusters(dataset_uid)
    }
    if cluster_id not in cluster_ids:
        raise HTTPException(status_code=404, detail="Cluster not found.")

    image_rows = db.get_dataset_cluster_images(dataset_uid, cluster_id)
    return [
        str(_resolve_dataset_image(input_dir, row["image_path"]))
        for row in image_rows
    ]


def handle_get_image_path(dataset_uid: str, image_path: str) -> Path:
    """Resolve an image path only when it belongs to the requested dataset."""
    input_dir = _get_dataset_directory(dataset_uid, "input_dir")
    return _resolve_dataset_image(input_dir, image_path)
