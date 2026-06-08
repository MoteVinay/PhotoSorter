import sqlite3
from pathlib import Path

cluster_id = 12

DB_PATH = Path(__file__).resolve().parent / "db" / "faces.db"
conn = sqlite3.connect(DB_PATH)

cursor = conn.cursor()

cursor.execute("""
SELECT image_path
FROM faces
WHERE cluster_id = ?
""", (cluster_id,))

rows = cursor.fetchall()

for row in rows:
    print(row[0])

conn.close()