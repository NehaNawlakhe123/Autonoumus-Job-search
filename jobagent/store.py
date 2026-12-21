from __future__ import annotations

import os
import sqlite3
from dataclasses import dataclass
from datetime import datetime, timedelta, timezone
from typing import Dict, Iterable

from .models import Job

SCHEMA = """
CREATE TABLE IF NOT EXISTS jobs(
  key TEXT PRIMARY KEY, fingerprint TEXT, source TEXT, company TEXT, title TEXT, location TEXT,
  url TEXT, posted_at TEXT, first_seen TEXT, baseline INTEGER, emitted_at TEXT);
CREATE INDEX IF NOT EXISTS idx_fp ON jobs(fingerprint);

CREATE TABLE IF NOT EXISTS applications(
  job_key TEXT PRIMARY KEY,
  status TEXT NOT NULL DEFAULT 'discovered',
  match_score REAL,
  notes TEXT,
  shortlisted_at TEXT,
  applied_at TEXT,
  updated_at TEXT NOT NULL
);
CREATE INDEX IF NOT EXISTS idx_applications_status ON applications(status);

CREATE TABLE IF NOT EXISTS source_health(
  source TEXT PRIMARY KEY,
  consecutive_zero INTEGER NOT NULL DEFAULT 0,
  last_job_count INTEGER NOT NULL DEFAULT 0,
  last_status TEXT NOT NULL,
  last_seen TEXT NOT NULL,
  alert_after INTEGER NOT NULL DEFAULT 3
);

CREATE TABLE IF NOT EXISTS run_digests(
  digest_key TEXT PRIMARY KEY,
  subject TEXT NOT NULL,
  created_at TEXT NOT NULL
);
"""


@dataclass
class Seen:
    first_seen: datetime
    baseline: bool
    emitted: bool


def _dt(s: str) -> datetime:
    return datetime.fromisoformat(s)


