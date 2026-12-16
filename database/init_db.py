from pathlib import Path
import sqlite3


# -----------------------------------------------------------------------------
# CONFIG
# -----------------------------------------------------------------------------

BASE_DIR = Path(__file__).resolve().parent
DB_DIR = BASE_DIR / "db"
DB_PATH = DB_DIR / "faces.db"

DB_DIR.mkdir(parents=True, exist_ok=True)

# Uncomment during development if you want a fresh DB every run
if DB_PATH.exists():
    DB_PATH.unlink()


# -----------------------------------------------------------------------------
# CONNECT
# -----------------------------------------------------------------------------

conn = sqlite3.connect(DB_PATH)
cursor = conn.cursor()
cursor.execute("PRAGMA foreign_keys = ON;")


# -----------------------------------------------------------------------------
# PHOTOS TABLE
# -----------------------------------------------------------------------------

cursor.execute("""
CREATE TABLE IF NOT EXISTS photos (

    photo_id INTEGER PRIMARY KEY AUTOINCREMENT,

    path TEXT NOT NULL UNIQUE,

    created_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP
)
""")

# -----------------------------------------------------------------------------
# CLUSTERS TABLE
# -----------------------------------------------------------------------------

cursor.execute("""
CREATE TABLE IF NOT EXISTS clusters (

    dataset_uid TEXT NOT NULL,
    cluster_id INTEGER NOT NULL,

    rep_photo_id INTEGER NOT NULL,

    x1 INTEGER NOT NULL,
    y1 INTEGER NOT NULL,
    x2 INTEGER NOT NULL,
    y2 INTEGER NOT NULL,

    cluster_embedding_path TEXT,

    person_name TEXT,

    created_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP,
    PRIMARY KEY(dataset_uid, cluster_id),
    FOREIGN KEY(dataset_uid) REFERENCES datasets(uid) ON DELETE CASCADE,
    FOREIGN KEY (rep_photo_id)
        REFERENCES photos(photo_id)
        ON DELETE CASCADE
)
""")


# -----------------------------------------------------------------------------
# CLUSTER <-> PHOTO MAPPING
# -----------------------------------------------------------------------------
#
# Which photos contain a given identity
#
# -----------------------------------------------------------------------------

cursor.execute("""
CREATE TABLE IF NOT EXISTS mapping (

    dataset_uid TEXT NOT NULL,
    cluster_id INTEGER NOT NULL,

    photo_id INTEGER NOT NULL,

    PRIMARY KEY (
        dataset_uid,
        cluster_id,
        photo_id
    ),
    FOREIGN KEY(dataset_uid) REFERENCES datasets(uid) ON DELETE CASCADE,
    FOREIGN KEY(dataset_uid, cluster_id) REFERENCES clusters(dataset_uid, cluster_id) ON DELETE CASCADE,
    FOREIGN KEY(photo_id) REFERENCES photos(photo_id) ON DELETE CASCADE
)
""")

# -----------------------------------------------------------------------------
# users TABLE
# -----------------------------------------------------------------------------
cursor.execute("""
CREATE TABLE IF NOT EXISTS users (
    user_id INTEGER PRIMARY KEY AUTOINCREMENT,
    username TEXT NOT NULL UNIQUE,
    password TEXT,
    role TEXT NOT NULL CHECK(role IN ('admin', 'customer')),
    created_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP
)
""")

cursor.execute("""
CREATE TABLE IF NOT EXISTS datasets (
    uid TEXT NOT NULL UNIQUE,
    db_name TEXT default 'Default NAME',
    customer_id INTEGER NOT NULL,
    output_dir TEXT NOT NULL,
    input_dir TEXT NOT NULL,
    hero_image_path TEXT default '',
    faces INTEGER,
    images INTEGER,
    created_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP,
    PRIMARY KEY(uid),
    FOREIGN KEY (customer_id) REFERENCES users(user_id) ON DELETE CASCADE
)
""")


# -----------------------------------------------------------------------------
# INDEXES
# -----------------------------------------------------------------------------

cursor.execute("""
CREATE INDEX IF NOT EXISTS idx_mapping_cluster_id
ON mapping(cluster_id)
""")

cursor.execute("""
CREATE INDEX IF NOT EXISTS idx_mapping_photo_id
ON mapping(photo_id)
""")

cursor.execute("""
CREATE INDEX IF NOT EXISTS idx_photos_path
ON photos(path)
""")

cursor.execute("""
CREATE INDEX IF NOT EXISTS idx_datasets_customer_id
ON datasets(customer_id)
""")


# -----------------------------------------------------------------------------
# COMMIT
# -----------------------------------------------------------------------------

conn.commit()

cursor.execute("""
INSERT OR IGNORE INTO users(username, password, role)
VALUES(?, ?, ?)
""", (
    "admin",
    "admin",
    "admin"
))

conn.commit()

conn.close()


print(f"""
Database initialized successfully.

Database:
{DB_PATH}

Tables:
- photos
- clusters
- mapping
- users
- datasets
""")