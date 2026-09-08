"""Database module supporting SQLite and PostgreSQL."""

import os
import sqlite3
from pathlib import Path
from typing import Dict, List, Optional

# Check if PostgreSQL URL is configured
DATABASE_URL = os.getenv("DATABASE_URL", "")

if DATABASE_URL and DATABASE_URL.startswith("postgresql"):
    import psycopg2
    import psycopg2.extras

    def _get_conn():
        """Get PostgreSQL connection."""
        conn = psycopg2.connect(DATABASE_URL)
        conn.autocommit = False
        return conn

    def _execute_query(conn, query: str, params=None, fetch: bool = False):
        """Execute a query with PostgreSQL."""
        with conn.cursor(cursor_factory=psycopg2.extras.RealDictCursor) as cur:
            if params:
                cur.execute(query, params)
            else:
                cur.execute(query)
            if fetch:
                return cur.fetchall()
            return cur

else:
    # SQLite fallback
    DB_PATH = Path(__file__).parent.parent.parent / "data" / "jobs.db"

    def _get_conn() -> sqlite3.Connection:  # type: ignore[misc]
        """Get SQLite connection."""
        DB_PATH.parent.mkdir(exist_ok=True)
        conn = sqlite3.connect(str(DB_PATH))
        conn.row_factory = sqlite3.Row
        return conn

    def _execute_query(conn, query: str, params=None, fetch: bool = False):
        """Execute a query with SQLite."""
        if params:
            cur = conn.execute(query, params)
        else:
            cur = conn.execute(query)
        if fetch:
            return cur.fetchall()
        return cur


def init_db():
    """Initialize database tables."""
    conn = _get_conn()
    try:
        if DATABASE_URL and DATABASE_URL.startswith("postgresql"):
            with conn.cursor() as cur:
                cur.execute("""
                    CREATE TABLE IF NOT EXISTS jobs (
                        id SERIAL PRIMARY KEY,
                        title TEXT NOT NULL,
                        company TEXT NOT NULL,
                        location TEXT,
                        url TEXT UNIQUE,
                        source TEXT,
                        description TEXT,
                        salary TEXT,
                        remote BOOLEAN DEFAULT TRUE,
                        tags TEXT,
                        match_score REAL DEFAULT 0,
                        applied BOOLEAN DEFAULT FALSE,
                        applied_at TIMESTAMP,
                        resume_path TEXT,
                        cover_letter_path TEXT,
                        resume_file_id TEXT,
                        cover_letter_file_id TEXT,
                        created_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP,
                        updated_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP
                    );

                    CREATE TABLE IF NOT EXISTS applications (
                        id SERIAL PRIMARY KEY,
                        job_id INTEGER,
                        status TEXT DEFAULT 'pending',
                        applied_at TIMESTAMP,
                        notes TEXT,
                        error_message TEXT,
                        FOREIGN KEY (job_id) REFERENCES jobs(id)
                    );

                    CREATE INDEX IF NOT EXISTS idx_jobs_url ON jobs(url);
                    CREATE INDEX IF NOT EXISTS idx_jobs_company ON jobs(company);
                    CREATE INDEX IF NOT EXISTS idx_jobs_applied ON jobs(applied);
                """)
        else:
            conn.executescript("""
                CREATE TABLE IF NOT EXISTS jobs (
                    id INTEGER PRIMARY KEY AUTOINCREMENT,
                    title TEXT NOT NULL,
                    company TEXT NOT NULL,
                    location TEXT,
                    url TEXT UNIQUE,
                    source TEXT,
                    description TEXT,
                    salary TEXT,
                    remote BOOLEAN,
                    tags TEXT,
                    match_score REAL DEFAULT 0,
                    applied BOOLEAN DEFAULT FALSE,
                    applied_at TIMESTAMP,
                    resume_path TEXT,
                    cover_letter_path TEXT,
                    resume_file_id TEXT,
                    cover_letter_file_id TEXT,
                    created_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP,
                    updated_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP
                );

                CREATE TABLE IF NOT EXISTS applications (
                    id INTEGER PRIMARY KEY AUTOINCREMENT,
                    job_id INTEGER,
                    status TEXT DEFAULT 'pending',
                    applied_at TIMESTAMP,
                    notes TEXT,
                    error_message TEXT,
                    FOREIGN KEY (job_id) REFERENCES jobs(id)
                );

                CREATE INDEX IF NOT EXISTS idx_jobs_url ON jobs(url);
                CREATE INDEX IF NOT EXISTS idx_jobs_company ON jobs(company);
                CREATE INDEX IF NOT EXISTS idx_jobs_applied ON jobs(applied);
            """)
        conn.commit()
    finally:
        conn.close()


