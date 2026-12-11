# Photo App — Existing Architecture Audit

**Scope:** source-code-based audit of the current repository, performed as preparation for a future **Live Mode**.
**Audit intent:** document what exists today. **No Live Mode functionality is implemented or proposed as existing.**
**Repository root:** `C:\Users\DELL\OneDrive\Desktop\My_Apps\PHOTO_APP`
**Audit date:** 2026-06 (session date)

> **Evidence convention used throughout this document**
> - Every statement is derived from reading the actual files in this workspace, from a **read-only** inspection of `database/db/faces.db`, or from an **offline runtime probe** executed against the project's own virtual environment.
> - Anything that could not be proven from source or runtime is explicitly marked **NOT VERIFIED**.
> - Line references are 1-based and refer to the files as they exist in this workspace at audit time.
> - The pre-existing `project.md` was treated as *documentation to be checked*, never as a source of truth. Where it disagrees with the code, the code wins and the disagreement is called out.

---

## 1. Project Overview

Photo App is a single-process FastAPI service that ingests ZIP archives of photographs, detects faces with InsightFace, extracts face embeddings, groups faces into identity clusters with HDBSCAN, and lets a customer browse the resulting clusters and download the photographs belonging to a cluster.

The application currently operates in a single mode, referred to in this document as **Default Mode**: a customer uploads a ZIP dataset, the server processes it end-to-end synchronously inside the HTTP request, and the results become browsable once the request returns.

### 1.1 Technology stack (verified from `requirements.txt`)

| Concern | Library | Declared version |
|---|---|---|
| Web framework | `fastapi` | `>=0.110.0` |
| ASGI server | `uvicorn[standard]` | `>=0.27.0` |
| Multipart parsing | `python-multipart` | `>=0.0.9` |
| Data validation | `pydantic` | `>=2.6.0` |
| Image I/O | `opencv-python` | `>=4.9.0` |
| Numerics | `numpy` | `>=1.26.0` |
| Face detection / embedding | `insightface` | `>=0.7.3` |
| ONNX runtime | `onnxruntime` | `>=1.17.0` |
| Density-based clustering | `hdbscan` | `>=0.8.33` |
| ML utilities | `scikit-learn` | `>=1.4.0` |
| Imaging | `Pillow` | `>=10.0.0` |
| Progress bars | `tqdm` | `>=4.66.0` |

**Not present in `requirements.txt`** (verified absence): `pytest`, `alembic` or any migration framework, any JWT/session library (`python-jose`, `passlib`, `bcrypt`, `itsdangerous`), any task queue (`celery`, `rq`, `arq`, `dramatiq`), any vector index (`faiss`, `chroma`, `pgvector`), `python-dotenv`, `sqlalchemy`, `alembic`.

### 1.2 Runtime environment (verified)

- Project virtual environment: `.venv`, **Python 3.13.5** (verified via the Python Environments tooling).
- InsightFace model cache is present locally at `C:\Users\DELL\.insightface\models\buffalo_l` containing `det_10g.onnx`, `w600k_r50.onnx`, `1k3d68.onnx`, `2d106det.onnx`, `genderage.onnx`. All runtime probes in this audit ran **fully offline** against this cache.

### 1.3 What the application is *not*

- There is **no** `frontend/` directory in the actual repository (the earlier `project.md` description claims one exists — it does not).
- There is **no** top-level `embeddings/` directory; embeddings are written under `output/<dataset_uid>/embeddings/`.
- There is **no** `database/images/` directory.
- There is **no** `README`, `pyproject.toml`, `Dockerfile`, `.env`, or `alembic.ini`.
- There is **no** test suite.

---

## 2. Actual Repository Structure

Complete, scoped inventory of the repository (excluding `.git/`, `.venv/`, `__pycache__/`, `node_modules/`, and the generated `input/`, `output/`, `database/images/` payload trees):

```text
PHOTO_APP/
├── .github/
│   ├── copilot-instructions.md          (0 bytes — empty)
│   ├── instructions/
│   │   ├── Python.instructions.md       (1,104 bytes)
│   │   └── frontend.instructions.md     (114 bytes)
│   └── prompts/
│       └── sample.prompt.md             (0 bytes — empty)
├── .vscode/
│   ├── launch.json                      (460 bytes)
│   └── settings.json                    (187 bytes)
├── api/
│   └── main.py                          (7,732 bytes)   ← FastAPI application
├── database/
│   ├── db/
│   │   └── faces.db                     (65,536 bytes)  ← live SQLite database
│   ├── face_db.py                       (23,152 bytes)  ← data access layer
│   ├── init_db.py                       (4,721 bytes)   ← schema bootstrap (DESTRUCTIVE)
│   ├── search_cluster.py                (362 bytes)     ← stale script
│   └── view_data.py                     (285 bytes)     ← stale script
├── face/
│   ├── cluster_faces.py                 (9,857 bytes)   ← HDBSCAN clustering
│   └── detect_face.py                   (5,430 bytes)   ← InsightFace detector
├── pipeline/
│   ├── download.py                      (3,907 bytes)   ← cluster image exporter
│   ├── download_cluster.py              (210 bytes)     ← demo script
│   ├── process_dataset.py               (15,531 bytes)  ← Default Mode orchestrator
│   └── unzip.py                         (3,359 bytes)   ← ZIP extraction
├── input/                               ← uploaded ZIPs + extracted images (runtime data)
├── output/                              ← cluster grids, embeddings, ZIP exports (runtime data)
├── project.md                           (3,062 bytes)   ← prose overview (partly inaccurate)
├── rcording.mp4                         (15,309,604 bytes)
└── requirements.txt                     (388 bytes)
```

### 2.1 Module responsibilities at a glance

| Path | Responsibility | Primary symbols |
|---|---|---|
| `api/main.py` | HTTP surface, auth helpers, upload/download orchestration | `app`, `_validate_admin`, `_validate_customer_access`, 8 route handlers |
| `database/face_db.py` | All SQL; connection lifecycle | `FaceDB` (26 methods) |
| `database/init_db.py` | One-shot schema creation + admin seed | module-level script |
| `face/detect_face.py` | Face detection + embedding extraction | `InsightFaceDetector` |
| `face/cluster_faces.py` | HDBSCAN clustering, representative selection, centroid math | `FaceClusterer` |
| `pipeline/process_dataset.py` | Default Mode end-to-end orchestration | `FaceProcessingPipeline` |
| `pipeline/unzip.py` | Archive extraction | `DatasetExtractor` |
| `pipeline/download.py` | Filesystem export of cluster images | `ClusterDownloader` |
| `pipeline/download_cluster.py` | Demo entry point for `ClusterDownloader` | module-level script |
| `database/search_cluster.py` | Dead script querying a non-existent `faces` table | module-level script |
| `database/view_data.py` | Dead script querying a non-existent `faces` table | module-level script |

### 2.2 Runtime data layout actually present on disk

```text
input/
└── 41e87b1c-4900-4ca9-8390-b68e9ca275d7/
    ├── photo_app_data.zip
    └── photo_app_data/
        └── *.jpeg                       (extracted photographs)

output/
└── 41e87b1c-4900-4ca9-8390-b68e9ca275d7/
    ├── cluster_grid.jpg
    ├── embeddings/
    │   ├── cluster_0.npy  … cluster_13.npy   (14 files)
    └── zips/
        └── (2 ZIP exports)
```

Exactly **one** dataset exists on disk and in the database. `database/images/` does **not** exist.

---

## 3. Application Entry Points

### 3.1 Primary entry point — the ASGI application

`api/main.py` is the only FastAPI application module.

| Item | Location | Value / behaviour |
|---|---|---|
| `app` | `api/main.py:14` | `app = FastAPI()` — created with **no** title, version, description, CORS middleware, lifespan handler, or router registration. |
| `ROOT_DIR` | `api/main.py:15` | `Path(__file__).resolve().parents[1]` — repository root. |
| `BASE_INPUT` | `api/main.py:16` | `ROOT_DIR / "input"`. |
| `BASE_OUTPUT` | `api/main.py:17` | `ROOT_DIR / "output"`. |
| `db` | `api/main.py:19` | `db = FaceDB()` — a **single module-level instance** constructed at import time. |

**Launch configuration** — `.vscode/launch.json` defines one debug configuration, *"FastAPI Debug"*:

```json
{
  "module": "uvicorn",
  "args": ["api.main:app", "--host", "0.0.0.0", "--port", "8080"],
  "justMyCode": false
}
```

The application is therefore expected to be served as `uvicorn api.main:app --host 0.0.0.0 --port 8080`. No `if __name__ == '__main__'` block exists in `api/main.py`.

### 3.2 Secondary entry points (scripts, not services)

| Script | Trigger | Behaviour |
|---|---|---|
| `pipeline/process_dataset.py` (`__main__` block) | `python pipeline/process_dataset.py` | Runs `FaceProcessingPipeline(dataset_uid="local", zip_path="dataset.zip").run()` against a hard-coded relative path. |
| `pipeline/download_cluster.py` | `python pipeline/download_cluster.py` | At **import time**, instantiates `ClusterDownloader()` and calls `download_cluster_images(cluster_id=9, output_dir="output/cluster_exports")`. |
| `database/init_db.py` | `python database/init_db.py` | **Destructive** — deletes `database/db/faces.db` and recreates it. See §6.5. **Never executed during this audit.** |
| `database/search_cluster.py` | `python database/search_cluster.py` | Stale; queries a non-existent `faces` table. |
| `database/view_data.py` | `python database/view_data.py` | Stale; queries a non-existent `faces` table. |

---

## 4. API Architecture

All routes are declared directly on the `app` object in `api/main.py` — there is **no** `APIRouter`, no tags, no dependency injection, and no middleware. There are **8** endpoints in total.

### 4.1 Route inventory

| # | Method | Path | Handler (line) | Audience | Auth mechanism |
|---|---|---|---|---|---|
| 1 | `POST` | `/admin/customers` | `create_customer` (`api/main.py:58`) | **Admin-only** | `admin_username` + `admin_password` query params |
| 2 | `POST` | `/admin/process_dataset` | `admin_process_dataset` (`api/main.py:80`) | **Admin-only** | `admin_username` + `admin_password` form fields **and** `customer_username` + `customer_password` form fields |
| 3 | `POST` | `/login` | `login` (`api/main.py:143`) | Public | None (credentials in body) |
| 4 | `GET` | `/customers/{customer_id}/datasets` | `list_customer_datasets` (`api/main.py:157`) | Customer-facing | **None** — no authentication, no ownership check |
| 5 | `GET` | `/customers/{customer_id}/datasets/{dataset_uid}` | `get_customer_dataset` (`api/main.py:163`) | Customer-facing | Ownership check only (`customer_id` path param) |
| 6 | `GET` | `/customers/{customer_id}/datasets/{dataset_uid}/cluster_grid` | `download_cluster_grid` (`api/main.py:174`) | Customer-facing | Ownership check only |
| 7 | `GET` | `/customers/{customer_id}/datasets/{dataset_uid}/clusters` | `list_dataset_clusters` (`api/main.py:185`) | Customer-facing | Ownership check only |
| 8 | `GET` | `/customer/{dataset_uid}/{cluster_id}` | `download_cluster_zip` (`api/main.py:192`) | Customer-facing | Ownership check only (`customer_id` query param) |

