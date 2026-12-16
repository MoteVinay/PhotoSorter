import shutil
import uuid
import zipfile
from pathlib import Path
from typing import Optional

from fastapi import (
    BackgroundTasks,
    FastAPI,
    File,
    Form,
    HTTPException,
    UploadFile,
)

from database.face_db import FaceDB
from handlers.main import handle_dataset_upload
from utils.cv import get_images_base64

app = FastAPI()
ROOT_DIR = Path(__file__).resolve().parents[1]
BASE_INPUT = ROOT_DIR / "input"
BASE_OUTPUT = ROOT_DIR / "output"

db = FaceDB()


@app.post("/upload", status_code=202)
def upload_dataset(
    background_tasks: BackgroundTasks,
    dataset_name: str = Form(...),
    dataset_path: Optional[str] = Form(None),
    file: Optional[UploadFile] = File(None),
):
    """Queue processing for an uploaded ZIP or an existing local directory."""
    dataset_name = dataset_name.strip()

    if dataset_path is not None:
        dataset_path = dataset_path.strip() or None

    if (
        (file is None and dataset_path is None)
        or (file is not None and dataset_path is not None)
    ):
        raise HTTPException(
            status_code=400,
            detail="Provide either a ZIP file or dataset_path.",
        )

    uid = str(uuid.uuid4())
    output_dir = BASE_OUTPUT / uid
    zip_path = None

    if file is not None:
        if not file.filename:
            raise HTTPException(
                status_code=400,
                detail="The uploaded file must have a filename.",
            )

        input_dir = BASE_INPUT / uid
        input_dir.mkdir(parents=True, exist_ok=True)
        safe_filename = Path(file.filename).name
        zip_path = input_dir / safe_filename

        with zip_path.open("wb") as buffer:
            shutil.copyfileobj(file.file, buffer)

        if not zipfile.is_zipfile(zip_path):
            zip_path.unlink()
            raise HTTPException(
                status_code=400,
                detail="The uploaded file is not a valid ZIP archive.",
            )
    else:
        try:
            input_dir = Path(dataset_path).expanduser().resolve(
                strict=True
            )
        except (OSError, RuntimeError) as error:
            raise HTTPException(
                status_code=400,
                detail="The dataset path does not exist or is inaccessible.",
            ) from error

        if not input_dir.is_dir():
            raise HTTPException(
                status_code=400,
                detail="The dataset path must be a directory.",
            )

    output_dir.mkdir(parents=True, exist_ok=True)
    db.insert_dataset(
        uid=uid,
        db_name=dataset_name,
        customer_id=1,
        output_dir=str(output_dir.resolve()),
        input_dir=str(input_dir),
        processing_status="queued",
    )

    background_tasks.add_task(
        handle_dataset_upload,
        dataset_uid=uid,
        input_dir=input_dir,
        output_dir=output_dir,
        zip_path=zip_path,
    )

    return {
        "uid": uid,
        "status": "queued",
        "status_url": f"/datasets/{uid}/status",
        "message": "Dataset upload accepted; processing is queued.",
    }


@app.get("/datasets")
def get_datasets():
    """Return the datasets """

    return db.get_customer_datasets_2()


@app.get("/datasets/{dataset_uid}/status")
def get_dataset_processing_status(dataset_uid: str):
    """Return the processing status for one dataset upload."""
    status = db.get_dataset_processing_status(dataset_uid)
    if status is None:
        raise HTTPException(
            status_code=404,
            detail="Dataset processing status not found.",
        )
    return status


@app.get("/{dataset_uid}/clusters")
def get_cluster_images(dataset_uid: str):
    """Return sorted image file paths inside /clusters for a validated customer dataset."""

    dataset = db.get_entry(table = 'datasets', uid=dataset_uid)
    base_path_str = dataset[0]['output_dir']
    if not base_path_str:
        raise HTTPException(status_code=404, detail="cluster_grid_path not found.")

    base_path = Path(base_path_str)
    clusters_dir = base_path / "clusters" 
    if not clusters_dir.exists() or not clusters_dir.is_dir():
        raise HTTPException(status_code=404, detail="clusters directory not found.")

    image_paths = sorted(
        (
            str(path.resolve())
            for path in clusters_dir.iterdir()
            if path.is_file() and path.suffix.lower() in {".jpg", ".jpeg", ".png", ".webp"}
        ),
        key=lambda p: Path(p).name,
    )
    return get_images_base64(paths = image_paths)
