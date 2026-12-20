"""Final deterministic profile reviewer for already-filtered candidates."""
from __future__ import annotations

import re
from collections import Counter
from typing import List, Tuple

from .select import Candidate


def review_candidates(candidates: List[Candidate], cfg: dict) -> Tuple[List[Candidate], Counter]:
    """Pass only candidates that also satisfy the profile keyword threshold."""
    passed: List[Candidate] = []
    funnel: Counter = Counter()
    minimum = cfg.get("min_profile_keyword_hits", 2)

    for candidate in candidates:
        if not candidate.verdict.ok:
            candidate.reviewer_passed = False
            candidate.reviewer_reason = candidate.verdict.drop_reason or "hard filter rejected"
            funnel["reviewer_hard_filter"] += 1
            continue

        job = candidate.job
        blob = f"{job.title}\n{job.description}".lower()
        matched = []
        for keyword in cfg.get("profile_keywords", []):
            pattern = rf"(?<![a-z]){re.escape(keyword.lower())}(?![a-z])"
            if re.search(pattern, blob):
                matched.append(keyword)

        candidate.matched_profile_keywords = matched
        if len(matched) < minimum:
            candidate.reviewer_passed = False
            candidate.reviewer_reason = (
                f"profile keyword matches {len(matched)} < required {minimum}"
            )
            funnel["reviewer_profile_fit"] += 1
            continue

        candidate.reviewer_passed = True
        candidate.reviewer_reason = "matched profile requirements"
        passed.append(candidate)

    return passed, funnel
