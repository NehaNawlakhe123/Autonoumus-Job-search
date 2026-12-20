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
