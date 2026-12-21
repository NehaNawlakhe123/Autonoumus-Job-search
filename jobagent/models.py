from __future__ import annotations

import hashlib
import re
from dataclasses import dataclass
from datetime import datetime
from typing import Optional


def _norm(s: str) -> str:
    return re.sub(r"[^a-z0-9]+", " ", (s or "").lower()).strip()


@dataclass
class Job:
    source: str
    company: str
    job_id: str
    title: str
    location: str
    url: str                                  # direct apply link
    description: str = ""
    posted_at: Optional[datetime] = None      # timezone-aware UTC
    posted_is_reliable: bool = False          # False when we only know "last updated"
    salary_text: str = ""
    salary_min_inr: Optional[float] = None    # annual, structured feeds only
    salary_max_inr: Optional[float] = None
    workplace: str = ""

    @property
    def key(self) -> str:
        return hashlib.sha1(f"{self.source}|{self.company}|{self.job_id}".encode()).hexdigest()[:16]

    @property
    def canonical_location(self) -> str:
        location = _norm(self.location)
        aliases = (("bengaluru", "bangalore"), ("navi mumbai", "mumbai"),
                   ("new delhi", "delhi"), ("gurugram", "gurgaon"))
        for alias, primary in aliases:
            if alias in location:
                location = location.replace(alias, primary)
        if "remote" in location:
            location = "remote " + location.replace("remote", "").strip()
        return location

    @property
    def fingerprint(self) -> str:
        raw = f"{_norm(self.company)}|{_norm(self.title)}|{self.canonical_location}"
        return hashlib.sha1(raw.encode()).hexdigest()[:16]
