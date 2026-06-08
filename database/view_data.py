import sqlite3
from pathlib import Path

DB_PATH = Path(__file__).resolve().parent / "db" / "faces.db"
conn = sqlite3.connect(DB_PATH)

cursor = conn.cursor()

cursor.execute("SELECT * FROM faces")

rows = cursor.fetchall()

for row in rows:
    print(row)

conn.close()