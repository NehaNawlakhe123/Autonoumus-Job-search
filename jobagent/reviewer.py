"""Final deterministic profile reviewer for already-filtered candidates."""
from __future__ import annotations

import re
from collections import Counter
from typing import Dict, List, Tuple

from .select import Candidate

SKILL_ALIASES = {
    "ai": ("ai", "artificial intelligence", "genai", "generative ai"),
    "llm": ("llm", "llms", "large language model", "large language models"),
    "rag": ("rag", "retrieval augmented", "retrieval-augmented"),
    "machine learning": ("machine learning", "ml"),
    "python": ("python", "python3", "py"),
    "api development": ("api development", "apis", "rest api", "rest apis"),
}


def _matched_terms(text: str, terms: List[str]) -> List[str]:
    matched = []
    for term in terms:
        aliases = SKILL_ALIASES.get(term.lower().strip(), (term,))
        if any(re.search(rf"(?<![a-z]){re.escape(alias.lower())}(?![a-z])", text) for alias in aliases):
            matched.append(term)
    return matched


def review_candidates(candidates: List[Candidate], cfg: dict, profile: Dict | None = None) -> Tuple[List[Candidate], Counter]:
    """Score candidates using required, preferred, and excluded profile terms."""
    passed: List[Candidate] = []
    funnel: Counter = Counter()
    profile = profile or {}

    structured = bool(profile)
    required = profile.get("required_skills", []) if structured else []
    preferred = profile.get("preferred_skills") or cfg.get("profile_keywords", [])
    excluded = profile.get("excluded_skills", [])
    minimum = cfg.get("min_profile_keyword_hits", 2)

    for candidate in candidates:
        if not candidate.verdict.ok:
            candidate.reviewer_passed = False
            candidate.reviewer_reason = candidate.verdict.drop_reason or "hard filter rejected"
            funnel["reviewer_hard_filter"] += 1
            continue

        job = candidate.job
        blob = f"{job.title}\n{job.description}".lower()
        required_hits = _matched_terms(blob, required)
        preferred_hits = _matched_terms(blob, preferred)
        excluded_hits = _matched_terms(blob, excluded)
        candidate.matched_profile_keywords = required_hits + [term for term in preferred_hits if term not in required_hits]

        if excluded_hits:
            candidate.reviewer_passed = False
            candidate.reviewer_reason = "excluded profile terms: " + ", ".join(excluded_hits)
            funnel["reviewer_excluded"] += 1
            continue

        required_ratio = len(required_hits) / max(len(required), 1)
        preferred_ratio = len(preferred_hits) / max(len(preferred), 1)
        match_score = round(required_ratio * 70 + preferred_ratio * 30, 1)

        if structured and len(required_hits) == 0:
            candidate.reviewer_passed = False
            candidate.reviewer_reason = "no required profile skills matched"
            funnel["reviewer_profile_fit"] += 1
            continue

        if len(candidate.matched_profile_keywords) < minimum:
            candidate.reviewer_passed = False
            candidate.reviewer_reason = f"profile matches {len(candidate.matched_profile_keywords)} < required {minimum}"
            funnel["reviewer_profile_fit"] += 1
            continue

        candidate.reviewer_passed = True
        candidate.reviewer_score = match_score
        candidate.reviewer_reason = f"matched profile requirements (score {match_score:.1f})"
        passed.append(candidate)

    return passed, funnel
