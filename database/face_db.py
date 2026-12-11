# file: face_db.py

import sqlite3
from pathlib import Path
from typing import Optional

from fastapi import logger


class FaceDB:

    def __init__(
        self,
        db_path: Optional[str] = None
    ):
        """Use the supplied database file or the repository's default faces database."""
        if db_path:
            self.db_path = str(Path(db_path).resolve())
        else:
            root_dir = Path(__file__).resolve().parents[1]
            self.db_path = str(root_dir / "database" / "db" / "faces.db")
        # self._ensure_schema()

    # -------------------------------------------------------------------------
    # CONNECTION
    # -------------------------------------------------------------------------

    def connect(self):
        """Open a SQLite connection with row mappings, foreign keys, and WAL enabled."""
        conn = sqlite3.connect(self.db_path, timeout=30, check_same_thread=False)
        conn.row_factory = sqlite3.Row

        conn.execute(
            "PRAGMA foreign_keys = ON;"
        )
        conn.execute(
            "PRAGMA journal_mode = WAL;"
        )

        return conn

    def _ensure_schema(self):
        """Create missing photo, cluster, mapping, user, and dataset tables and seed the admin account."""
        conn = self.connect()
        cursor = conn.cursor()

        cursor.execute("""
        CREATE TABLE IF NOT EXISTS photos (
            photo_id INTEGER PRIMARY KEY AUTOINCREMENT,
            path TEXT NOT NULL UNIQUE,
            created_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP
        )
        """)

        cursor.execute("""
        CREATE TABLE IF NOT EXISTS clusters (
            cluster_id INTEGER PRIMARY KEY,
            rep_photo_id INTEGER NOT NULL,
            x1 INTEGER NOT NULL,
            y1 INTEGER NOT NULL,
            x2 INTEGER NOT NULL,
            y2 INTEGER NOT NULL,
            cluster_embedding_path TEXT,
            person_name TEXT,
            created_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP,
            FOREIGN KEY (rep_photo_id) REFERENCES photos(photo_id) ON DELETE CASCADE
        )
        """)

        cursor.execute("""
        CREATE TABLE IF NOT EXISTS mapping (
            cluster_id INTEGER NOT NULL,
            photo_id INTEGER NOT NULL,
            PRIMARY KEY (cluster_id, photo_id),
            FOREIGN KEY (cluster_id) REFERENCES clusters(cluster_id) ON DELETE CASCADE,
            FOREIGN KEY (photo_id) REFERENCES photos(photo_id) ON DELETE CASCADE
        )
        """)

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
            uid TEXT PRIMARY KEY,
            customer_id INTEGER NOT NULL,
            output_dir TEXT NOT NULL,
            cluster_grid_path TEXT,
            created_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP,
            FOREIGN KEY (customer_id) REFERENCES users(user_id) ON DELETE CASCADE
        )
        """)

        cursor.execute("""
        CREATE TABLE IF NOT EXISTS dataset_clusters (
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
            FOREIGN KEY(rep_photo_id) REFERENCES photos(photo_id) ON DELETE CASCADE
        )
        """)

        cursor.execute("""
        CREATE TABLE IF NOT EXISTS dataset_mapping (
            dataset_uid TEXT NOT NULL,
            cluster_id INTEGER NOT NULL,
            photo_id INTEGER NOT NULL,
            PRIMARY KEY(dataset_uid, cluster_id, photo_id),
            FOREIGN KEY(dataset_uid) REFERENCES datasets(uid) ON DELETE CASCADE,
            FOREIGN KEY(dataset_uid, cluster_id) REFERENCES dataset_clusters(dataset_uid, cluster_id) ON DELETE CASCADE,
            FOREIGN KEY(photo_id) REFERENCES photos(photo_id) ON DELETE CASCADE
        )
        """)

        cursor.execute("""
        CREATE INDEX IF NOT EXISTS idx_datasets_customer_id
        ON datasets(customer_id)
        """)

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

    # -------------------------------------------------------------------------
    # PHOTOS
    # -------------------------------------------------------------------------

    def insert_photo(
        self,
        photo_path: str
    ) -> int:
        """Insert a photo using its resolved path and return the generated photo ID.

        Raises:
            sqlite3.IntegrityError: If the resolved path is already registered.
        """

        normalized_path = str(Path(photo_path).resolve())

        conn = self.connect()

        cursor = conn.cursor()

        cursor.execute("""
        INSERT INTO photos(path)
        VALUES(?)
        """, (normalized_path,))

        conn.commit()

        cursor.execute("""
        SELECT photo_id
        FROM photos
        WHERE path = ?
        """, (normalized_path,))

        photo_id = cursor.fetchone()[0]

        conn.close()

        return photo_id

    # -------------------------------------------------------------------------

    def get_photo(
        self,
        photo_id: int
    ):
        """Fetch the SQLite row for a photo ID, or return None if it is absent."""
        conn = self.connect()

        cursor = conn.cursor()

        cursor.execute("""
        SELECT *
        FROM photos
        WHERE photo_id = ?
        """, (photo_id,))

        result = cursor.fetchone()

        conn.close()

        return result

    # -------------------------------------------------------------------------

    def get_all_photos(self):
        """Return all photo rows from the database."""

        conn = self.connect()

        cursor = conn.cursor()

        cursor.execute("""
        SELECT *
        FROM photos
        """)

        results = cursor.fetchall()

        conn.close()

        return results

    # -------------------------------------------------------------------------
    # CLUSTERS
    # -------------------------------------------------------------------------

    def insert_cluster(
        self,
        dataset_uid: str,
        cluster_id: int,
        rep_photo_id: int,
        x1: int,
        y1: int,
        x2: int,
        y2: int,
        cluster_embedding_path: str,
    ):
        """Insert a dataset cluster with its representative photo, face bounds, and embedding path."""
        print("+"*30)
        print(f"Inserting cluster {cluster_id} into dataset {dataset_uid} with rep_photo_id {rep_photo_id}")
        print("+"*30)
        conn = self.connect()
        cursor = conn.cursor()
        cursor.execute("""
        INSERT INTO clusters(

            dataset_uid,
            cluster_id,
            rep_photo_id,
            x1,
            y1,
            x2,
            y2,
            cluster_embedding_path
        )
        VALUES(
            ?, ?, ?, ?, ?, ?, ?, ?
        )
        """,
        (
            dataset_uid,
            cluster_id,
            rep_photo_id,
            x1,
            y1,
            x2,
            y2,
            cluster_embedding_path
        ))

        conn.commit()
        print(f"Inserted cluster {cluster_id} into dataset {dataset_uid} with rep_photo_id {rep_photo_id}"  )
        conn.close()

    # -------------------------------------------------------------------------

    def get_cluster(
        self,
        cluster_id: int
    ):
        """Fetch the cluster row matching an ID, or return None when no row matches."""

        conn = self.connect()

        cursor = conn.cursor()

        cursor.execute("""
        SELECT *
        FROM clusters
        WHERE cluster_id = ?
        """, (cluster_id,))

        result = cursor.fetchone()

        conn.close()

        return result

    # -------------------------------------------------------------------------

    def get_all_clusters(self):
        """Return all cluster rows ordered by cluster ID."""

        conn = self.connect()

        cursor = conn.cursor()

        cursor.execute("""
        SELECT *
        FROM clusters
        ORDER BY cluster_id
        """)

        results = cursor.fetchall()

        conn.close()

        return results

    # -------------------------------------------------------------------------

    def update_person_name(
        self,
        cluster_id: int,
        person_name: str
    ):
        """Set the person name for every cluster row matching the cluster ID."""

        conn = self.connect()

        cursor = conn.cursor()

        cursor.execute("""
        UPDATE clusters
        SET person_name = ?
        WHERE cluster_id = ?
        """,
        (
            person_name,
            cluster_id
        ))

        conn.commit()

        conn.close()

    # -------------------------------------------------------------------------
    # MAPPING
    # -------------------------------------------------------------------------

    def insert_mapping(
        self,
        dataset_uid: str,
        cluster_id: int,
        photo_id: int
    ):
        """Insert one association between a dataset cluster and a photo."""

        conn = self.connect()

        cursor = conn.cursor()

        cursor.execute("""
        INSERT INTO mapping(
            dataset_uid,
            cluster_id,
            photo_id
        )
        VALUES(
            ?, ?, ?
        )
        """,
        (
            dataset_uid,
            cluster_id,
            photo_id
        ))

        conn.commit()

        conn.close()

    # -------------------------------------------------------------------------

    def insert_many_mappings(
        self,
        cluster_id: int,
        photo_ids: list[int]
    ):
        """Insert multiple legacy cluster-to-photo associations, ignoring duplicate pairs."""

        conn = self.connect()

        cursor = conn.cursor()

        rows = [
            (cluster_id, photo_id)
            for photo_id in photo_ids
        ]

        cursor.executemany("""
        INSERT OR IGNORE INTO mapping(
            cluster_id,
            photo_id
        )
        VALUES(
            ?, ?
        )
        """, rows)

        conn.commit()

        conn.close()

    # -------------------------------------------------------------------------

    def create_user(
        self,
        username: str,
        password: str,
        role: str = "customer"
    ) -> int:
        """Insert a user if its username is new and return that username's user ID."""
        conn = self.connect()
        cursor = conn.cursor()

        cursor.execute("""
        INSERT OR IGNORE INTO users(
            username,
            password,
            role
        )
        VALUES(
            ?, ?, ?
        )
        """, (
            username,
            password,
            role
        ))

        conn.commit()

        cursor.execute("""
        SELECT user_id
        FROM users
        WHERE username = ?
        """, (username,))

        row = cursor.fetchone()
        user_id = row[0] if row else None

        conn.close()

        return user_id

    # -------------------------------------------------------------------------

    def get_user_by_username(self, username: str):
        """Return a user's database fields as a dictionary, or None if not found."""
        conn = self.connect()
        cursor = conn.cursor()

        cursor.execute("""
        SELECT *
        FROM users
        WHERE username = ?
        """, (username,))

        row = cursor.fetchone()
        conn.close()

        return dict(row) if row else None

    # -------------------------------------------------------------------------

    def validate_user(self, username: str, password: str):
        """Return the matching user record when its stored password matches, otherwise None."""
        user = self.get_user_by_username(username)
        if not user:
            return None

        if user["password"] != password:
            return None

        return user

    # -------------------------------------------------------------------------

    def insert_dataset(
        self,
        uid: str,
        customer_id: int,
        output_dir: str,
        cluster_grid_path: str,
        db_name: str 
    ):
        """Insert dataset metadata; database errors are printed and suppressed."""
        try:
            conn = self.connect()
            cursor = conn.cursor()

            cursor.execute("""
            INSERT INTO datasets(
                uid,
                db_name,
                customer_id,
                output_dir,
                cluster_grid_path
            )
            VALUES(
                ?, ?, ?, ?, ?
            )
            """, (
                uid,
                db_name,
                customer_id,
                output_dir,
                cluster_grid_path
            ))

            conn.commit()
            conn.close()
        except Exception as e:
            print(f"Error inserting dataset: {e}")
    # -------------------------------------------------------------------------

    def update_dataset_grid_path(
        self,   
        uid: str,
        cluster_grid_path: Optional[str] = None,
    ):
        """Update a dataset's grid-image path when a nonempty path is provided."""
        try:
            conn = self.connect()
            cursor = conn.cursor()

            if cluster_grid_path:
                cursor.execute("""
                UPDATE datasets
                SET cluster_grid_path = ?
                WHERE uid = ?
                """, (
                    cluster_grid_path,
                    uid
                ))
            conn.commit()
            conn.close()    
        except Exception as e:
            print(f"Error updating dataset grid path: {e}")

    def get_dataset(self, uid: str):
        """Return a dataset row as a dictionary, or None when its UID is unknown."""
        conn = self.connect()
        cursor = conn.cursor()

        cursor.execute("""
        SELECT *
        FROM datasets
        WHERE uid = ?
        """, (uid,))

        row = cursor.fetchone()
        conn.close()

        return dict(row) if row else None

    # -------------------------------------------------------------------------

    def get_customer_datasets(self, customer_id: int):
        """Return a customer's dataset records ordered from newest to oldest."""
        conn = self.connect()
        cursor = conn.cursor()

        cursor.execute("""
        SELECT *
        FROM datasets
        WHERE customer_id = ?
        ORDER BY created_at DESC
        """, (customer_id,))

        rows = cursor.fetchall()
        conn.close()

        return [dict(row) for row in rows]

    # -------------------------------------------------------------------------

    def get_customers(self):
        """Return customer IDs, usernames, and creation times ordered by username."""
        conn = self.connect()
        cursor = conn.cursor()

        cursor.execute("""
        SELECT user_id, username, created_at
        FROM users
        WHERE role = 'customer'
        ORDER BY username
        """)

        rows = cursor.fetchall()
        conn.close()

        return [dict(row) for row in rows]

    # # -------------------------------------------------------------------------

    # def insert_dataset_cluster(
    #     self,
    #     dataset_uid: str,
    #     cluster_id: int,
    #     rep_photo_id: int,
    #     x1: int,
    #     y1: int,
    #     x2: int,
    #     y2: int,
    #     cluster_embedding_path: str,
    #     person_name: Optional[str] = None
    # ):
    #     conn = self.connect()
    #     cursor = conn.cursor()

    #     cursor.execute("""
    #     INSERT OR REPLACE INTO dataset_clusters(
    #         dataset_uid,
    #         cluster_id,
    #         rep_photo_id,
    #         x1,
    #         y1,
    #         x2,
    #         y2,
    #         person_name,
    #         cluster_embedding_path
            
    #     )
    #     VALUES(
    #         ?, ?, ?, ?, ?, ?, ?, ?, ?
    #     )
    #     """, (
    #         dataset_uid,
    #         cluster_id,
    #         rep_photo_id,
    #         x1,
    #         y1,
    #         x2,
    #         y2,
    #         person_name,
    #         cluster_embedding_path
    #     ))

    #     print(f"Inserted cluster {cluster_id} into dataset {dataset_uid} with rep_photo_id {rep_photo_id}")
    #     conn.commit()
    #     conn.close()

    # -------------------------------------------------------------------------

    # def insert_dataset_mapping(
    #     self,
    #     dataset_uid: str,
    #     cluster_id: int,
    #     photo_id: int
    # ):
    #     conn = self.connect()
    #     cursor = conn.cursor()

    #     cursor.execute("""
    #     INSERT OR IGNORE INTO dataset_mapping(
    #         dataset_uid,
    #         cluster_id,
    #         photo_id
    #     )
    #     VALUES(
    #         ?, ?, ?
    #     )
    #     """, (
    #         dataset_uid,
    #         cluster_id,
    #         photo_id
    #     ))

    #     conn.commit()
    #     conn.close()

    # -------------------------------------------------------------------------

    def get_dataset_clusters(self, dataset_uid: str):
        """Return cluster IDs and person names associated with the requested dataset."""
        conn = self.connect()
        cursor = conn.cursor()

        cursor.execute("""
        SELECT cluster_id, person_name
        FROM clusters
        WHERE dataset_uid = ?
        ORDER BY cluster_id
        """, (dataset_uid,))

        rows = cursor.fetchall()
        conn.close()

        return [dict(row) for row in rows]

    # -------------------------------------------------------------------------

    def get_dataset_cluster_images(
        self,
        dataset_uid: str,
        cluster_id: int
    ):
        """Return image-path dictionaries for photos mapped to a cluster in one dataset."""
        conn = self.connect()
        cursor = conn.cursor()
        print(f"Fetching images for dataset_uid={dataset_uid}, cluster_id={cluster_id}")     
        cursor.execute("""
        SELECT p.path
        FROM mapping m
        JOIN photos p
            ON p.photo_id = m.photo_id
        WHERE m.dataset_uid = ?
          AND m.cluster_id = ?
        ORDER BY p.photo_id
        """, (dataset_uid, cluster_id))

        rows = cursor.fetchall()
        conn.close()
        print(f"Found {len(rows)} images for dataset_uid={dataset_uid}, cluster_id={cluster_id}")
        return [
            {
                "image_path": r[0],
            }
            for r in rows
        ]

    # -------------------------------------------------------------------------

    # def get_cluster_photos(
    #     self,
    #     cluster_id: int
    # ):
    #     """
    #     Returns all photos containing a person.
    #     """

    #     conn = self.connect()

    #     cursor = conn.cursor()

    #     cursor.execute("""
    #     SELECT
    #         p.photo_id,
    #         p.path
    #     FROM photos p
    #     INNER JOIN mapping m
    #         ON p.photo_id = m.photo_id
    #     WHERE m.cluster_id = ?
    #     ORDER BY p.photo_id
    #     """,
    #     (cluster_id,))

    #     results = cursor.fetchall()

    #     conn.close()

    #     return results

    # -------------------------------------------------------------------------

    def get_photo_clusters(
        self,
        photo_id: int
    ):
        """
        Return cluster IDs and person names associated with the specified photo.
        """

        conn = self.connect()

        cursor = conn.cursor()

        cursor.execute("""
        SELECT
            c.cluster_id,
            c.person_name
        FROM clusters c
        INNER JOIN mapping m
            ON c.cluster_id = m.cluster_id
        WHERE m.photo_id = ?
        ORDER BY c.cluster_id
        """,
        (photo_id,))

        results = cursor.fetchall()

        conn.close()

        return results

    # -------------------------------------------------------------------------
    # SEARCH
    # -------------------------------------------------------------------------

    def search_person(
        self,
        person_name: str
    ):
        """Return cluster rows whose person name contains the supplied search text."""

        conn = self.connect()

        cursor = conn.cursor()

        cursor.execute("""
        SELECT *
        FROM clusters
        WHERE person_name LIKE ?
        """,
        (
            f"%{person_name}%",
        ))

        results = cursor.fetchall()

        conn.close()

        return results
    
    def get_cluster_images(self, cluster_id: int):
        """
        Return image-path dictionaries for photos mapped to the specified cluster ID.
        """

        conn = self.connect()
        cursor = conn.cursor()

        cursor.execute("""
            SELECT
                p.path
            FROM mapping m
            JOIN photos p
                ON p.photo_id = m.photo_id
            JOIN clusters c
                ON c.cluster_id = m.cluster_id
            WHERE m.cluster_id = ?
        """, (cluster_id,))

        rows = cursor.fetchall()
        print("+"*30)
        print(rows)
        print("+"*30)
        conn.close()

        return [
            {
                "image_path": r[0],
            }
            for r in rows
        ]