from fastapi import FastAPI, UploadFile, File, Form, HTTPException, Query
from fastapi.responses import FileResponse
from pydantic import BaseModel
from pathlib import Path
from typing import Optional, List
import os
import shutil
import uuid
import zipfile

from pipeline.process_dataset import FaceProcessingPipeline
from database.face_db import FaceDB

app = FastAPI()
ROOT_DIR = Path(__file__).resolve().parents[1]
BASE_INPUT = ROOT_DIR / "input"
BASE_OUTPUT = ROOT_DIR / "output"

db = FaceDB()

class UserRequest(BaseModel):
    username: str
    password: str


class CreateCustomerRequest(UserRequest):
    pass


class LoginResponse(BaseModel):
    user_id: int
    username: str
    role: str


def _validate_admin(username: str, password: str):
    """Return the matching admin user or reject the request with HTTP 401."""
    user = db.validate_user(username, password)
    if not user or user["role"] != "admin":
        raise HTTPException(
            status_code=401,
            detail="Admin credentials are required."
        )
    return user


def _validate_customer_access(dataset_uid: str, customer_id: Optional[int] = None):
    """Load a dataset and optionally verify that it belongs to a customer."""
    dataset = db.get_dataset(dataset_uid)
    if not dataset:
        raise HTTPException(status_code=404, detail="Dataset not found.")
    if customer_id is not None and dataset["customer_id"] != customer_id:
        raise HTTPException(status_code=403, detail="Dataset does not belong to this customer.")
    return dataset


@app.post("/admin/customers")
def create_customer(request: CreateCustomerRequest, admin_username: str = Query(...), admin_password: str = Query(...)):
    """Create a customer account after validating the supplied admin credentials."""
    _validate_admin(admin_username, admin_password)

    existing = db.get_user_by_username(request.username)
    if existing:
        raise HTTPException(status_code=400, detail="Customer already exists.")

    user_id = db.create_user(
        username=request.username,
        password=request.password,
        role="customer"
    )

    return {
        "user_id": user_id,
        "username": request.username,
        "role": "customer"
    }


@app.post("/admin/process_dataset")
async def admin_process_dataset(
    customer_username: str = Form(...),
    customer_password: str = Form(...),
    admin_username: str = Form(...),
    admin_password: str = Form(...),
    dataset_name: str = Form(...),
    file: UploadFile = File(...)
):
    """Validate admin and customer credentials, process an uploaded dataset ZIP, and save its metadata."""
    _validate_admin(admin_username, admin_password)
    customer = db.get_user_by_username(customer_username)
    if not customer:
        raise HTTPException(status_code=404, detail="Customer not found.")
    if customer["password"] != customer_password:
        raise HTTPException(status_code=401, detail="Invalid customer credentials." )
    customer_id = customer["user_id"]

    uid = str(uuid.uuid4())
    input_dir = BASE_INPUT / uid
    output_dir = BASE_OUTPUT / uid

    input_dir.mkdir(parents=True, exist_ok=True)
    output_dir.mkdir(parents=True, exist_ok=True)
    safe_filename = Path(file.filename).name
    zip_path = (input_dir / safe_filename).resolve()
    with open(zip_path, "wb") as buffer:
        shutil.copyfileobj(file.file, buffer)

    output_dir_str = str(output_dir.resolve())

    # create dataset record first so dataset-scoped FK references succeed
    db.insert_dataset(
        uid=uid,
        db_name=dataset_name,
        customer_id=customer_id,
        output_dir=output_dir_str,
        cluster_grid_path=None,
    )
    pipeline = FaceProcessingPipeline(
        dataset_uid=uid,
        zip_path=zip_path,
        input_dir=input_dir,
        output_dir=output_dir,
    )
    results = pipeline.run()

    cluster_grid_path = (output_dir).resolve()
    # update dataset with cluster_grid path
    db.update_dataset_grid_path(
        uid=uid,
        cluster_grid_path=str(cluster_grid_path),
    )

    return {
        "uid": uid,
        "customer_id": customer_id,
        "customer_username": customer_username,
        "message": "Dataset processed successfully.",
        "clusters": len(results)
    }


@app.post("/login", response_model=LoginResponse)
def login(request: UserRequest):
    """Validate a username and password and return the user's public account details."""
    user = db.validate_user(request.username, request.password)
    if not user:
        raise HTTPException(status_code=401, detail="Invalid username or password.")

    return {
        "user_id": user["user_id"],
        "username": user["username"],
        "role": user["role"]
    }


@app.get("/customers/{customer_id}/datasets")
def list_customer_datasets(customer_id: int):
    """Return the datasets associated with the requested customer account."""
    return db.get_customer_datasets(customer_id)


@app.get("/customers/{customer_id}/datasets/{dataset_uid}")
def get_customer_dataset(customer_id: int, dataset_uid: str):
    """Return a customer's dataset metadata and its cluster list after ownership validation."""
    dataset = _validate_customer_access(dataset_uid, customer_id)
    clusters = db.get_dataset_clusters(dataset_uid)
    return {
        "dataset": dataset,
        "clusters": clusters
    }


@app.get("/customers/{customer_id}/datasets/{dataset_uid}/cluster_grid")
def download_cluster_grid(customer_id: int, dataset_uid: str):
    """Serve the cluster-grid JPEG for a dataset owned by the requesting customer."""
    dataset = _validate_customer_access(dataset_uid, customer_id)
    cluster_grid_path = dataset.get("cluster_grid_path") + "/cluster_grid.jpg"
    if not cluster_grid_path or not Path(cluster_grid_path).exists():
        raise HTTPException(status_code=404, detail="cluster_grid.jpg not found.")

    return FileResponse(str(cluster_grid_path), media_type="image/jpeg", filename="cluster_grid.jpg")


@app.get("/customers/{customer_id}/datasets/{dataset_uid}/clusters")
def list_dataset_clusters(customer_id: int, dataset_uid: str):
    """Return the clusters for a dataset after checking customer ownership."""
    _validate_customer_access(dataset_uid, customer_id)
    return db.get_dataset_clusters(dataset_uid)


@app.get("/customer/{dataset_uid}/{cluster_id}")
def download_cluster_zip(
    dataset_uid: str,
    cluster_id: int,
    customer_id: int
):
    """Build and serve a ZIP archive containing the images assigned to one dataset cluster."""
    dataset = _validate_customer_access(dataset_uid, customer_id)
    output_dir = Path(dataset["output_dir"])
    zip_dir = output_dir / "zips"
    zip_dir.mkdir(parents=True, exist_ok=True)

    zip_filename = f"{dataset_uid}_cluster_{cluster_id}.zip"
    zip_path = zip_dir / zip_filename

    images = db.get_dataset_cluster_images(dataset_uid, cluster_id)
    if not images:
        raise HTTPException(status_code=404, detail="Cluster images not found.")

    with zipfile.ZipFile(zip_path, "w", compression=zipfile.ZIP_DEFLATED) as zipf:
        for image in images:
            image_path = Path(image["image_path"])
            if image_path.exists():
                zipf.write(str(image_path), arcname=image_path.name)

    if not zip_path.exists():
        raise HTTPException(status_code=500, detail="Failed to create cluster zip.")

    return FileResponse(zip_path, media_type="application/zip", filename=zip_filename)
