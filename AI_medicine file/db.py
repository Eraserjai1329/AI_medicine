"""
db.py - thin database abstraction layer.

Two backends, same interface:
  * SQLite (Python's built-in `sqlite3`) - zero setup, used automatically
    when no DATABASE_URL is set. This is what `python3 app.py` / `main.py`
    / `demo.py` use when you just run them directly on your machine.
  * PostgreSQL (via `psycopg2`) - a real database *server*, used when
    DATABASE_URL is a postgres:// / postgresql:// URL. This is what the
    Docker Compose setup wires up (a dedicated `db` container).

The rest of the app (ai_matcher.py, init_db.py) only calls query_all(),
query_one(), and execute() below, so it doesn't need to know which
backend is active.
"""

import os
import sqlite3

DATABASE_URL = os.environ.get("DATABASE_URL", "").strip()
IS_POSTGRES = DATABASE_URL.startswith("postgres://") or DATABASE_URL.startswith("postgresql://")

if IS_POSTGRES:
    import psycopg2
    import psycopg2.extras


def get_connection():
    """Open a new connection. Callers are responsible for closing it."""
    if IS_POSTGRES:
        return psycopg2.connect(DATABASE_URL, cursor_factory=psycopg2.extras.RealDictCursor)
    db_path = os.environ.get("SQLITE_PATH", os.path.join(
        os.path.dirname(os.path.abspath(__file__)), "medfinder.db"
    ))
    conn = sqlite3.connect(db_path)
    conn.row_factory = sqlite3.Row
    conn.execute("PRAGMA foreign_keys = ON")
    return conn


def _adapt(sql):
    """SQLite uses '?' placeholders, psycopg2 uses '%s'."""
    return sql.replace("?", "%s") if IS_POSTGRES else sql


def query_all(conn, sql, params=()):
    cur = conn.cursor()
    cur.execute(_adapt(sql), params)
    rows = cur.fetchall()
    cur.close()
    return [dict(r) for r in rows]


def query_one(conn, sql, params=()):
    rows = query_all(conn, sql, params)
    return rows[0] if rows else None


def execute(conn, sql, params=()):
    cur = conn.cursor()
    cur.execute(_adapt(sql), params)
    cur.close()


def executemany(conn, sql, seq_of_params):
    cur = conn.cursor()
    cur.executemany(_adapt(sql), seq_of_params)
    cur.close()


def last_insert_id(conn, cur=None):
    if IS_POSTGRES:
        raise RuntimeError("Use 'RETURNING id' for Postgres inserts instead.")
    return conn.execute("SELECT last_insert_rowid()").fetchone()[0]


SCHEMA_STATEMENTS_SQLITE = [
    """CREATE TABLE IF NOT EXISTS medicines (
        id INTEGER PRIMARY KEY AUTOINCREMENT,
        name TEXT UNIQUE NOT NULL,
        generic_name TEXT NOT NULL,
        category TEXT,
        substitutes TEXT NOT NULL DEFAULT '[]'
    )""",
    """CREATE TABLE IF NOT EXISTS pharmacies (
        id INTEGER PRIMARY KEY AUTOINCREMENT,
        code TEXT UNIQUE,
        name TEXT NOT NULL,
        area TEXT,
        latitude REAL NOT NULL,
        longitude REAL NOT NULL
    )""",
    """CREATE TABLE IF NOT EXISTS inventory (
        id INTEGER PRIMARY KEY AUTOINCREMENT,
        pharmacy_id INTEGER NOT NULL REFERENCES pharmacies(id),
        medicine_id INTEGER NOT NULL REFERENCES medicines(id),
        stock INTEGER NOT NULL DEFAULT 0,
        price REAL NOT NULL DEFAULT 0,
        sales_last_14_days TEXT NOT NULL DEFAULT '[]'
    )""",
]

SCHEMA_STATEMENTS_POSTGRES = [
    """CREATE TABLE IF NOT EXISTS medicines (
        id SERIAL PRIMARY KEY,
        name TEXT UNIQUE NOT NULL,
        generic_name TEXT NOT NULL,
        category TEXT,
        substitutes TEXT NOT NULL DEFAULT '[]'
    )""",
    """CREATE TABLE IF NOT EXISTS pharmacies (
        id SERIAL PRIMARY KEY,
        code TEXT UNIQUE,
        name TEXT NOT NULL,
        area TEXT,
        latitude DOUBLE PRECISION NOT NULL,
        longitude DOUBLE PRECISION NOT NULL
    )""",
    """CREATE TABLE IF NOT EXISTS inventory (
        id SERIAL PRIMARY KEY,
        pharmacy_id INTEGER NOT NULL REFERENCES pharmacies(id),
        medicine_id INTEGER NOT NULL REFERENCES medicines(id),
        stock INTEGER NOT NULL DEFAULT 0,
        price DOUBLE PRECISION NOT NULL DEFAULT 0,
        sales_last_14_days TEXT NOT NULL DEFAULT '[]'
    )""",
]


def create_schema(conn):
    statements = SCHEMA_STATEMENTS_POSTGRES if IS_POSTGRES else SCHEMA_STATEMENTS_SQLITE
    for stmt in statements:
        execute(conn, stmt)
    conn.commit()
