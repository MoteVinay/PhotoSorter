"""
Photo App API
=============

This module exposes the FastAPI backend for customer accounts and photo
datasets. The source and method docstrings describe an implemented workflow
for uploading a ZIP of photos, detecting and clustering faces, and browsing
or downloading the resulting dataset artifacts. This overview is based on
the current source.

Implemented API features
------------------------

* Admins can create customer accounts and submit a customer's ZIP dataset
  for processing.
* Users can log in. Customers can list their datasets, inspect dataset
  clusters, and download the representative-face grid or a cluster ZIP.
* Dataset detail, cluster, and download routes verify that the requested
  dataset belongs to the customer ID supplied with the request.

Dataset processing
------------------

The processing pipeline extracts the uploaded archive, registers supported
images (JPG, JPEG, PNG, and WEBP), detects faces and embeddings with
InsightFace, clusters embeddings with HDBSCAN, stores cluster metadata and
photo mappings in SQLite, and creates a grid of representative faces.
Cluster embeddings and grid images are written beneath the dataset's output
directory; cluster ZIP files are generated when requested.

Repository layout
-----------------

* ``api/main.py``: FastAPI app, account and dataset routes.
* ``database/face_db.py``: SQLite access used by the API and pipeline.
  ``database/init_db.py`` initializes a database; the search and view
  scripts are ad-hoc database utilities. ``database/db/faces.db`` is the
  local database file, and ``database/images/`` is also present.
* ``face/detect_face.py``: face detection and embedding extraction.
  ``face/cluster_faces.py``: embedding clustering and representative
  selection.
* ``pipeline/process_dataset.py``: end-to-end dataset processing.
  ``pipeline/unzip.py`` extracts archives; ``pipeline/download.py`` exports
  cluster images; ``pipeline/download_cluster.py`` is a small example caller.
* ``input/<dataset_uid>/``: uploaded ZIP and extracted dataset files.
* ``output/<dataset_uid>/``: generated cluster grid, per-cluster embeddings,
  and requested cluster ZIP archives.
* ``embeddings/``: present at the project root; the current pipeline writes
  generated embeddings under ``output/<dataset_uid>/embeddings/`` instead.
* ``frontend/``: present but currently has no tracked frontend source files.
* ``requirements.txt``: Python runtime dependencies. ``.github/`` contains
  project instructions and prompts; ``.vscode/`` contains editor settings.
  ``.venv/`` is the local Python virtual environment.

Current status and cautions
---------------------------

Based on the documented method behavior, the repository implements the
backend routes and processing stages above. This is not a live API check.
Database setup needs care: ``database/init_db.py`` deletes the existing
database file before recreating it when that file is present, so do not run
it when existing data must be preserved.
"""