> **Note on route 8:** its path prefix is singular (`/customer/...`) while routes 4–7 use plural (`/customers/...`). This is an existing inconsistency, not a proposed change.

### 4.2 Endpoint detail

#### 1. `POST /admin/customers` — create customer (admin-only)

- **Purpose:** create a customer account.
- **Request:** JSON body `CreateCustomerRequest` (`api/main.py:26`, subclasses `UserRequest` at `api/main.py:21` → `username: str`, `password: str`); query params `admin_username: str`, `admin_password: str` (both required).
- **Internal calls:** `_validate_admin()` → `db.validate_user()` → `db.create_user()`.
- **Database operations:** `SELECT` on `users` for admin validation; `INSERT OR IGNORE` into `users` with `role='customer'`.
- **Response:** `{"user_id": int, "username": str, "role": str}`.
- **Error handling:** `401 "Admin credentials are required."` (non-admin or invalid admin); `400 "Customer already exists."` (username collision).
- **Ownership validation:** N/A (admin operation).

#### 2. `POST /admin/process_dataset` — upload and process a ZIP dataset (admin-only)

- **Purpose:** the single entry point for Default Mode ingestion.
- **Request:** `multipart/form-data` with fields `customer_username`, `customer_password`, `admin_username`, `admin_password`, `dataset_name`, and `file: UploadFile`.
- **Internal calls:** `_validate_admin()` → `db.validate_user()`; `db.get_user_by_username()`; `db.insert_dataset()`; `FaceProcessingPipeline(...).run()`; `db.update_dataset_grid_path()`.
- **Database operations:** `SELECT` from `users` (admin + customer); `INSERT` into `datasets`; `INSERT` into `photos` (one per discovered image); `INSERT` into `clusters` (one per cluster); `INSERT` into `mapping` (one per cluster/photo pair); `UPDATE datasets SET cluster_grid_path`.
- **Filesystem operations:** creates `input/<uid>/` and `output/<uid>/`; writes the uploaded ZIP as `input/<uid>/<sanitized filename>`; extracts into `input/<uid>/`; writes `output/<uid>/embeddings/cluster_<id>.npy`; writes `output/<uid>/cluster_grid.jpg`.
- **Response:** `{"uid", "customer_id", "customer_username", "message", "clusters"}` where `clusters` is the number of clusters produced.
- **Error handling:** `404 "Customer not found."`; `401 "Invalid customer credentials."`; `401 "Admin credentials are required."`.
- **Ownership validation:** the target customer is identified by the supplied `customer_username`/`customer_password`; the dataset row is written with that customer's `user_id`.
- **Critical characteristic:** `FaceProcessingPipeline.run()` is invoked **synchronously inside the `async def` handler**, so the event loop is blocked for the entire duration of extraction, detection, clustering, and grid generation.

#### 3. `POST /login` — authenticate

- **Purpose:** verify credentials and return the account identity.
- **Request:** JSON body `UserRequest` (`username`, `password`).
- **Response model:** `LoginResponse` (`api/main.py:30`) → `{"user_id": int, "username": str, "role": str}`.
- **Internal calls:** `db.validate_user()`.
- **Database operations:** `SELECT` from `users` by username.
- **Error handling:** `401 "Invalid username or password."`.
- **Note:** the endpoint returns identity information but issues **no token, session, or cookie**. The response is not usable as a credential for subsequent calls.

#### 4. `GET /customers/{customer_id}/datasets` — list a customer's datasets

- **Purpose:** list all datasets belonging to a customer.
- **Request:** path param `customer_id: int`.
- **Internal calls:** `db.get_customer_datasets(customer_id)`.
- **Database operations:** `SELECT uid, db_name, customer_id, output_dir, cluster_grid_path, created_at FROM datasets WHERE customer_id = ? ORDER BY created_at DESC`.
- **Response:** a JSON list of dataset row dictionaries.
- **Error handling:** none — an unknown `customer_id` yields an empty list, not a 404.
- **Authentication / ownership validation:** **NONE.** Any caller who knows or guesses a numeric `customer_id` can enumerate that customer's datasets. This is a confirmed authorization gap in the current implementation.

#### 5. `GET /customers/{customer_id}/datasets/{dataset_uid}` — dataset detail

- **Purpose:** return one dataset plus its cluster list.
- **Request:** path params `customer_id: int`, `dataset_uid: str`.
- **Internal calls:** `_validate_customer_access(dataset_uid, customer_id)` → `db.get_dataset()`; then `db.get_dataset_clusters(dataset_uid)`.
- **Database operations:** `SELECT` from `datasets` by `uid`; `SELECT cluster_id, person_name FROM clusters WHERE dataset_uid = ? ORDER BY cluster_id`.
- **Response:** `{"dataset": {...}, "clusters": [...]}`.
- **Error handling:** `404 "Dataset not found."`; `403 "Dataset does not belong to this customer."`.

#### 6. `GET /customers/{customer_id}/datasets/{dataset_uid}/cluster_grid` — representative grid

- **Purpose:** serve the generated contact-sheet of representative faces.
- **Request:** path params `customer_id`, `dataset_uid`.
- **Internal calls:** `_validate_customer_access()`; then `Path(dataset["cluster_grid_path"])` existence check.
- **Database operations:** `SELECT` from `datasets` by `uid` (via ownership validation).
- **Response:** `FileResponse(path, media_type="image/jpeg", filename="cluster_grid.jpg")`.
- **Error handling:** `404 "Dataset not found."`; `403 "Dataset does not belong to this customer."`; `404 "cluster_grid.jpg not found."` when the stored path is null or the file is absent.

#### 7. `GET /customers/{customer_id}/datasets/{dataset_uid}/clusters` — cluster list

- **Purpose:** list cluster IDs and assigned person names for a dataset.
- **Request:** path params `customer_id`, `dataset_uid`.
- **Internal calls:** `_validate_customer_access()` → `db.get_dataset_clusters(dataset_uid)`.
- **Database operations:** `SELECT cluster_id, person_name FROM clusters WHERE dataset_uid = ? ORDER BY cluster_id`.
- **Response:** JSON list of `{"cluster_id", "person_name"}` objects.
- **Error handling:** `404 "Dataset not found."`; `403 "Dataset does not belong to this customer."`.

#### 8. `GET /customer/{dataset_uid}/{cluster_id}` — cluster image ZIP

- **Purpose:** export all photographs belonging to a cluster as a ZIP archive.
- **Request:** path params `dataset_uid: str`, `cluster_id: int`; query param `customer_id: int`.
- **Internal calls:** `_validate_customer_access()` → `db.get_dataset_cluster_images(dataset_uid, cluster_id)`; then `zipfile.ZipFile(...)`.
- **Database operations:** `SELECT` from `datasets`; `SELECT p.path FROM mapping m JOIN photos p ON p.photo_id = m.photo_id WHERE m.dataset_uid = ? AND m.cluster_id = ?`.
- **Filesystem operations:** writes `output/<uid>/zips/<dataset_uid>_cluster_<cluster_id>.zip` with `ZIP_DEFLATED`, adding each mapped image by basename.
- **Response:** `FileResponse(zip_path, media_type="application/zip")`.
- **Error handling:** `404 "Dataset not found."`; `403 "Dataset does not belong to this customer."`; `404 "Cluster images not found."` when the mapping query returns no rows; `500 "Failed to create cluster zip."` when a referenced image file is missing on disk.

### 4.3 Execution-flow traces for the four key operations

#### Dataset upload (`POST /admin/process_dataset`)

```text
admin_process_dataset (api/main.py:80)
├─ _validate_admin(admin_username, admin_password)          api/main.py:36
│  └─ db.validate_user(...)                                  database/face_db.py:484
├─ db.get_user_by_username(customer_username)                database/face_db.py:466
├─ uid = str(uuid.uuid4())                                   api/main.py
├─ input_dir  = BASE_INPUT / uid   (mkdir)                   api/main.py
├─ output_dir = BASE_OUTPUT / uid  (mkdir)                   api/main.py
├─ shutil.copyfileobj(file.file, open(zip_path, "wb"))       api/main.py
├─ db.insert_dataset(uid, db_name, customer_id, output_dir)  database/face_db.py:497
└─ FaceProcessingPipeline(dataset_uid, zip_path, input_dir, output_dir).run()
   └─ pipeline/process_dataset.py:67  (see §7)
```

#### Dataset browsing (`GET /customers/{customer_id}/datasets/{dataset_uid}`)

```text
get_customer_dataset (api/main.py:163)
├─ _validate_customer_access(dataset_uid, customer_id)      api/main.py:47
│  ├─ db.get_dataset(dataset_uid)                            database/face_db.py:559
│  └─ compare dataset["customer_id"] != customer_id → 403
└─ db.get_dataset_clusters(dataset_uid)                      database/face_db.py:693
```

#### Cluster inspection (`GET /customers/{customer_id}/datasets/{dataset_uid}/clusters`)

```text
list_dataset_clusters (api/main.py:185)
├─ _validate_customer_access(dataset_uid, customer_id)      api/main.py:47
└─ db.get_dataset_clusters(dataset_uid)                      database/face_db.py:693
   └─ SELECT cluster_id, person_name FROM clusters WHERE dataset_uid = ? ORDER BY cluster_id
```

#### Image download (`GET /customer/{dataset_uid}/{cluster_id}`)

```text
download_cluster_zip (api/main.py:192)
├─ _validate_customer_access(dataset_uid, customer_id)      api/main.py:47
├─ db.get_dataset_cluster_images(dataset_uid, cluster_id)    database/face_db.py:712
├─ zipfile.ZipFile(output_dir/"zips"/f"{uid}_cluster_{cid}.zip", "w", ZIP_DEFLATED)
│  └─ for each row: zip.write(row["image_path"], arcname=Path(row["image_path"]).name)
└─ FileResponse(zip_path, media_type="application/zip")
```

---

## 5. Authentication and Authorization

### 5.1 Credential model

Authentication is **stateless and per-request**. Every protected call carries raw credentials in the request (query string, form field, or JSON body). There is:

- **no** JWT / bearer token,
- **no** session store,
- **no** cookie,
- **no** `Depends()`-based security dependency,
- **no** OAuth2 / OpenAPI security scheme registration,
- **no** password hashing.

### 5.2 Password storage — confirmed plaintext

`FaceDB.create_user()` (`database/face_db.py:424`) inserts the password as supplied; `FaceDB.validate_user()` (`database/face_db.py:484`) compares with plain string equality:

```python
# database/face_db.py:484 (validate_user)
... WHERE username = ? ...
return user if user and user["password"] == password else None
```

The seeded administrator account is `admin` / `admin` / role `admin` (`database/init_db.py`, `INSERT OR IGNORE`).

### 5.3 Authorization helpers

| Helper | Location | Behaviour |
|---|---|---|
| `_validate_admin(username, password)` | `api/main.py:36` | Calls `db.validate_user`; requires `user["role"] == "admin"`; otherwise raises `HTTPException(401, "Admin credentials are required.")`. |
| `_validate_customer_access(dataset_uid, customer_id=None)` | `api/main.py:47` | Loads the dataset via `db.get_dataset`; `404 "Dataset not found."` if absent; `403 "Dataset does not belong to this customer."` if `dataset["customer_id"] != customer_id`. |

### 5.4 Authorization gaps (confirmed from source)

