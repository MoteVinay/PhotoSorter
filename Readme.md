# Photo Sorter

Photo Sorter is a local web application for uploading photo datasets, processing and grouping detected faces, and browsing images. It consists of a React/Vite frontend and a FastAPI backend.

## Requirements

- Python and pip
- Node.js and npm

## clone the reposiory

```powershell
git clone https://github.com/MoteVinay/PhotoSorter.git
cd PhotoSorter
```

## Setup

Run the following PowerShell commands from the repository root to create a Python environment and install the backend dependencies:

```powershell
python -m venv .venv
.\.venv\Scripts\Activate.ps1
python -m pip install --upgrade pip
pip install -r requirements.txt
```

### Initialize the database

The application uses `database/db/faces.db`. If this file is missing, initialize it from the repository root:

```powershell
python database/init_db.py
```

**Warning:** The initializer deletes and recreates the database if the file already exists. Skip this step when `faces.db` exists, unless you intend to reset it and have backed up any data you want to keep.

## Run the application

Start the backend from the repository root:

```powershell
python -m uvicorn api.main2:app --reload --host 127.0.0.1 --port 8000
```

In a second terminal, install the frontend dependencies and start the development server:

```powershell
cd frontend
npm ci
npm run dev
```

Open the Vite URL shown in the terminal (normally `http://localhost:5173`). The FastAPI documentation is available at `http://127.0.0.1:8000/docs`.

The Vite `/api` proxy uses `BACKEND_URL` from `frontend/.env`, which defaults to `http://localhost:8000/`. Update it if the backend address or port changes. Datasets can be submitted as ZIP files or as local directory paths accessible to the backend.

## Data locations

- Uploaded/source data: `input/`
- Processed data: `output/`
- Database: `database/db/faces.db`
