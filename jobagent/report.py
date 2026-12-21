"""Turns a selected job into a Sheet row, a plain-English comment, and the email text."""
from __future__ import annotations

from datetime import datetime
from typing import List

from .parsing import LAKH
from .select import Candidate

HEADER = ["Found at (UTC)", "Company", "Title", "Apply URL", "Posted", "Location", "Salary", "Experience",
          "Comment", "Source", "Decision", "Notes", "Job key"]


def _lpa(v: float) -> str:
    return f"{v / LAKH:.1f}".rstrip("0").rstrip(".")


def _age(c: Candidate) -> str:
    h = c.age_hours
    t = f"{h * 60:.0f} min" if h < 1 else f"{h:.0f}h" if h < 48 else f"{h / 24:.0f} days"
    return f"{c.age_basis} ~{t} ago"


def salary_label(c: Candidate) -> str:
    s = c.verdict.salary
    if not s:
        return "Not disclosed"
    return f"₹{_lpa(s[1])} LPA" if s[0] == s[1] else f"₹{_lpa(s[0])}-{_lpa(s[1])} LPA"


def exp_label(c: Candidate) -> str:
    lo, hi = c.verdict.exp
    if lo is None:
        return "Not stated"
    return f"{lo}-{hi} yrs" if hi else f"{lo}+ yrs"


def comment(c: Candidate, cfg: dict) -> str:
    bits = [_age(c).capitalize()]
    if c.window and c.window > cfg["max_age_hours"]:
        bits.append(f"Older than {cfg['max_age_hours']}h, added to reach the minimum")
    if c.verdict.india == "maybe":
        bits.append("Remote role: confirm it is open to India before applying")
    bits.append("Salary " + ("listed " + salary_label(c) if c.verdict.salary else "not disclosed"))
    bits.append("Experience " + ("asked: " + exp_label(c) if c.verdict.exp[0] is not None else "not stated"))
    if c.matched_profile_keywords:
        bits.append("Profile matches: " + ", ".join(c.matched_profile_keywords))
    if c.job.workplace:
        bits.append(c.job.workplace)
    if c.posting_flags:
        bits.append("Posting integrity warning: " + ", ".join(c.posting_flags))
    if c.reviewer_score:
        bits.append(f"Profile score: {c.reviewer_score:.0f}/100")
    return ". ".join(bits) + "."


def row(c: Candidate, cfg: dict, now: datetime) -> list:
    j = c.job
    return [now.strftime("%Y-%m-%d %H:%M"), j.company, j.title, j.url, _age(c), j.location,
            salary_label(c), exp_label(c), comment(c, cfg), j.source, "", "", j.key]


def email_text(chosen: List[Candidate], cfg: dict, funnel: dict) -> tuple[str, str]:
    fresh = sum(1 for c in chosen if c.window == cfg["max_age_hours"])
    subject = f"Job agent: {len(chosen)} new matches ({fresh} under {cfg['max_age_hours']}h)"
    lines = []
    if len(chosen) < cfg["min_results"]:
        lines.append(f"Only {len(chosen)} matches this run (target {cfg['min_results']}). "
                     f"Nothing was relaxed to pad the list.\n")
    for i, c in enumerate(chosen, 1):
        lines += [f"{i}. {c.job.company} - {c.job.title}", f"   Apply: {c.job.url}",
                  f"   {c.job.location}", f"   {comment(c, cfg)}", ""]
    lines.append("Where jobs dropped out this run: " + ", ".join(f"{k}={v}" for k, v in funnel.items()))
    return subject, "\n".join(lines)