def save_job(job: Dict) -> Optional[int]:
    """Save a job to the database."""
    conn = _get_conn()
    try:
        if DATABASE_URL and DATABASE_URL.startswith("postgresql"):
            with conn.cursor() as cur:
                cur.execute(
                    """INSERT INTO jobs
                       (title, company, location, url, source, description, salary, remote, tags, match_score)
                       VALUES (%s, %s, %s, %s, %s, %s, %s, %s, %s, %s)
                       ON CONFLICT (url) DO NOTHING
                       RETURNING id""",
                    (
                        job.get("title", ""),
                        job.get("company", ""),
                        job.get("location", ""),
                        job.get("url", ""),
                        job.get("source", ""),
                        job.get("description", ""),
                        job.get("salary", ""),
                        job.get("remote", True),
                        ",".join(job.get("tags", [])) if isinstance(job.get("tags"), list) else job.get("tags", ""),
                        job.get("match_score", 0),
                    ),
                )
                result = cur.fetchone()
                conn.commit()
                return result["id"] if result else None
        else:
            cursor = conn.execute(
                """INSERT OR IGNORE INTO jobs
                   (title, company, location, url, source, description, salary, remote, tags, match_score)
                   VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?)""",
                (
                    job.get("title", ""),
                    job.get("company", ""),
                    job.get("location", ""),
                    job.get("url", ""),
                    job.get("source", ""),
                    job.get("description", ""),
                    job.get("salary", ""),
                    job.get("remote", True),
                    ",".join(job.get("tags", [])) if isinstance(job.get("tags"), list) else job.get("tags", ""),
                    job.get("match_score", 0),
                ),
            )
            conn.commit()
            return cursor.lastrowid  # type: ignore[no-any-return]
    except Exception:
        conn.rollback()
        return None
    finally:
        conn.close()


def mark_applied(job_id: int, resume_path: str = "", cover_letter_path: str = ""):
    """Mark a job as applied."""
    conn = _get_conn()
    try:
        if DATABASE_URL and DATABASE_URL.startswith("postgresql"):
            with conn.cursor() as cur:
                cur.execute(
                    """UPDATE jobs SET applied = TRUE, applied_at = CURRENT_TIMESTAMP,
                       resume_path = %s, cover_letter_path = %s
                       WHERE id = %s""",
                    (resume_path, cover_letter_path, job_id),
                )
        else:
            conn.execute(
                """UPDATE jobs SET applied = TRUE, applied_at = CURRENT_TIMESTAMP,
                   resume_path = ?, cover_letter_path = ?
                   WHERE id = ?""",
                (resume_path, cover_letter_path, job_id),
            )
        conn.commit()
    finally:
        conn.close()


def get_applied_urls() -> set:
    """Get all applied job URLs."""
    conn = _get_conn()
    try:
        if DATABASE_URL and DATABASE_URL.startswith("postgresql"):
            with conn.cursor() as cur:
                cur.execute("SELECT url FROM jobs WHERE applied = TRUE")
                rows = cur.fetchall()
        else:
            rows = conn.execute("SELECT url FROM jobs WHERE applied = TRUE").fetchall()
        return {row["url"] for row in rows}
    finally:
        conn.close()


def get_all_jobs() -> List[Dict]:
    """Get all jobs from the database."""
    conn = _get_conn()
    try:
        if DATABASE_URL and DATABASE_URL.startswith("postgresql"):
            with conn.cursor(cursor_factory=psycopg2.extras.RealDictCursor) as cur:
                cur.execute("SELECT * FROM jobs ORDER BY created_at DESC")
                rows = cur.fetchall()
        else:
            rows = conn.execute("SELECT * FROM jobs ORDER BY created_at DESC").fetchall()
        return [dict(row) for row in rows]
    finally:
        conn.close()


def get_pending_jobs() -> List[Dict]:
    """Get pending (not applied) jobs with high match score."""
    conn = _get_conn()
    try:
        if DATABASE_URL and DATABASE_URL.startswith("postgresql"):
            with conn.cursor(cursor_factory=psycopg2.extras.RealDictCursor) as cur:
                cur.execute("SELECT * FROM jobs WHERE applied = FALSE AND match_score >= 50 ORDER BY match_score DESC")
                rows = cur.fetchall()
        else:
            rows = conn.execute(
                "SELECT * FROM jobs WHERE applied = FALSE AND match_score >= 50 ORDER BY match_score DESC"
            ).fetchall()
        return [dict(row) for row in rows]
    finally:
        conn.close()


def get_job_by_id(job_id) -> Optional[Dict]:
    """Get a job by its ID."""
    conn = _get_conn()
    try:
        if DATABASE_URL and DATABASE_URL.startswith("postgresql"):
            with conn.cursor(cursor_factory=psycopg2.extras.RealDictCursor) as cur:
                cur.execute("SELECT * FROM jobs WHERE id = %s", (job_id,))
                row = cur.fetchone()
        else:
            row = conn.execute("SELECT * FROM jobs WHERE id = ?", (job_id,)).fetchone()
        return dict(row) if row else None
    finally:
        conn.close()


def get_stats() -> Dict:
    """Get job statistics."""
    conn = _get_conn()
    try:
        if DATABASE_URL and DATABASE_URL.startswith("postgresql"):
            with conn.cursor() as cur:
                cur.execute("SELECT COUNT(*) as c FROM jobs")
                total = cur.fetchone()[0]
                cur.execute("SELECT COUNT(*) as c FROM jobs WHERE match_score >= 50")
                matched = cur.fetchone()[0]
                cur.execute("SELECT COUNT(*) as c FROM jobs WHERE applied = TRUE")
                applied = cur.fetchone()[0]
        else:
            total = conn.execute("SELECT COUNT(*) as c FROM jobs").fetchone()["c"]
            matched = conn.execute("SELECT COUNT(*) as c FROM jobs WHERE match_score >= 50").fetchone()["c"]
            applied = conn.execute("SELECT COUNT(*) as c FROM jobs WHERE applied = TRUE").fetchone()["c"]
        pending = total - applied
        return {"total_jobs": total, "matched": matched, "applied": applied, "pending": pending}
    finally:
        conn.close()


# Initialize on import
init_db()