class Store:
    def __init__(self, path: str):
        os.makedirs(os.path.dirname(path) or ".", exist_ok=True)
        self.db = sqlite3.connect(path)
        self.db.executescript(SCHEMA)

    def is_empty(self) -> bool:
        return self.db.execute("SELECT COUNT(*) FROM jobs").fetchone()[0] == 0

    def record(self, jobs: Iterable[Job], now: datetime, baseline_undated: bool) -> Dict[str, Seen]:
        """Remembers every job we see. On the very first run, jobs without a trustworthy posted date are
        marked 'baseline' (we cannot know how old they are), so they never flood the first digest."""
        existing = {r[0]: Seen(_dt(r[1]), bool(r[2]), r[3] is not None)
                    for r in self.db.execute("SELECT key, first_seen, baseline, emitted_at FROM jobs")}
        new_rows, out = [], {}
        for j in jobs:
            if j.key in existing:
                out[j.key] = existing[j.key]
                continue
            base = baseline_undated and not (j.posted_at and j.posted_is_reliable)
            out[j.key] = existing[j.key] = Seen(now, base, False)
            new_rows.append((j.key, j.fingerprint, j.source, j.company, j.title, j.location, j.url,
                             j.posted_at.isoformat() if j.posted_at else None, now.isoformat(), int(base), None))
        self.db.executemany("INSERT OR IGNORE INTO jobs VALUES (?,?,?,?,?,?,?,?,?,?,?)", new_rows)
        self.db.commit()
        return out

    def emitted_fingerprints(self) -> set:
        return {r[0] for r in self.db.execute("SELECT DISTINCT fingerprint FROM jobs WHERE emitted_at IS NOT NULL")}

    def mark_emitted(self, keys: Iterable[str], now: datetime) -> None:
        self.db.executemany("UPDATE jobs SET emitted_at=? WHERE key=?", [(now.isoformat(), k) for k in keys])
        self.db.commit()

    def prune(self, now: datetime, days: int = 180) -> None:
        cutoff = (now - timedelta(days=days)).isoformat()
        self.db.execute("DELETE FROM jobs WHERE first_seen < ?", (cutoff,))
        self.db.commit()

    def record_shortlist(self, candidates: Iterable, now: datetime) -> None:
        """Create or refresh a discovered/shortlisted application record."""
        rows = []
        for candidate in candidates:
            score = getattr(candidate, "reviewer_score", 0.0)
            rows.append((candidate.job.key, score, now.isoformat()))
        self.db.executemany(
            """INSERT INTO applications(job_key, status, match_score, notes, shortlisted_at, applied_at, updated_at)
               VALUES (?, 'shortlisted', ?, '', ?, NULL, ?)
               ON CONFLICT(job_key) DO UPDATE SET
                 status=CASE WHEN applications.status='discovered' THEN 'shortlisted' ELSE applications.status END,
                 match_score=excluded.match_score,
                 shortlisted_at=COALESCE(applications.shortlisted_at, excluded.shortlisted_at),
                 updated_at=excluded.updated_at""",
            [(key, score, now_iso, now_iso) for key, score, now_iso in rows],
        )
        self.db.commit()

    def update_application(self, job_key: str, status: str, notes: str = "", now: datetime | None = None) -> bool:
        """Update a known application; valid lifecycle states are enforced by this method."""
        allowed = {"discovered", "shortlisted", "applied", "interview", "offer", "rejected", "withdrawn"}
        if status not in allowed:
            raise ValueError(f"invalid status: {status}; choose from {sorted(allowed)}")
        current = now or datetime.now(timezone.utc)
        applied_at = current.isoformat() if status == "applied" else None
        cursor = self.db.execute(
            """UPDATE applications SET status=?, notes=?, updated_at=?,
               applied_at=COALESCE(?, applied_at) WHERE job_key=?""",
            (status, notes, current.isoformat(), applied_at, job_key),
        )
        self.db.commit()
        return cursor.rowcount > 0

    def list_applications(self, limit: int = 50) -> list[dict]:
        rows = self.db.execute(
            """SELECT a.job_key, j.company, j.title, j.url, j.location, a.status,
                      a.match_score, a.notes, a.shortlisted_at, a.applied_at, a.updated_at
               FROM applications a
               LEFT JOIN jobs j ON j.key=a.job_key
               ORDER BY a.updated_at DESC LIMIT ?""",
            (limit,),
        ).fetchall()
        columns = ("job_key", "company", "title", "url", "location", "status",
                   "match_score", "notes", "shortlisted_at", "applied_at", "updated_at")
        return [dict(zip(columns, row)) for row in rows]

    def record_source_health(self, sources: dict, now: datetime) -> list[str]:
        alerts = []
        for source, result in sources.items():
            count = int(result.get("jobs", 0))
            status = str(result.get("status", "ok"))
            row = self.db.execute(
                "SELECT consecutive_zero FROM source_health WHERE source=?", (source,)
            ).fetchone()
            previous = int(row[0]) if row else 0
            consecutive = previous + 1 if count == 0 else 0
            self.db.execute(
                """INSERT INTO source_health(source, consecutive_zero, last_job_count, last_status, last_seen)
                   VALUES (?, ?, ?, ?, ?)
                   ON CONFLICT(source) DO UPDATE SET consecutive_zero=excluded.consecutive_zero,
                   last_job_count=excluded.last_job_count, last_status=excluded.last_status,
                   last_seen=excluded.last_seen""",
                (source, consecutive, count, status, now.isoformat()),
            )
            if consecutive >= 3:
                alerts.append(source)
        self.db.commit()
        return sorted(set(alerts))

    def digest_was_sent(self, digest_key: str) -> bool:
        return self.db.execute(
            "SELECT 1 FROM run_digests WHERE digest_key=?", (digest_key,)
        ).fetchone() is not None

    def mark_digest_sent(self, digest_key: str, subject: str, now: datetime) -> None:
        self.db.execute(
            "INSERT OR IGNORE INTO run_digests(digest_key, subject, created_at) VALUES (?, ?, ?)",
            (digest_key, subject, now.isoformat()),
        )
        self.db.commit()
