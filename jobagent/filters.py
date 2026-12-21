"""Hard rules. Plain code on purpose: no LLM decides India / years / salary / age."""
from __future__ import annotations

import re
from dataclasses import dataclass, field
from typing import List, Optional, Tuple

from .models import Job
from .parsing import LAKH, parse_experience, parse_salary

INDIA_WORDS = [
    "india", "bengaluru", "bangalore", "mumbai", "navi mumbai", "thane", "pune", "hyderabad", "chennai",
    "delhi", "new delhi", "ncr", "gurgaon", "gurugram", "noida", "greater noida", "kolkata", "ahmedabad",
    "kochi", "cochin", "thiruvananthapuram", "trivandrum", "jaipur", "indore", "chandigarh", "coimbatore",
    "nagpur", "bhopal", "lucknow", "vadodara", "mysuru", "mysore", "karnataka", "maharashtra", "telangana",
    "tamil nadu",
]
_INDIA_RX = re.compile(r"\b(?:" + "|".join(re.escape(w) for w in INDIA_WORDS) + r")\b", re.I)
_REMOTE_RX = re.compile(r"\b(?:remote|anywhere|worldwide|apac|asia|global)\b", re.I)
_NOT_FOR_INDIA = [re.compile(p, re.I) for p in (
    r"\bus[- ]only\b", r"united states only", r"\bu\.?s\.? based (?:candidates|only)",
    r"must (?:be )?(?:located|based|reside) in the (?:us|u\.s\.|united states)",
    r"authori[sz]ed to work in the (?:us|u\.s\.|united states)",
    r"(?:remote|work)\s*[-–]\s*(?:us|u\.s\.|united states)",
    r"(?:us|united states)[- ](?:only|remote)",
    r"\bus\s*[-–]\s*remote\b",
    r"\bremote\s*[-–]\s*us\b",
    r"(?:united kingdom|uk|canada|europe|eu|emea)[- ](?:only|remote)",
)]


def _word_rx(parts: List[str]) -> re.Pattern:
    return re.compile(r"\b(?:" + "|".join(parts) + r")\b", re.I)


def title_ok(title: str, cfg: dict) -> bool:
    if _word_rx(cfg["title_exclude_words"]).search(title):
        return False
    return bool(_word_rx(cfg["title_role_words"]).search(title)) and bool(_word_rx(cfg["title_level_words"]).search(title))


def india_status(job: Job) -> str:
    """'yes' (an Indian location is listed), 'maybe' (remote, not ruled out), or 'no'."""
    loc = job.location or ""
    if _INDIA_RX.search(loc):
        return "yes"
    if _REMOTE_RX.search(loc) or (not loc and "remote" in (job.workplace or "").lower()):
        blob = f"{loc}\n{job.description}"
        if any(rx.search(blob) for rx in _NOT_FOR_INDIA):
            return "no"
        return "maybe"
    return "no"


@dataclass
class Verdict:
    ok: bool
    drop_reason: Optional[str] = None
    india: str = ""
    exp: Tuple[Optional[int], Optional[int]] = (None, None)
    salary: Optional[Tuple[float, float]] = None
    salary_listed: bool = False
    score: float = 0.0


def evaluate(job: Job, cfg: dict) -> Verdict:
    if not title_ok(job.title, cfg):
        return Verdict(False, "title")
    india = india_status(job)
    if india == "no":
        return Verdict(False, "india")

    text = f"{job.title}\n{job.description}"
    lo, hi = parse_experience(text)
    my = cfg["my_years"]
    if lo is not None:
        if lo > my + cfg["exp_stretch_years"]:
            return Verdict(False, "experience_too_high", india, (lo, hi))
        if (hi if hi is not None else lo) < cfg["exp_top_below"]:
            return Verdict(False, "experience_too_low", india, (lo, hi))

    if job.salary_max_inr:
        sal = (job.salary_min_inr or job.salary_max_inr, job.salary_max_inr)
    else:
        sal = parse_salary(f"{job.salary_text}\n{job.description}", cfg.get("fx_to_inr"))
    if sal:
        if sal[1] < cfg["salary_floor_lpa"] * LAKH:
            return Verdict(False, "salary", india, (lo, hi), sal, True)
    elif not cfg["include_undisclosed_salary"]:
        return Verdict(False, "salary_undisclosed", india, (lo, hi))

    # Simple ranking until the LLM scorer arrives in step 2.
    blob = text.lower()
    hits = sum(1 for k in cfg["profile_keywords"] if re.search(rf"(?<![a-z]){re.escape(k.lower())}(?![a-z])", blob))
    score = min(hits, 8) + (2 if india == "yes" else 0) + (2 if sal else 0) + (1 if lo is not None else 0)
    return Verdict(True, None, india, (lo, hi), sal, bool(sal), score)