1. **`GET /customers/{customer_id}/datasets` performs no authentication or ownership check at all** (`api/main.py:156-157`). It returns any customer's datasets to any caller.
2. **Ownership validation compares an untrusted identifier to itself.** `_validate_customer_access` compares the `customer_id` supplied in the path/query against `datasets.customer_id`. There is no proof that the caller *is* that customer — the caller simply asserts the id. A caller who knows a `customer_id` can read that customer's dataset metadata, cluster list, and cluster grid.
3. **The cluster ZIP endpoint takes `customer_id` as a query parameter** (`api/main.py:191-192`), so the same assertion weakness applies.
4. **Admin credentials travel in the URL query string** for `POST /admin/customers` (`api/main.py:57`), which risks exposure in access logs and browser history.
5. **No rate limiting, lockout, or audit trail** for failed authentication attempts.

---

## 6. Database Architecture

### 6.1 Engine and connection lifecycle

- **Engine:** SQLite, file at `database/db/faces.db`.
- **Access layer:** `FaceDB` (`database/face_db.py:10`), the only class that issues SQL.
- **Default path resolution:** `FaceDB.__init__` (`database/face_db.py:12`) resolves `db_path=None` to `<repo>/database/db/faces.db`.
- **Connection factory:** `FaceDB.connect()` (`database/face_db.py:28`):

```python
conn = sqlite3.connect(self.db_path, timeout=30, check_same_thread=False)
conn.row_factory = sqlite3.Row
conn.execute("PRAGMA foreign_keys = ON")
conn.execute("PRAGMA journal_mode = WAL")
```

- **Lifecycle:** **every** method opens its own connection and closes it on exit. There is no shared session, no connection pool, and no long-lived transaction. `check_same_thread=False` permits a connection to be used from another thread, but since connections are per-call this mainly removes a guardrail.
- **Concurrency posture:** WAL journal mode allows one writer alongside readers; `timeout=30` gives a 30-second busy wait for lock contention.
- **Transactions:** implicit. Individual methods call `conn.commit()` after writes; there is **no** explicit `BEGIN`/`COMMIT`/`ROLLBACK` block, and **no** transaction spanning multiple statements or spanning the processing pipeline.

### 6.2 Live schema (read-only inspection of `database/db/faces.db`)

The live database was opened with a **read-only URI** (`file:...?mode=ro`) and inspected via `sqlite_master`, `PRAGMA table_info`, `PRAGMA index_list`, `PRAGMA index_info`, and `PRAGMA foreign_key_list`. It **matches `database/init_db.py` exactly**.

#### `photos`

| Column | Type | Constraints |
|---|---|---|
| `photo_id` | `INTEGER` | `PRIMARY KEY AUTOINCREMENT` |
| `path` | `TEXT` | `NOT NULL UNIQUE` |
| `created_at` | `TIMESTAMP` | `DEFAULT CURRENT_TIMESTAMP` |

- Index: `idx_photos_path(path)` (non-unique, redundant with the `UNIQUE` constraint).
- Foreign keys: none.

#### `clusters`

| Column | Type | Constraints |
|---|---|---|
| `dataset_uid` | `TEXT` | `NOT NULL`, part of PK, FK → `datasets(uid)` `ON DELETE CASCADE` |
| `cluster_id` | `INTEGER` | `NOT NULL`, part of PK |
| `rep_photo_id` | `INTEGER` | `NOT NULL`, FK → `photos(photo_id)` `ON DELETE CASCADE` |
| `x1`, `y1`, `x2`, `y2` | `INTEGER` | `NOT NULL` — representative face bounding box |
| `cluster_embedding_path` | `TEXT` | nullable — path to the centroid `.npy` |
| `person_name` | `TEXT` | nullable |
| `created_at` | `TIMESTAMP` | `DEFAULT CURRENT_TIMESTAMP` |

- Primary key: `(dataset_uid, cluster_id)` — composite, so cluster IDs are unique **per dataset**.
- No secondary indexes on `clusters`.

#### `mapping`

| Column | Type | Constraints |
|---|---|---|
| `dataset_uid` | `TEXT` | `NOT NULL`, part of PK, FK → `datasets(uid)` `ON DELETE CASCADE` |
| `cluster_id` | `INTEGER` | `NOT NULL`, part of PK, FK → `clusters(dataset_uid, cluster_id)` `ON DELETE CASCADE` |
| `photo_id` | `INTEGER` | `NOT NULL`, FK → `photos(photo_id)` `ON DELETE CASCADE` |

- Primary key: `(dataset_uid, cluster_id, photo_id)`.
- Indexes: `idx_mapping_cluster_id(cluster_id)`, `idx_mapping_photo_id(photo_id)`.
- **Semantics:** a *photo-to-cluster* relation. It records that a photograph contains at least one face belonging to a cluster. It does **not** record which face within the photo, nor how many faces.

#### `users`

| Column | Type | Constraints |
|---|---|---|
| `user_id` | `INTEGER` | `PRIMARY KEY AUTOINCREMENT` |
| `username` | `TEXT` | `NOT NULL UNIQUE` |
| `password` | `TEXT` | nullable — **plaintext** |
| `role` | `TEXT` | `NOT NULL CHECK(role IN ('admin','customer'))` |
| `created_at` | `TIMESTAMP` | `DEFAULT CURRENT_TIMESTAMP` |

#### `datasets`

| Column | Type | Constraints |
|---|---|---|
| `uid` | `TEXT` | `NOT NULL UNIQUE`, `PRIMARY KEY` |
| `db_name` | `TEXT` | `default 'Default NAME'` |
| `customer_id` | `INTEGER` | `NOT NULL`, FK → `users(user_id)` `ON DELETE CASCADE` |
| `output_dir` | `TEXT` | `NOT NULL` |
| `cluster_grid_path` | `TEXT` | nullable |
| `created_at` | `TIMESTAMP` | `DEFAULT CURRENT_TIMESTAMP` |

- Index: `idx_datasets_customer_id(customer_id)`.

#### `sqlite_sequence`

Present automatically because of `AUTOINCREMENT` on `photos` and `users`.

### 6.3 Row counts in the live database (read-only)

| Table | Rows |
|---|---|
| `photos` | 13 |
| `clusters` | 14 |
| `mapping` | 39 |
| `users` | 2 |
| `datasets` | 1 |

### 6.4 Schema drift — three definitions, two shapes

`FaceDB._ensure_schema()` (`database/face_db.py:42`) contains an **older** schema that is **never invoked** (the call site in `__init__` is commented out). It differs from the live database as follows:

| Aspect | `face_db._ensure_schema()` (older, unused) | `init_db.py` / live `faces.db` (authoritative) |
|---|---|---|
| `clusters` key | `cluster_id INTEGER PRIMARY KEY` (global) | `PRIMARY KEY(dataset_uid, cluster_id)` (composite) |
| `clusters.dataset_uid` | **absent** | `TEXT NOT NULL`, FK → `datasets(uid)` |
| `clusters` FKs | only `rep_photo_id → photos` | `dataset_uid → datasets` **and** `rep_photo_id → photos` |
| `mapping` columns | `(cluster_id, photo_id)`, PK `(cluster_id, photo_id)` | `(dataset_uid, cluster_id, photo_id)`, PK over all three |
| `mapping.dataset_uid` | **absent** | `TEXT NOT NULL`, FK → `datasets(uid)` |
| `datasets.db_name` | **absent** | `TEXT default 'Default NAME'` |
| `dataset_clusters` table | **present** | **absent** |
| `dataset_mapping` table | **present** | **absent** |
| `photos.created_at` | `TEXT` | `TIMESTAMP DEFAULT CURRENT_TIMESTAMP` |
| `users.role` | `CHECK IN ('admin','customer')` | same |
| Admin seed | `INSERT OR IGNORE ('admin','admin','admin')` | same |

**Runtime code already targets the newer shape.** `insert_cluster()` (`database/face_db.py:234`) inserts `clusters(dataset_uid, cluster_id, rep_photo_id, x1, y1, x2, y2, cluster_embedding_path)`; `insert_mapping()` (`database/face_db.py:358`) inserts `mapping(dataset_uid, cluster_id, photo_id)`; `insert_dataset()` (`database/face_db.py:497`) inserts `datasets(uid, db_name, customer_id, output_dir, cluster_grid_path)`. These would fail against the `_ensure_schema()` shape.

**Conclusion:** the live database is correct and consistent with the running code. The drift is a **latent hazard**: re-enabling `_ensure_schema()` would either fail or silently create a divergent schema. The `dataset_clusters` / `dataset_mapping` tables exist only in the dead definition.

### 6.5 `database/init_db.py` — destructive bootstrap (never executed during this audit)

- `BASE_DIR = Path(__file__).resolve().parent`; `DB_DIR = BASE_DIR/"db"`; `DB_PATH = DB_DIR/"faces.db"`; `DB_DIR.mkdir(parents=True, exist_ok=True)`.
- **Destructive line:** `if DB_PATH.exists(): DB_PATH.unlink()` — the database file is deleted on every run. The surrounding comment says *"Uncomment during development if you want a fresh DB every run"*, but the code is **not** commented out. Running this script destroys all customer, dataset, photo, cluster, and mapping data.
- Creates the five tables with `CREATE TABLE IF NOT EXISTS` in the newer shape, creates the four indexes, seeds the admin user with `INSERT OR IGNORE`, commits, closes, and prints a summary.
- **Schema-ordering quirk:** `clusters` is created *before* `datasets`, even though `clusters` declares a foreign key to `datasets(uid)`. SQLite tolerates this because FK targets are resolved at DML time, but it is a fragile ordering.

### 6.6 Migration behaviour

**There is no migration system.** No Alembic, no version table, no `schema_version`, no upgrade scripts. Schema evolution is manual: edit `init_db.py`, delete the DB, re-run. The only "migration-like" artefact is the unused `_ensure_schema()` in `face_db.py`.

### 6.7 How each entity is stored

| Entity | Storage | Notes |
|---|---|---|
| **Customers** | `users` table, `role='customer'` | Password plaintext. `get_customers()` (`database/face_db.py:596`) returns `user_id, username, created_at` ordered by username. |
| **Datasets** | `datasets` table | `uid` is a UUID4 string; `db_name` is the human-supplied `dataset_name`; `output_dir` stores the absolute output path; `cluster_grid_path` is filled in *after* processing. |
| **Original photographs** | `photos` table (path only) + files on disk under `input/<uid>/` | The DB stores an **absolute normalized path** (`Path(...).resolve()` in `insert_photo`, `database/face_db.py:152`). The image bytes are never in the DB. |
| **Cluster metadata** | `clusters` table | Composite PK `(dataset_uid, cluster_id)`; representative bbox `x1,y1,x2,y2`; optional `person_name`. |
| **Representative face information** | `clusters` table + the source photograph on disk | The representative is identified by `rep_photo_id` plus its bbox. The cropped face image is **not** stored separately — the grid is regenerated by cropping from the original photo. |
| **Photo-to-cluster relationships** | `mapping` table | PK `(dataset_uid, cluster_id, photo_id)`. A photo may appear in several clusters. |
| **Face embeddings** | **Filesystem only** — `output/<uid>/embeddings/cluster_<id>.npy` | Only **cluster centroids** are persisted. `clusters.cluster_embedding_path` points at the `.npy`. **Individual per-face embeddings are never persisted.** |

