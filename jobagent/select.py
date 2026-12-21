from __future__ import annotations

from dataclasses import dataclass, field
from datetime import datetime
from typing import List, Optional

from .filters import Verdict
from .models import Job
from .store import Seen


@dataclass
class Candidate:
    job: Job
    verdict: Verdict
    age_hours: float
    age_basis: str          # "posted" or "first seen"
    window: Optional[int] = None
    reviewer_passed: bool = False
    reviewer_reason: str = ""
    reviewer_score: float = 0.0
    matched_profile_keywords: List[str] = field(default_factory=list)
    posting_flags: List[str] = field(default_factory=list)


def age_of(job: Job, seen: Seen, now: datetime):
    """(age_hours, basis) or (None, '') when we cannot tell how fresh a job is."""
    if job.posted_at and job.posted_is_reliable:
        return max(0.0, (now - job.posted_at).total_seconds() / 3600), "posted"
    if seen.baseline:
        return None, ""
    return max(0.0, (now - seen.first_seen).total_seconds() / 3600), "first seen"


def select(cands: List[Candidate], cfg: dict) -> List[Candidate]:
    """Strict window first. Only if we are short of min_results do we widen the window,
    and widening never relaxes the India / experience / salary rules."""
    windows = [cfg["max_age_hours"]]
    if cfg.get("fill_to_min"):
        windows += list(cfg.get("fallback_windows_hours", []))
    chosen: List[Candidate] = []
    for w in windows:
        pool = [c for c in cands if c.age_hours <= w and c not in chosen]
        for c in pool:
            c.window = w
        chosen += sorted(pool, key=lambda c: (-c.verdict.score, c.age_hours))
        if len(chosen) >= cfg["min_results"]:
            break
    return chosen[: cfg["max_results"]]
