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


Current status and cautions
---------------------------

Based on the documented method behavior, the repository implements the
backend routes and processing stages above. This is not a live API check.
Database setup needs care: ``database/init_db.py`` deletes the existing
database file before recreating it when that file is present, so do not run
it when existing data must be preserved.
"""
