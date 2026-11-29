#!/usr/bin/env python3
import os, sqlite3

BASE_DIR = os.path.dirname(os.path.abspath(__file__))
DB_PATH = os.path.join(BASE_DIR, "library.db")
SCHEMA_FILE = os.path.join(BASE_DIR, "sql", "01_schema.sql")
SEED_FILE = os.path.join(BASE_DIR, "sql", "02_seed.sql")

def init_database(force_reset=False):
    if force_reset and os.path.exists(DB_PATH):
        os.remove(DB_PATH)
    if os.path.exists(DB_PATH):
        return
    conn = sqlite3.connect(DB_PATH)
    conn.execute("PRAGMA foreign_keys = ON")
    with open(SCHEMA_FILE, "r", encoding="utf-8") as f:
        conn.executescript(f.read())
    with open(SEED_FILE, "r", encoding="utf-8") as f:
        conn.executescript(f.read())
    conn.commit()
    conn.close()
    print(f"Created and seeded SQLite database: {DB_PATH}")

if __name__ == "__main__":
    init_database(force_reset=True)