### 6.8 Critical storage finding — individual face occurrences are not persisted

The schema has **no face-level table**. There is no `faces` table, no per-face row, no per-face bbox column, and no per-face embedding column.

- `mapping` collapses multiple faces of the same photo into the same `(dataset_uid, cluster_id, photo_id)` row — `insert_many_mappings` and `_save_mappings` both de-duplicate via a set.
- `_pack_face()` (`face/cluster_faces.py:280`) deliberately drops the embedding from the representative record, keeping only `image_path`, `face_id`, `confidence`, `bbox`.
- `_save_clusters()` (`pipeline/process_dataset.py:203`) writes **only** the centroid `.npy` per cluster.

**Consequence:** after processing, the system cannot answer "which faces are in photo X?", "how many faces are in photo X?", "what is the embedding of the second face in photo X?", or "which face occurrence produced this cluster membership?" — all of that information is discarded.

---

## 7. Default Mode End-to-End Workflow

### 7.1 Mermaid — current application architecture

```mermaid
flowchart TB
    subgraph Client["HTTP Client"]
        C1["Admin"]
        C2["Customer"]
    end

    subgraph API["api/main.py — FastAPI app"]
        R1["POST /admin/customers"]
        R2["POST /admin/process_dataset"]
        R3["POST /login"]
        R4["GET /customers/{id}/datasets"]
        R5["GET /customers/{id}/datasets/{uid}"]
        R6["GET .../cluster_grid"]
        R7["GET .../clusters"]
        R8["GET /customer/{uid}/{cluster_id}"]
        H1["_validate_admin"]
        H2["_validate_customer_access"]
    end

    subgraph Pipeline["pipeline/"]
        P1["FaceProcessingPipeline.run"]
        P2["DatasetExtractor.extract"]
        P3["InsightFaceDetector.process_images"]
        P4["FaceClusterer.fit_predict<br/>+ assign_singleton_outliers"]
        P5["save_representative_faces_grid"]
        P6["ClusterDownloader"]
    end

    subgraph Face["face/"]
        F1["InsightFaceDetector<br/>buffalo_l / CPUExecutionProvider"]
        F2["FaceClusterer<br/>HDBSCAN euclidean"]
    end

    subgraph DB["database/face_db.py — FaceDB"]
        D1["connect() per call<br/>WAL, FK ON, timeout=30"]
    end

    subgraph Storage["Storage"]
        S1[("database/db/faces.db<br/>SQLite")]
        S2["input/<uid>/<br/>ZIP + extracted images"]
        S3["output/<uid>/<br/>embeddings/*.npy<br/>cluster_grid.jpg<br/>zips/*.zip"]
    end

    C1 --> R1
    C1 --> R2
    C2 --> R3
    C2 --> R4
    C2 --> R5
    C2 --> R6
    C2 --> R7
    C2 --> R8

    R1 --> H1
    R2 --> H1
    R5 --> H2
    R6 --> H2
    R7 --> H2
    R8 --> H2

    H1 --> D1
    H2 --> D1
    R3 --> D1
    R4 --> D1
    R5 --> D1
    R7 --> D1
    R8 --> D1

    R2 --> P1
    P1 --> P2
    P1 --> P3
    P1 --> P4
    P1 --> P5
    P3 --> F1
    P4 --> F2
    P1 --> D1
    P5 --> S3
    P2 --> S2
    P1 --> S3
    D1 --> S1
    R6 --> S3
    R8 --> S3
    P6 -.-> D1
```

### 7.2 Mermaid — Default Mode execution flow

```mermaid
sequenceDiagram
    participant A as Admin (HTTP)
    participant API as api/main.py
    participant DB as FaceDB (SQLite)
    participant PL as FaceProcessingPipeline
    participant EX as DatasetExtractor
    participant DET as InsightFaceDetector
    participant CL as FaceClusterer
    participant FS as Filesystem

    A->>API: POST /admin/process_dataset (multipart)
    API->>DB: validate_user(admin)
    API->>DB: get_user_by_username(customer)
    API->>FS: mkdir input/<uid>, output/<uid>
    API->>FS: write uploaded ZIP
    API->>DB: INSERT datasets(uid, db_name, customer_id, output_dir)
    API->>PL: run()  [synchronous, blocks event loop]

    PL->>EX: extract(zip_path)
    EX->>FS: extractall(input/<uid>)
    EX-->>PL: dataset_path

    PL->>DB: insert_photo(path) for each image
    DB-->>PL: {path: photo_id}

    PL->>DET: process_images(image_paths)
    DET->>DET: FaceAnalysis.get(img) per image
    DET-->>PL: [{image_path, face_id, bbox, confidence, embedding}]

    PL->>CL: fit_predict(all_faces)
    CL-->>PL: labels (noise = -1)
    PL->>CL: assign_singleton_outliers(...)
    CL-->>PL: representatives + cluster_embeddings

    PL->>FS: np.save(output/<uid>/embeddings/cluster_<id>.npy)
    PL->>DB: INSERT clusters(dataset_uid, cluster_id, rep_photo_id, bbox, path)

    PL->>DB: INSERT mapping(dataset_uid, cluster_id, photo_id)

    PL->>FS: cv2.imwrite(output/<uid>/cluster_grid.jpg)

    PL-->>API: clustered results
    API->>DB: UPDATE datasets SET cluster_grid_path
    API-->>A: {uid, customer_id, customer_username, message, clusters}
```

### 7.3 Stage-by-stage trace

| # | Stage | Source file | Responsible symbol | Input | Output | DB changes | Files generated | Depends on |
|---|---|---|---|---|---|---|---|---|
| 1 | Admin authentication | `api/main.py` | `_validate_admin` (L36) | `admin_username`, `admin_password` | validated admin user dict | `SELECT` on `users` | — | — |
| 2 | Customer authentication | `api/main.py` | `admin_process_dataset` (L80) | `customer_username`, `customer_password` | customer `user_id` | `SELECT` on `users` | — | 1 |
| 3 | ZIP upload | `api/main.py` | `admin_process_dataset` (L80) | `UploadFile` | `input/<uid>/<sanitized name>` | — | uploaded ZIP | 2 |
| 4 | Dataset registration | `database/face_db.py` | `insert_dataset` (L497) | `uid`, `db_name`, `customer_id`, `output_dir` | dataset row | `INSERT INTO datasets` (grid path `NULL`) | `input/<uid>/`, `output/<uid>/` dirs | 3 |
| 5 | Archive extraction | `pipeline/unzip.py` | `DatasetExtractor.extract` (L43) | ZIP path | extracted tree path | — | extracted images under `input/<uid>/` | 4 |
| 6 | Supported image discovery | `pipeline/process_dataset.py` | `_insert_photos` (L154) | dataset path | `{normalized_path: photo_id}` | `INSERT INTO photos` per image (`.jpg/.jpeg/.png/.webp`, case-insensitive) | — | 5 |
| 7 | Image registration | `database/face_db.py` | `insert_photo` (L152) | absolute path | `photo_id` | `INSERT INTO photos`; re-`SELECT` by path | — | 6 |
| 8 | Face detection | `face/detect_face.py` | `InsightFaceDetector.process_images` (L149) → `process_image` (L77) | image paths | list of face dicts | — | — | 7 |
| 9 | Embedding generation | `face/detect_face.py` | `process_image` (L77) + `_normalize` (L61) | image | `embedding` (float32, L2-normalized) | — | — | 8 |
| 10 | Face clustering | `face/cluster_faces.py` | `FaceClusterer.fit_predict` (L42) | face list | `cluster_id` per face (`-1` = noise) | — | — | 9 |
| 11 | Representative selection | `face/cluster_faces.py` | `fit_predict` (L42) + `assign_singleton_outliers` (L168) | clustered faces | representative face per cluster | — | — | 10 |
| 12 | Cluster embedding generation & persistence | `face/cluster_faces.py` (centroid) + `pipeline/process_dataset.py` `_save_clusters` (L203) | `_l2_normalize` (L275), `np.save` | representative embeddings | `output/<uid>/embeddings/cluster_<id>.npy` | `INSERT INTO clusters` | centroid `.npy` | 11 |
| 13 | Photo-to-cluster mapping | `pipeline/process_dataset.py` | `_save_mappings` (L243) → `FaceDB.insert_mapping` (L358) | clustered faces + photo map | mapping rows | `INSERT INTO mapping` (noise `-1` skipped; duplicate `(cid, photo_id)` collapsed) | — | 12 |
| 14 | Representative grid generation | `pipeline/process_dataset.py` | `save_representative_faces_grid` (L279) → `_generate_grid` (L420) | representatives | `cluster_grid.jpg` | — | `output/<uid>/cluster_grid.jpg` | 11 |
| 15 | Cluster retrieval | `api/main.py` + `database/face_db.py` | `list_dataset_clusters` (L185) / `get_dataset_clusters` (L693) | `dataset_uid` | cluster list | `SELECT` on `clusters` | — | 12, 13 |
| 16 | Cluster image export/download | `api/main.py` | `download_cluster_zip` (L192) → `get_dataset_cluster_images` (L712) | `dataset_uid`, `cluster_id` | ZIP file response | `SELECT` join `mapping`→`photos` | `output/<uid>/zips/<uid>_cluster_<cid>.zip` | 13 |

