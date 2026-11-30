"""SQLite storage: no ORM. Two things live here: corrections (the fund's
feedback on scoring, which should apply to future similar applicants) and a
cache of the last scoring run per applicant (so the UI doesn't have to
re-score on every page load)."""
import sqlite3
import json
from contextlib import contextmanager

_DB_PATH = None


def init_db(db_path):
    global _DB_PATH
    _DB_PATH = str(db_path)
    with get_conn() as conn:
        conn.executescript(
            """
            CREATE TABLE IF NOT EXISTS corrections (
                id INTEGER PRIMARY KEY AUTOINCREMENT,
                criterion_id TEXT NOT NULL,
                company TEXT NOT NULL,
                pattern TEXT NOT NULL,
                old_value TEXT,
                new_value TEXT NOT NULL,
                reason TEXT NOT NULL,
                created_at TEXT DEFAULT (datetime('now'))
            );

            CREATE TABLE IF NOT EXISTS score_cache (
                applicant_id TEXT PRIMARY KEY,
                result_json TEXT NOT NULL,
                updated_at TEXT DEFAULT (datetime('now'))
            );
            """
        )


@contextmanager
def get_conn():
    conn = sqlite3.connect(_DB_PATH)
    conn.row_factory = sqlite3.Row
    try:
        yield conn
        conn.commit()
    finally:
        conn.close()


def add_correction(criterion_id, company, pattern, old_value, new_value, reason):
    with get_conn() as conn:
        conn.execute(
            "INSERT INTO corrections (criterion_id, company, pattern, old_value, new_value, reason) "
            "VALUES (?, ?, ?, ?, ?, ?)",
            (criterion_id, company, pattern, old_value, new_value, reason),
        )


def list_corrections(criterion_id=None):
    with get_conn() as conn:
        if criterion_id:
            rows = conn.execute(
                "SELECT * FROM corrections WHERE criterion_id = ? ORDER BY id DESC",
                (criterion_id,),
            ).fetchall()
        else:
            rows = conn.execute("SELECT * FROM corrections ORDER BY id DESC").fetchall()
        return [dict(r) for r in rows]


def cache_result(applicant_id, result):
    with get_conn() as conn:
        conn.execute(
            "INSERT INTO score_cache (applicant_id, result_json, updated_at) "
            "VALUES (?, ?, datetime('now')) "
            "ON CONFLICT(applicant_id) DO UPDATE SET result_json=excluded.result_json, updated_at=datetime('now')",
            (applicant_id, json.dumps(result)),
        )


def get_cached_result(applicant_id):
    with get_conn() as conn:
        row = conn.execute(
            "SELECT result_json FROM score_cache WHERE applicant_id = ?", (applicant_id,)
        ).fetchone()
        return json.loads(row["result_json"]) if row else None
