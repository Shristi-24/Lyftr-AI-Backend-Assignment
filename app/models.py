import sqlite3
from urllib.parse import urlparse

SCHEMA_SQL = """
CREATE TABLE IF NOT EXISTS messages (
  message_id TEXT PRIMARY KEY,
  from_msisdn TEXT NOT NULL,
  to_msisdn TEXT NOT NULL,
  ts TEXT NOT NULL,
  text TEXT,
  created_at TEXT NOT NULL
);
"""

def sqlite_path_from_database_url(database_url: str) -> str:
    # expects: sqlite:////data/app.db
    parsed = urlparse(database_url)
    if parsed.scheme != "sqlite":
        raise ValueError("DATABASE_URL must be sqlite:///...")
    # urlparse puts path as "/data/app.db"
    return parsed.path

def get_conn(database_url: str) -> sqlite3.Connection:
    path = sqlite_path_from_database_url(database_url)
    conn = sqlite3.connect(path, check_same_thread=False)
    conn.row_factory = sqlite3.Row
    return conn

def init_db(conn: sqlite3.Connection) -> None:
    conn.execute("PRAGMA journal_mode=WAL;")
    conn.execute("PRAGMA foreign_keys=ON;")
    conn.executescript(SCHEMA_SQL)
    conn.commit()

def ping_db(conn: sqlite3.Connection) -> bool:
    try:
        conn.execute("SELECT 1;").fetchone()
        return True
    except Exception:
        return False