**Note on stage ordering:** the dataset row is inserted **before** processing (stage 4) specifically so that the dataset-scoped foreign keys on `clusters` and `mapping` resolve. The `cluster_grid_path` is written **after** processing completes (stage 16's caller, `api/main.py` after `.run()` returns).

### 7.4 Function-call chain (condensed)

```text
admin_process_dataset (api/main.py:80)
└─ FaceProcessingPipeline.run (pipeline/process_dataset.py:67)
   ├─ DatasetExtractor.extract (pipeline/unzip.py:43)
   │  └─ zipfile.ZipFile.extractall
   ├─ FaceProcessingPipeline._insert_photos (pipeline/process_dataset.py:154)
   │  └─ FaceDB.insert_photo (database/face_db.py:152)
   ├─ FaceProcessingPipeline._detect_faces (pipeline/process_dataset.py:183)
   │  └─ InsightFaceDetector.process_images (face/detect_face.py:149)
   │     └─ InsightFaceDetector.process_image (face/detect_face.py:77)
   │        ├─ InsightFaceDetector._read_image (face/detect_face.py:66)
   │        ├─ FaceAnalysis.get
   │        └─ InsightFaceDetector._normalize (face/detect_face.py:61)
   ├─ FaceClusterer.fit_predict (face/cluster_faces.py:42)
   │  ├─ hdbscan.HDBSCAN(metric="euclidean", min_cluster_size=2, min_samples=1).fit_predict
   │  └─ FaceClusterer._l2_normalize (face/cluster_faces.py:275)
   ├─ FaceClusterer.assign_singleton_outliers (face/cluster_faces.py:168)
   ├─ FaceProcessingPipeline._save_clusters (pipeline/process_dataset.py:203)
   │  ├─ numpy.save
   │  └─ FaceDB.insert_cluster (database/face_db.py:234)
   ├─ FaceProcessingPipeline._save_mappings (pipeline/process_dataset.py:243)
   │  └─ FaceDB.insert_mapping (database/face_db.py:358)
   └─ FaceProcessingPipeline._generate_grid (pipeline/process_dataset.py:420)
      └─ save_representative_faces_grid (pipeline/process_dataset.py:279)
```

---

## 8. Face Detection and Embedding Pipeline

Implementation: `face/detect_face.py`, class `InsightFaceDetector`.

### 8.1 Model configuration

| Parameter | Value | Source |
|---|---|---|
| Model name | `buffalo_l` | `face/detect_face.py:34` — `FaceAnalysis(name="buffalo_l", providers=self.providers)` |
| Execution providers (default) | `["CPUExecutionProvider"]` | `face/detect_face.py:28` — `providers=None` → defaults to CPU |
| Detection size | `(640, 640)` | `face/detect_face.py:28` — `det_size=(640,640)` |
| `ctx_id` | `0` | `face/detect_face.py:28` |
| Model lifecycle | **Eagerly loaded in the constructor** via `self.app.prepare(ctx_id=ctx_id, det_size=det_size)` | `face/detect_face.py:34` |
| Reuse | One detector instance per `FaceProcessingPipeline` instance; the pipeline constructs it in `__init__` (`pipeline/process_dataset.py:40`) | — |

**Model cache verified present** at `C:\Users\DELL\.insightface\models\buffalo_l` (`det_10g.onnx`, `w600k_r50.onnx`, `1k3d68.onnx`, `2d106det.onnx`, `genderage.onnx`).

### 8.2 Detection and embedding extraction

`InsightFaceDetector.process_image(image_path, normalize_embedding=True)` (`face/detect_face.py:77`):

1. Raises `FileNotFoundError` if the path does not exist.
2. Reads the image with `cv2.imread` via `_read_image` (`face/detect_face.py:66`), raising `ValueError(f"Cannot read image: {image_path}")` if the read fails.
3. Calls `self.app.get(img)`.
4. For **each** detected face:
   - **Bounding box:** `face.bbox.astype(int).tolist()` → `[x1, y1, x2, y2]`; the returned dict also includes `width` and `height`.
   - **Confidence:** `float(face.det_score)`.
   - **Embedding:** `face.embedding.astype(np.float32)`, optionally L2-normalized by `_normalize` (`face/detect_face.py:61`).
5. Returns a list of dicts with keys `image_path`, `face_id` (enumeration index within the image), `bbox` (`x1,y1,x2,y2,width,height`), `confidence`, `embedding`.

**Multiple faces per image are all returned** — there is no cap, no top-k selection, and no face-size filtering at this layer.

### 8.3 Embedding properties

| Property | Value | Evidence |
|---|---|---|
| Dimension | **512** | **VERIFIED** by runtime probe: live `FaceAnalysis.get()` on a real dataset JPEG returned `embedding.shape == (512,)`; the persisted centroid `output/41e87b1c-4900-4ca9-8390-b68e9ca275d7/embeddings/cluster_0.npy` has shape `(512,)`, dtype `float32`. |
| Dtype | `float32` | `face/detect_face.py:77` (`astype(np.float32)`); confirmed on the persisted `.npy`. |
| Normalization | L2-normalized by default (`normalize_embedding=True`) | `_normalize` (`face/detect_face.py:61`) divides by the L2 norm; a zero vector is returned unchanged. |
| Raw (un-normalized) norm | ≈ **25.396** | **VERIFIED** by runtime probe (`norm_raw` on the live detector output). |
| Storage | **Not persisted per face** | Only cluster centroids are written (§6.8). |

### 8.4 Error handling

| Condition | Behaviour | Location |
|---|---|---|
| Image file missing | `FileNotFoundError` raised | `face/detect_face.py:77` |
| Image unreadable by OpenCV | `ValueError("Cannot read image: ...")` | `face/detect_face.py:66` |
| **No faces found** | **Returns an empty list — no exception, no warning** | `face/detect_face.py:77` |
| Multiple faces | All returned | `face/detect_face.py:77` |
| Failure on one image in a batch | Caught per image inside `process_images` (`face/detect_face.py:149`), logged via `logger.error`, and the loop **continues** with the remaining images | `face/detect_face.py:149` |

### 8.5 Runtime verification performed during this audit

Executed offline against the project virtual environment (`.venv`, Python 3.13.5) using the cached `buffalo_l` model on a real extracted photograph
`input/41e87b1c-4900-4ca9-8390-b68e9ca275d7/photo_app_data/WhatsApp Image 2026-06-08 at 10.34.43 PM.jpeg`:

```text
n_faces        = 6
embedding_shape= (512,)
norm_raw       = 25.395973205566406
det_score      = 0.90047287940979
bbox           = [272, 213, 381, 335]
```

This confirms at runtime that (a) the embedding dimension is 512, (b) multiple faces per photograph are detected and returned, and (c) the detector emits a confidence score and a pixel-space bounding box. *(InsightFace writes a harmless `FutureWarning: estimate is deprecated` to stderr during this probe; the Python output itself is valid.)*

---

## 9. Clustering Implementation

Implementation: `face/cluster_faces.py`, class `FaceClusterer`.

### 9.1 HDBSCAN configuration

| Parameter | Configured value | Effective value | Notes |
|---|---|---|---|
| `min_cluster_size` | `2` (`face/cluster_faces.py:21`) | `2` | The constructor stores it, but `fit_predict` **hardcodes** `min_cluster_size=2`; the instance attribute is ignored. |
| `min_samples` | `1` (`face/cluster_faces.py:21`) | `1` | Same — the instance attribute is ignored. |
| `metric` | `"xyz"` (`face/cluster_faces.py:21`) | `"euclidean"` | The constructor default `"xyz"` is **not** a valid HDBSCAN metric and is never used; `fit_predict` hardcodes `metric="euclidean"`. A `metric="cosine"` variant exists but is commented out. |
| `allow_single_cluster` | — | `False` (library default) | The argument is commented out in the source. |
| `clusterer` | `hdbscan.HDBSCAN(...)` | — | Instantiated inside `fit_predict` on every call. |

**Confirmed:** the constructor parameters are decorative. Changing `FaceClusterer(min_cluster_size=5)` has **no effect** on the clustering result.

### 9.2 `fit_predict(face_results)` (`face/cluster_faces.py:42`)

1. Empty input → returns `([], {}, {})`.
2. Builds an embedding matrix from the face results.
3. **Re-normalizes** each row by its L2 norm before clustering.
4. `labels = clusterer.fit_predict(embeddings)`.
5. Assigns `r["cluster_id"] = int(cid)` onto each face result.
6. Returns `(clustered_results, representative_faces, cluster_embeddings)`.

### 9.3 Noise handling

- HDBSCAN noise is label **`-1`**.
- Noise faces are **excluded** from representative selection and from centroid computation.
- Noise faces are **excluded** from the `mapping` table (`_save_mappings` skips `cid == -1`, `pipeline/process_dataset.py:243`).
- `assign_singleton_outliers(clustered_results, representative_faces, cluster_embeddings, confidence_threshold=0.77)` (`face/cluster_faces.py:168`) **promotes** high-confidence noise faces into their own singleton clusters:
  - a noise face with `confidence >= 0.77` becomes a new cluster whose ID starts at `max(reps.keys(), default=-1) + 1`;
  - the promoted face becomes both the representative and the sole member of that cluster;
  - its own L2-normalized embedding is written into `cluster_embeddings`;
  - the promoted `cluster_id` is written back onto the face result.

### 9.4 Representative-face selection

- Within each cluster, the face with the **highest `confidence`** becomes the representative.
- Ties are broken by **first occurrence** (the comparison is a strict `>`).
- The representative record is produced by `_pack_face(r)` (`face/cluster_faces.py:280`), which retains **only** `image_path`, `face_id`, `confidence`, `bbox` — the embedding is deliberately **not** carried into the representative record.

### 9.5 Cluster centroid computation

- Centroid = `np.mean(embs, axis=0)` over the cluster's member embeddings.
- The centroid is then **L2-normalized** by `_l2_normalize` (`face/cluster_faces.py:275`).
- Stored as `{"cluster_embedding": centroid, "cluster_size": len(embs)}`.
- Persisted by `_save_clusters` (`pipeline/process_dataset.py:203`) to `output/<uid>/embeddings/cluster_<cluster_id>.npy` via `numpy.save`, with the path recorded in `clusters.cluster_embedding_path`.

**Runtime-verified:** `cluster_0.npy` → shape `(512,)`, dtype `float32`, L2 norm `1.0` — confirming the normalized centroid is what is written to disk.

### 9.6 Cluster ID semantics

- Cluster IDs are produced by HDBSCAN (non-negative labels) and then extended by `assign_singleton_outliers` with IDs above the maximum existing one.
- They are **only unique within a dataset** — the database enforces uniqueness via the composite primary key `(dataset_uid, cluster_id)`.
- `FaceDB.get_cluster()` (`database/face_db.py:284`), `update_person_name()` (`database/face_db.py:329`), `get_photo_clusters()` (`database/face_db.py:775`), `search_person()` (`database/face_db.py:809`), and `get_cluster_images()` (`database/face_db.py:834`) all query by `cluster_id` **without** a `dataset_uid` scope — a cross-dataset collision hazard (see §13).

---

## 10. Image Storage and Retrieval

### 10.1 Storage layout

```text
input/<dataset_uid>/
├── <original uploaded filename>.zip
└── <extracted tree>/...            # photographs, arbitrary nesting

output/<dataset_uid>/
├── embeddings/
│   └── cluster_<cluster_id>.npy    # L2-normalized centroid, float32 (512,)
├── cluster_grid.jpg                # representative contact sheet
└── zips/
    └── <dataset_uid>_cluster_<cluster_id>.zip
```

- `dataset_uid` is a UUID4 string generated in `api/main.py` (`admin_process_dataset`).
- `input/<uid>` and `output/<uid>` are created with `mkdir(parents=True, exist_ok=True)` before the upload is written.
- The uploaded filename is sanitized with `Path(file.filename).name` before being used as the on-disk name.
- The `photos.path` column stores the **absolute, resolved** path (`Path(...).resolve()` in `insert_photo`, `database/face_db.py:152`), so the database is tied to the absolute layout of the machine that produced it.

### 10.2 Retrieval paths

| Consumer | Mechanism | Source |
|---|---|---|
| Cluster grid image | `FileResponse` over `datasets.cluster_grid_path` | `api/main.py:174` |
| Cluster photo list | `SELECT p.path FROM mapping m JOIN photos p ON p.photo_id = m.photo_id WHERE m.dataset_uid = ? AND m.cluster_id = ?` | `FaceDB.get_dataset_cluster_images`, `database/face_db.py:712` |
| Cluster ZIP export | `zipfile.ZipFile(..., "w", ZIP_DEFLATED)`; each image added by basename | `api/main.py:192` |
| Standalone image export | `ClusterDownloader.download_cluster_images` writes `{cluster_id}_{idx}.jpg` via `cv2.imread`/`cv2.imwrite` | `pipeline/download.py:41` |

### 10.3 `ClusterDownloader` (`pipeline/download.py`)

- `__init__(db: Optional[FaceDB] = None)` (`pipeline/download.py:33`) uses the supplied `FaceDB` or creates a default one.
- `download_cluster_images(cluster_id, output_dir="output/downloads")` (`pipeline/download.py:41`):
  - creates `output_dir/cluster_{cluster_id}`;
  - calls `self.db.get_cluster_images(cluster_id)` — **not dataset-scoped**;
  - `print(rows)` — progress goes to stdout, not the logger;
  - returns `[]` with a warning if there are no rows;
  - reads each path with `cv2.imread`, **skips** missing/unreadable files with a warning, and writes `{cluster_id}_{idx}.jpg` with `cv2.imwrite`;
  - returns the list of saved paths.
- The face-cropping code is **commented out** (the `crop_faces` parameter is commented out in the signature too).
- `pipeline/download_cluster.py` calls this with `cluster_id=9` at import time; it is **not** wired into the API.

### 10.4 Representative grid generation

`save_representative_faces_grid(representative_faces, output_path="output/cluster_grid.jpg", face_size=180, padding=20, columns=5)` (`pipeline/process_dataset.py:279`):

1. Sorts representatives by cluster ID.
2. Crops the bbox from the source image, clamping coordinates to `>= 0`.
3. Skips representatives whose source image is missing, unreadable, or whose crop is empty.
4. Resizes each crop to `180 × 180`.
5. Draws a `Cluster {id}` label.
6. Lays the tiles out in a 5-column grid on a white background.
7. Writes the result with `cv2.imwrite`.

`_generate_grid` (`pipeline/process_dataset.py:420`) calls it with `self.output_dir / "cluster_grid.jpg"`.

### 10.5 Archive extraction — `DatasetExtractor` (`pipeline/unzip.py`)

- `__init__(extract_dir="input", overwrite=False)` (`pipeline/unzip.py:30`).
- `extract(zip_path)` (`pipeline/unzip.py:43`):
  - raises `FileNotFoundError(f"ZIP file not found: {zip_path}")` if the archive is missing;
  - `self.extract_dir.mkdir(parents=True, exist_ok=True)`;
  - if `overwrite` is `True`, logs a warning and recursively clears the extract directory via `_delete_dir` (`pipeline/unzip.py:99`) — **the pipeline constructs the extractor with the default `overwrite=False`, so the directory is never cleared**;
  - opens the archive with `zipfile.ZipFile(zip_path, "r")` and calls `zip_ref.extractall(self.extract_dir)`;
  - logs `"Extracting dataset"` / `"Extraction completed"`;
  - returns `self.extract_dir`.
- **Security note:** `extractall` is used **without member-path sanitization** — a crafted archive containing `../` path segments can write outside `extract_dir` (zip-slip). This is a confirmed weakness of the current implementation.

---

## 11. Error Handling and Logging

### 11.1 Logging configuration

| Module | Configuration |
|---|---|
| `pipeline/unzip.py` | Module-level `logging.basicConfig(level=INFO, format="%(asctime)s \| %(levelname)s \| %(message)s")`; `logger = logging.getLogger(__name__)` |
| `face/detect_face.py` | Same module-level `logging.basicConfig(...)` pattern |
| `pipeline/process_dataset.py` | Same module-level `logging.basicConfig(...)` pattern |
| `database/face_db.py` | **No logging configuration.** Imports `from fastapi import logger` — FastAPI's logger, not the stdlib `logging` module — and uses `print()` for progress output. |
| `api/main.py` | **No logging at all.** No `logging` import, no logger, no request logging middleware. |

Because `basicConfig` is called at import time in three separate modules, the **first imported module wins** and subsequent `basicConfig` calls are no-ops. The effective log format is whichever module is imported first.

### 11.2 Exception handling inventory

| Location | Pattern | Consequence |
|---|---|---|
| `api/main.py` | `HTTPException` with explicit status codes and messages | Consistent for API-level errors. |
| `FaceDB.insert_dataset` (`database/face_db.py:497`) | `try/except` → `print(...)`, **swallows** the exception | A failed dataset insert is invisible to the caller; processing continues against a non-existent dataset row and later FK inserts fail. |
| `FaceDB.update_dataset_grid_path` (`database/face_db.py:535`) | `try/except` → `print(...)`, **swallows** the exception | The grid path may silently remain `NULL` while the API still reports success. |
| `FaceDB.insert_cluster` (`database/face_db.py:234`) | `print()` for progress | Not an error path, but inconsistent with the rest of the codebase. |
| `FaceDB.insert_mapping` (`database/face_db.py:358`) | `print()` for progress | Same. |
| `FaceDB.get_dataset_cluster_images` (`database/face_db.py:712`) | `print()` for progress | Same. |
| `InsightFaceDetector.process_images` (`face/detect_face.py:149`) | Per-image `try/except` → `logger.error`, continues | A corrupt image is skipped; the dataset still "succeeds" with fewer photos. |
| `DatasetExtractor.extract` (`pipeline/unzip.py:43`) | Raises `FileNotFoundError` | Propagates to the API as an unhandled 500. |
| `InsightFaceDetector.process_image` (`face/detect_face.py:77`) | Raises `FileNotFoundError` / `ValueError` | Propagates. |
| `FaceDB.insert_photo` (`database/face_db.py:152`) | Raises `sqlite3.IntegrityError` on duplicate path | Propagates as an unhandled 500. |
| `FaceProcessingPipeline.run` (`pipeline/process_dataset.py:67`) | **No top-level try/except** | Any failure aborts the whole request mid-way, leaving a partially-populated dataset row. |

### 11.3 Global error handling

There is **no** `@app.exception_handler(...)` registration, no custom exception middleware, and no structured error envelope. Unhandled exceptions surface as FastAPI's default `500 Internal Server Error` with no application-level context. `HTTPException` messages are plain strings with no error code, no request ID, and no logging.

---

## 12. Existing Background Processing

**There is no background processing mechanism in the current application.** This is a confirmed, source-verified absence.

| Mechanism | Present? | Evidence |
|---|---|---|
| Task queue (Celery / RQ / arq / Dramatiq) | **No** | Not in `requirements.txt`; no import anywhere in the repository. |
| `BackgroundTasks` (FastAPI/Starlette) | **No** | `BackgroundTasks` is not imported in `api/main.py`. |
| `asyncio.create_task` / `asyncio.to_thread` / thread pool | **No** | No `asyncio` usage in the repository. |
| Worker process / scheduler / cron | **No** | No such module. |
| Job / task status table | **No** | The schema has no job table; `datasets` has no status column. |
| Progress reporting | **No** | `tqdm` is declared in `requirements.txt` but **is not imported anywhere** in the repository. |
| Cancellation / retry / resume | **No** | No such code paths. |

**What actually happens:** `admin_process_dataset` is declared `async def` but calls `FaceProcessingPipeline.run()` **directly and synchronously** (`api/main.py`, inside the handler body). The entire Default Mode pipeline — ZIP extraction, OpenCV reads, InsightFace inference on every photograph, HDBSCAN fitting, centroid persistence, and grid rendering — executes on the event-loop thread. The HTTP response is not produced until all of it finishes.

**Consequences (confirmed):**

- The event loop is blocked for the full processing duration; no other request can be served concurrently.
- A client disconnect or server restart mid-processing loses all in-flight work.
- The dataset row already exists (inserted before processing), so a crash leaves a dataset with **zero** clusters and a `NULL` `cluster_grid_path` — a permanently "empty" dataset with no way to retry.
- There is no way for a client to learn how far processing has progressed.

---

## 13. Current Technical Limitations

### 13.1 Confirmed limitations (verified from source and/or runtime)

| # | Question | Finding | Evidence |
|---|---|---|---|
| 1 | Can the DB represent multiple face occurrences in one photograph? | **Partially.** A photo can belong to **multiple clusters** (`mapping` PK is `(dataset_uid, cluster_id, photo_id)`), but a **single face occurrence** within a photo is not representable — there is no face-level table, no per-face row, and no per-face bbox column. Two faces of the same photo in the same cluster collapse to one mapping row. | `mapping` schema; `_save_mappings` de-duplicates via a set (`pipeline/process_dataset.py:243`); runtime probe found **6 faces** in one photograph, all of which were detected but only cluster-level information survives. |
| 2 | Is every detected face embedding persisted? | **No.** Only **cluster centroids** are persisted, as `.npy` files under `output/<uid>/embeddings/`. Individual face embeddings are discarded after clustering. `_pack_face` explicitly drops the embedding from the representative record. | `pipeline/process_dataset.py:203`; `face/cluster_faces.py:280`; runtime: `cluster_0.npy` shape `(512,)`, norm `1.0`. |
| 3 | Can embeddings be retrieved efficiently by dataset? | **No — and the question does not apply to the current design.** Embeddings are not in the database at all; they are files on disk. There is no SQL path to embeddings, no vector index, and no embedding lookup by dataset. Retrieval would require filesystem enumeration plus `numpy.load`. | `clusters.cluster_embedding_path` is the only DB pointer; no embedding column/table exists. |
| 4 | Does clustering support incremental updates? | **No.** `fit_predict` performs a single batch HDBSCAN fit over the entire face list. There is no `partial_fit`, no re-clustering path, no merge of new faces into existing clusters, and no way to add a photograph to an already-processed dataset. | `face/cluster_faces.py:42`. |
| 5 | Does the app support concurrent image processing? | **No.** Processing is synchronous inside the request handler; one `InsightFaceDetector` (and therefore one loaded model) per pipeline instance; the event loop is blocked. | `api/main.py` `admin_process_dataset`; `pipeline/process_dataset.py:40`. |
| 6 | Do processing jobs survive API restarts? | **No.** No job table, no queue, no persisted processing state. The dataset row is inserted before processing, so a restart leaves an orphaned dataset with no clusters. | Schema has no job/status table; `api/main.py` insert-then-process ordering. |
| 7 | Can searches run while dataset ingestion is ongoing? | **Partially.** SQLite WAL mode permits readers alongside a writer, so read endpoints can technically be served during processing. However there is **no transaction spanning the pipeline** and **no job-state gate**, so readers observe a partially-populated dataset (photos inserted but clusters not yet, or clusters but no grid path). The event-loop blocking (§13.1 #5) means in practice the server is unresponsive during ingestion. | `FaceDB.connect()` (`database/face_db.py:28`); no transaction in `run()`; synchronous handler. |
| 8 | Are upload and processing separate execution stages? | **No.** Upload, extraction, detection, clustering, centroid persistence, mapping, and grid generation all occur in a single request. The only separation is *logical* (the dataset row is written first). | `api/main.py`; `pipeline/process_dataset.py:67`. |
| 9 | Are DB operations safe under concurrent access? | **Partially.** WAL + `timeout=30` + `PRAGMA foreign_keys = ON` + per-call connections are reasonable. But: `insert_dataset` and `update_dataset_grid_path` **swallow exceptions**; there is no transaction spanning multi-step writes; and several read methods are **not dataset-scoped** (`get_cluster`, `update_person_name`, `get_photo_clusters`, `search_person`, `get_cluster_images`), so concurrent datasets can cross-contaminate results. | `database/face_db.py:28`, `:497`, `:535`, `:284`, `:329`, `:775`, `:809`, `:834`. |
| 10 | Does the storage layout support multiple dataset types? | **No.** There is a single `datasets` table with no `type`/`kind`/`mode` column, and a single `input/<uid>` / `output/<uid>` layout. `db_name` is a free-text label only. | `datasets` schema; `api/main.py` `BASE_INPUT`/`BASE_OUTPUT`. |

### 13.2 Additional confirmed limitations

| # | Limitation | Evidence |
|---|---|---|
| 11 | **No authentication on dataset listing.** `GET /customers/{customer_id}/datasets` has no auth and no ownership check. | `api/main.py:156-157` |
| 12 | **Ownership checks are self-asserted.** `_validate_customer_access` compares the caller-supplied `customer_id` to the stored one; it does not authenticate the caller. | `api/main.py:47` |
| 13 | **Plaintext passwords.** `validate_user` compares raw strings; the seeded admin is `admin`/`admin`. | `database/face_db.py:484`; `database/init_db.py` |
| 14 | **Admin credentials in the URL query string** for `POST /admin/customers`. | `api/main.py:57` |
| 15 | **Zip-slip in archive extraction** — `extractall` without member sanitization. | `pipeline/unzip.py:43` |
| 16 | **Destructive DB bootstrap** — `init_db.py` unconditionally deletes `faces.db`. | `database/init_db.py` |
| 17 | **Schema drift** between `face_db._ensure_schema()` (unused, older) and the live DB / `init_db.py` (newer). | §6.4 |
| 18 | **Dead/broken scripts** — `search_cluster.py` and `view_data.py` query a non-existent `faces` table and would raise `sqlite3.OperationalError`. | `database/search_cluster.py`, `database/view_data.py` |
| 19 | **No migration system, no tests, no CI configuration.** | Repository inventory |
| 20 | **Absolute paths stored in the DB** — `photos.path` and `datasets.output_dir` are machine-specific. | `database/face_db.py:152`, `:497` |
| 21 | **Clusterer constructor parameters are ignored** — `min_cluster_size`, `min_samples`, and `metric` are hardcoded inside `fit_predict`; the default `metric="xyz"` is not even a valid HDBSCAN metric. | `face/cluster_faces.py:21`, `:42` |
| 22 | **No face-level identity** — `person_name` exists on `clusters` but there is no per-face name, and `update_person_name` is not exposed by any API route. | `database/face_db.py:329`; no route references it |
| 23 | **No dataset deletion endpoint** — there is no way to remove a dataset, its rows, or its files through the API. | Route inventory |
| 24 | **No pagination** on any list endpoint. | Route inventory |
| 25 | **Model load cost per pipeline** — the InsightFace model is loaded eagerly in `InsightFaceDetector.__init__`, i.e. once per request that processes a dataset. | `face/detect_face.py:34`; `pipeline/process_dataset.py:40` |

### 13.3 Potential limitations requiring further testing (NOT VERIFIED)

These were **not** proven by this audit and would need targeted load/concurrency testing before being relied upon:

| # | Question | Status |
|---|---|---|
| 1 | Whether SQLite WAL + `timeout=30` is sufficient under realistic concurrent write load (multiple simultaneous dataset uploads). | **NOT VERIFIED** — no concurrency test was run. |
| 2 | Actual wall-clock throughput and memory ceiling for InsightFace inference on CPU for large datasets. | **NOT VERIFIED** — only a single-image probe was run. |
| 3 | Whether the `timeout=30` busy timeout is exceeded under a realistic write burst, and what the resulting failure mode looks like. | **NOT VERIFIED** |
| 4 | Whether HDBSCAN's memory/time profile is acceptable for very large face counts (e.g. 100k+ faces). | **NOT VERIFIED** |
| 5 | Whether `cv2.imwrite`/`cv2.imread` handle the full range of formats the app claims to support (`.webp`, `.png`) on the target deployment platform. | **NOT VERIFIED** — only `.jpeg` was exercised. |
| 6 | Whether the `zipfile` export of a very large cluster (thousands of images) exceeds memory or request timeouts. | **NOT VERIFIED** |
| 7 | Whether the `insightface` package's model download path works in a network-isolated deployment (the audit only verified the *cached* model). | **NOT VERIFIED** for fresh installs |
| 8 | Whether `hdbscan` is importable on every supported platform (it has known Windows build considerations); it is installed and working in this workspace's `.venv`. | **NOT VERIFIED** for other platforms |
| 9 | Behaviour of `assign_singleton_outliers` when the promoted cluster ID would collide with an existing HDBSCAN label. | **NOT VERIFIED** — no runtime case was constructed. |
| 10 | Whether `get_photo_clusters` / `get_cluster_images` cross-dataset contamination is observable in practice (it requires two datasets with overlapping `cluster_id` values). | **NOT VERIFIED** — the live DB has only one dataset. |

---

## 14. Reusable Components

### 14.1 A. Components reusable without changes

| Component | Location | Why it is reusable as-is |
|---|---|---|
| `InsightFaceDetector` | `face/detect_face.py:28` | Self-contained, provider-parameterised, returns a clean per-face dict (path, face id, bbox, confidence, embedding). It already returns **all** faces in an image, which is exactly what a live/streaming path needs. The only caveat is that the model is loaded eagerly per instance — acceptable if a single long-lived instance is reused. |
| `_normalize` / `_l2_normalize` | `face/detect_face.py:61`, `face/cluster_faces.py:275` | Pure, dependency-free, numerically correct L2 normalisation. Directly reusable for any embedding comparison. |
| `FaceDB.connect()` | `database/face_db.py:28` | Correct WAL + foreign-key + busy-timeout configuration. Reusable as the connection factory for any new access path. |
| `FaceDB` read methods that are properly dataset-scoped | `get_dataset` (`:559`), `get_customer_datasets` (`:577`), `get_customers` (`:596`), `get_dataset_clusters` (`:693`), `get_dataset_cluster_images` (`:712`) | These already scope by `dataset_uid` and are exactly the read primitives a Live Mode needs. |
| `FaceDB.insert_photo` / `insert_cluster` / `insert_mapping` | `:152`, `:234`, `:358` | Correctly target the live schema and use the composite dataset-scoped keys. |
| `DatasetExtractor.extract` | `pipeline/unzip.py:43` | Functional for ZIP ingestion. (The zip-slip weakness is a security concern to address separately, but the extraction mechanics are sound.) |
| `save_representative_faces_grid` | `pipeline/process_dataset.py:279` | Pure OpenCV function that takes a list of representative faces and renders a contact sheet. Fully reusable for any source of representatives. |
| `FaceProcessingPipeline._insert_photos` / `_detect_faces` | `pipeline/process_dataset.py:154`, `:183` | The extension filter and the photo→face-map construction are reusable for any ingestion source. |
| `FaceClusterer.assign_singleton_outliers` | `face/cluster_faces.py:168` | A self-contained policy for promoting high-confidence noise faces into singleton clusters; reusable verbatim. |
| `ClusterDownloader.download_cluster_images` | `pipeline/download.py:41` | Functional image export (with the dataset-scoping caveat noted in §14.2). |
| `FaceDB.validate_user` / `get_user_by_username` | `database/face_db.py:484`, `:466` | Functional credential checks. (The plaintext storage must be fixed, but the call shape is reusable.) |
| The `datasets` / `users` / `photos` / `clusters` / `mapping` schema | `database/init_db.py` | The composite, dataset-scoped keys are already the right shape for multi-dataset operation. |

### 14.2 B. Components requiring modification or additional functionality

| Component | Location | What must change | Why |
|---|---|---|---|
| **Authentication model** | `api/main.py:36`, `:47`, `:143` | Introduce token/session issuance at `/login`, a dependency that resolves the caller, and ownership checks based on the *authenticated* principal rather than a caller-supplied `customer_id`. | Current ownership validation is self-asserted; `GET /customers/{id}/datasets` has no check at all. |
| **Password storage** | `database/face_db.py:424`, `:484` | Hash passwords (e.g. Argon2/bcrypt/PBKDF2) and verify with a constant-time comparison. | Plaintext passwords, including the seeded `admin`/`admin`. |
| **`FaceDB._ensure_schema()`** | `database/face_db.py:42` | Delete it, or replace it with a real migration mechanism that matches the live schema. | It is an unused, divergent schema definition that would corrupt the DB if re-enabled. |
| **Migration capability** | — | Add a versioned migration path (Alembic or an equivalent) before any schema change. | No migration system exists; schema changes currently require deleting the database. |
| **`FaceClusterer` configuration** | `face/cluster_faces.py:21`, `:42` | Make `fit_predict` actually use `self.min_cluster_size`, `self.min_samples`, and `self.metric`; fix the invalid default `metric="xyz"`. | The constructor arguments are currently dead. |
| **Clustering for incremental data** | `face/cluster_faces.py:42` | Add a path that assigns a new face to existing clusters (centroid distance / nearest-centroid) without a full re-fit, or an explicit re-cluster operation. | HDBSCAN is batch-only; a live stream needs assignment against existing centroids. |
| **Embedding persistence** | `pipeline/process_dataset.py:203` | Persist **per-face** embeddings (DB blob or per-dataset `.npy` store) with a face-level identifier, and persist per-face bbox/confidence. | Individual embeddings are currently discarded, which makes live matching and re-clustering impossible. |
| **Face-level schema** | `database/init_db.py` | Add a face-occurrence table (e.g. `faces(dataset_uid, photo_id, face_id, bbox, confidence, embedding_path/embedding)`) and reference it from `mapping`. | The current schema cannot represent multiple face occurrences in one photograph. |
| **`get_photo_clusters`, `get_cluster_images`, `get_cluster`, `update_person_name`, `search_person`** | `database/face_db.py:284`, `:329`, `:775`, `:809`, `:834` | Add `dataset_uid` scoping to every one of them. | These query by `cluster_id` alone and will return cross-dataset results once more than one dataset exists. |
| **`insert_dataset` / `update_dataset_grid_path`** | `database/face_db.py:497`, `:535` | Stop swallowing exceptions; use the logger and re-raise or return a typed error. | Silent failures make ingestion state untrustworthy. |
| **`ClusterDownloader.download_cluster_images`** | `pipeline/download.py:41` | Accept and use `dataset_uid`; replace `print()` with the logger. | It calls the non-scoped `get_cluster_images`. |
| **Pipeline orchestration** | `pipeline/process_dataset.py:67` | Split into discrete, resumable stages with persisted state; move execution off the request thread. | Required for durability and concurrency (§12). |
| **Job / processing state** | — | Add a `jobs` (or equivalent) table with status, progress, error, timestamps, and a dataset FK. | No way to track, resume, or report on ingestion. |
| **API error handling** | `api/main.py` | Add an exception handler and structured error responses; add request logging. | Unhandled failures surface as bare 500s with no context. |
| **Upload sanitisation** | `pipeline/unzip.py:43` | Validate/sanitise archive member paths before extraction. | Zip-slip risk. |
| **`init_db.py`** | `database/init_db.py` | Remove the unconditional `DB_PATH.unlink()`; make reset an explicit, opt-in flag. | The script is destructive by default. |
| **Dead scripts** | `database/search_cluster.py`, `database/view_data.py` | Delete or update to the current schema. | They query a non-existent `faces` table. |
| **Model lifecycle** | `face/detect_face.py:34` | Provide a shared/long-lived detector instance (or a model registry) rather than one per request. | Model load cost is paid on every dataset upload. |
| **Pagination / limits** | `api/main.py` route handlers | Add pagination and result caps to list and export endpoints. | Unbounded result sets. |
| **Dataset lifecycle** | — | Add delete/retire endpoints that clean up rows and files. | No way to remove a dataset today. |

### 14.3 Modules that should be introduced later for Live Mode (not implemented here)

These are **proposed future modules only**. Nothing in this list exists in the repository today.

| Proposed module | Responsibility |
|---|---|
| `pipeline/live_ingest.py` | Accept individual images (or a watch folder / stream) and drive the per-image detect → embed → assign path. |
| `pipeline/job_queue.py` | A durable job abstraction with a worker loop, status transitions, retries, and cancellation. |
| `database/job_store.py` | Persistence for job rows: status, progress counters, error text, timestamps, dataset FK. |
| `face/face_matcher.py` | Assign a new embedding to an existing cluster by nearest-centroid distance, with a configurable threshold and an "unknown / new identity" path. |
| `face/embedding_store.py` | A dataset-scoped embedding store (per-face `.npy` files or a DB-backed blob table) with efficient retrieval for a dataset. |
| `database/face_store.py` | CRUD for face occurrences: per-face bbox, confidence, embedding reference, and photo linkage. |
| `api/live_routes.py` | Live Mode endpoints (ingest, status, stream results) — separate from the existing Default Mode routes. |
| `api/auth.py` | Token issuance/verification and reusable ownership dependencies. |
| `config/settings.py` | Centralised, environment-driven configuration (model name, providers, det size, thresholds, paths) replacing hard-coded values. |
| `database/migrations/` | Versioned schema migrations. |
| `tests/` | A test suite covering the pipeline, the data layer, and the new Live Mode paths. |

---

## 15. Required Extensions for Live Mode

This section states **what Live Mode would need**, based strictly on the confirmed gaps in §13. It is a requirements analysis, **not** an implementation plan, and nothing here has been built.

### 15.1 Functional gaps

| Gap | Current state | Extension needed |
|---|---|---|
| Per-face persistence | Only cluster centroids survive | A face-occurrence store holding every detected face's bbox, confidence, and embedding. |
| Incremental assignment | HDBSCAN batch fit only | A nearest-centroid assignment path against existing cluster centroids, with a distance threshold and an explicit "new identity" outcome. |
| Streaming ingestion | ZIP-only, one-shot | A per-image ingestion path that reuses `InsightFaceDetector.process_image`. |
| Job durability | None | A persisted job model with status and progress, plus a worker that survives restarts. |
| Dataset type | Single implicit type | A `datasets.type` (or `mode`) discriminator so Default and Live datasets can coexist and be queried separately. |
| Live search | No embedding retrieval path | A dataset-scoped embedding lookup so a live query can be answered against the right dataset only. |
| Face identity | `person_name` only on clusters, no API | A way to name/label faces and to propagate names to the face level. |

### 15.2 Non-functional gaps

| Gap | Current state | Extension needed |
|---|---|---|
| Request responsiveness | Event loop blocked for the whole pipeline | Move processing off the request thread (worker process/queue). |
| Concurrency | Single synchronous pipeline | A bounded worker pool with per-dataset serialisation where required. |
| Observability | `print()` and ad-hoc logging | Structured logging, job progress, and error surfacing. |
| Configuration | Hard-coded paths, model name, providers, thresholds | A settings module with environment overrides. |
| Security | Plaintext passwords, self-asserted ownership, zip-slip | Token auth, password hashing, archive sanitisation, and per-dataset authorization. |
| Data lifecycle | No deletion, no retention | Retention/deletion policies for datasets, rows, and files. |

### 15.3 Explicitly out of scope for this audit

No Live Mode code, schema, configuration, dependency, or endpoint has been added. The only artefact produced by this audit is `docs/EXISTING_ARCHITECTURE.md`.

---

## 16. Potential Risks and Technical Considerations

### 16.1 Risks in the current implementation

| # | Risk | Severity | Detail |
|---|---|---|---|
| 1 | **Data loss from `init_db.py`** | High | The script deletes `database/db/faces.db` unconditionally. Any accidental execution destroys all customer, dataset, photo, cluster, and mapping data. It should be treated as a destructive utility and never run against a populated database. |
| 2 | **Silent write failures** | High | `insert_dataset` and `update_dataset_grid_path` swallow exceptions with `print()`. A dataset can be reported as successfully processed while its row is missing or its grid path is `NULL`. |
| 3 | **Cross-dataset data leakage** | High | `get_photo_clusters`, `get_cluster_images`, `get_cluster`, `update_person_name`, and `search_person` are not dataset-scoped. With more than one dataset, cluster IDs collide and results bleed across customers. |
| 4 | **Broken authorization** | High | `GET /customers/{customer_id}/datasets` has no auth; the other customer endpoints validate an identifier the caller supplies rather than an authenticated identity. |
| 5 | **Plaintext credentials** | High | Passwords are stored and compared in plaintext; the seeded admin is `admin`/`admin`. |
| 6 | **Zip-slip** | Medium | `extractall` without member-path validation allows archive members to escape the extraction directory. |
| 7 | **Event-loop starvation** | Medium | The entire pipeline runs inside the `async def` handler, so the server is unresponsive for the full processing duration and a slow client can hold a worker indefinitely. |
| 8 | **Orphaned datasets on failure** | Medium | The dataset row is created before processing. Any failure leaves a dataset with no clusters and no grid, and there is no retry or cleanup path. |
| 9 | **Schema drift** | Medium | `_ensure_schema()` encodes a different schema from the live database. Re-enabling it would corrupt the schema. |
| 10 | **Absolute paths in the database** | Medium | `photos.path` and `datasets.output_dir` are absolute and machine-specific; moving the deployment or the data directory breaks every reference. |
| 11 | **Unbounded result sets** | Medium | No pagination on dataset lists, cluster lists, or ZIP exports. |
| 12 | **Dead configuration** | Low | `FaceClusterer`'s constructor parameters are ignored; `metric="xyz"` is not a valid HDBSCAN metric. A future developer could reasonably but wrongly assume these are tunable. |
| 13 | **Dead scripts** | Low | `search_cluster.py` and `view_data.py` reference a non-existent `faces` table and would raise on execution. |
| 14 | **Logging inconsistency** | Low | Three modules call `logging.basicConfig` at import time (first one wins); `face_db.py` uses FastAPI's logger and `print()`; `api/main.py` has no logging at all. |
| 15 | **Model load per request** | Low | The InsightFace model is loaded eagerly for every dataset upload, adding fixed latency and memory pressure per request. |

### 16.2 Technical considerations for Live Mode

1. **The face-level data model is the foundational decision.** Everything else in Live Mode — incremental assignment, live search, re-clustering, per-face naming — depends on persisting individual face occurrences and their embeddings. Without that, a live stream can only ever produce cluster-level output.
2. **Clustering strategy must change from "fit" to "fit + assign."** HDBSCAN's batch fit is appropriate for a curated ZIP but unsuitable for a stream. A practical split is: batch HDBSCAN to establish initial clusters, then nearest-centroid assignment (with a threshold and an "unknown" path) for subsequent faces. The existing normalized centroids are directly usable as the reference vectors for that assignment.
3. **The existing 512-dimensional normalized embeddings are a good foundation.** They are L2-normalized, float32, and already persisted per cluster — exactly the representation needed for cosine-style comparison.
4. **Dataset scoping must be enforced everywhere before a second dataset exists.** The composite keys are already correct; the read methods are not. Fixing the read paths is a prerequisite, not an optional cleanup.
5. **Concurrency and durability are coupled.** Moving processing off the event loop without persisting job state would trade one failure mode (blocked server) for another (silently lost work). Both should be addressed together.
6. **The `mapping` table's semantics need to be preserved or explicitly redefined.** Today it means "this photo contains at least one face from this cluster." A face-level table should be the source of truth, with `mapping` either retained as a derived view or replaced.
7. **Authentication must be fixed before Live Mode exposes new data.** Live Mode will surface per-face identity information; the current self-asserted ownership model would extend that weakness to more sensitive data.
8. **Configuration should be centralised before the second mode.** The model name, providers, detection size, clustering thresholds, and the singleton-promotion threshold (`0.77`) are currently hard-coded in several places. Live Mode will need to vary them.
9. **The destructive `init_db.py` must be neutralised before any schema migration work begins.** Schema changes for Live Mode will need a real migration path; leaving a delete-the-database script in the tree is an unacceptable hazard at that point.
10. **Storage growth should be anticipated.** Persisting per-face embeddings (512 float32 = 2 KB each) changes the storage profile substantially from the current "one `.npy` per cluster" model. A dataset with many faces will produce many more files or much larger rows.

---

## Appendix A — Files inspected during this audit

**Application source (read in full):**

- `api/main.py`
- `database/face_db.py`
- `database/init_db.py`
- `database/search_cluster.py`
- `database/view_data.py`
- `face/detect_face.py`
- `face/cluster_faces.py`
- `pipeline/process_dataset.py`
- `pipeline/unzip.py`
- `pipeline/download.py`
- `pipeline/download_cluster.py`

**Configuration / documentation / tooling:**

- `requirements.txt`
- `project.md`
- `.vscode/launch.json`
- `.vscode/settings.json`
- `.github/instructions/Python.instructions.md`
- `.github/instructions/frontend.instructions.md`
- `.github/copilot-instructions.md` (empty)
- `.github/prompts/sample.prompt.md` (empty)

**Data / runtime artefacts inspected (read-only):**

- `database/db/faces.db` — schema, indexes, foreign keys, row counts (read-only URI connection)
- `input/41e87b1c-4900-4ca9-8390-b68e9ca275d7/` — uploaded ZIP + extracted images
- `output/41e87b1c-4900-4ca9-8390-b68e9ca275d7/` — `cluster_grid.jpg`, 14 `embeddings/cluster_*.npy`, `zips/`
- `C:\Users\DELL\.insightface\models\buffalo_l\` — cached ONNX model files

**Not inspected / inaccessible:**

- `rcording.mp4` (15.3 MB) — a binary recording; not relevant to the architecture and not analysed.
- The contents of the two ZIP files in `output/.../zips/` beyond their existence and location.
- The full binary contents of the extracted photographs beyond the single image used for the runtime probe.

## Appendix B — Verification commands used (all read-only)

| Purpose | Approach |
|---|---|
| Repository inventory | Scoped recursive file listing excluding `.git`, `.venv`, `__pycache__`, `node_modules`, and generated payload trees |
| Symbol / line-reference capture | `grep` for `^(@app\.\|def \|class \|async def )` and `^\s*(def \|class )` across all modules |
| Database schema | `sqlite3.connect("file:...?mode=ro", uri=True)` → `sqlite_master`, `PRAGMA table_info`, `PRAGMA index_list`, `PRAGMA index_info`, `PRAGMA foreign_key_list`, per-table `COUNT(*)` |
| Embedding dimension (persisted) | `numpy.load` on `output/.../embeddings/cluster_0.npy` → shape, dtype, L2 norm |
| Embedding dimension (live) | `FaceAnalysis(name="buffalo_l", providers=["CPUExecutionProvider"])`, `prepare(ctx_id=0, det_size=(640,640))`, `get(img)` on a real dataset JPEG → face count, embedding shape, raw norm, `det_score`, bbox |
| Change detection | `git --no-pager status --short` (before and after) |

**No destructive command was executed.** `database/init_db.py` was read but never run; no database was created, deleted, migrated, or reset.

---

*End of audit. This document describes the repository as it existed at audit time and contains no Live Mode implementation.*
