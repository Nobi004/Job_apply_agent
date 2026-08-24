import sqlite3
from pathlib import Path
from typing import Dict, List, Optional

DB_PATH = Path(__file__).parent.parent.parent / "data" / "jobs.db"


def _get_conn() -> sqlite3.Connection:
    DB_PATH.parent.mkdir(exist_ok=True)
    conn = sqlite3.connect(str(DB_PATH))
    conn.row_factory = sqlite3.Row
    return conn


def init_db():
    conn = _get_conn()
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
    conn.close()


def save_job(job: Dict) -> Optional[int]:
    conn = _get_conn()
    try:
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
                ",".join(job.get("tags", [])),
                job.get("match_score", 0),
            ),
        )
        conn.commit()
        return cursor.lastrowid
    except sqlite3.IntegrityError:
        return None
    finally:
        conn.close()


def mark_applied(job_id: int, resume_path: str = "", cover_letter_path: str = ""):
    conn = _get_conn()
    conn.execute(
        """UPDATE jobs SET applied = TRUE, applied_at = CURRENT_TIMESTAMP,
           resume_path = ?, cover_letter_path = ?
           WHERE id = ?""",
        (resume_path, cover_letter_path, job_id),
    )
    conn.commit()
    conn.close()


def get_applied_urls() -> set:
    conn = _get_conn()
    rows = conn.execute("SELECT url FROM jobs WHERE applied = TRUE").fetchall()
    conn.close()
    return {row["url"] for row in rows}


def get_all_jobs() -> List[Dict]:
    conn = _get_conn()
    rows = conn.execute("SELECT * FROM jobs ORDER BY created_at DESC").fetchall()
    conn.close()
    return [dict(row) for row in rows]


def get_pending_jobs() -> List[Dict]:
    conn = _get_conn()
    rows = conn.execute(
        "SELECT * FROM jobs WHERE applied = FALSE AND match_score >= 70 ORDER BY match_score DESC"
    ).fetchall()
    conn.close()
    return [dict(row) for row in rows]


def get_stats() -> Dict:
    conn = _get_conn()
    total = conn.execute("SELECT COUNT(*) as c FROM jobs").fetchone()["c"]
    matched = conn.execute("SELECT COUNT(*) as c FROM jobs WHERE match_score >= 70").fetchone()["c"]
    applied = conn.execute("SELECT COUNT(*) as c FROM jobs WHERE applied = TRUE").fetchone()["c"]
    pending = total - applied
    conn.close()
    return {"total_jobs": total, "matched": matched, "applied": applied, "pending": pending}


init_db()
