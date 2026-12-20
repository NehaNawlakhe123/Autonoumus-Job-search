"""Pulls salary and years-of-experience out of free text."""
from __future__ import annotations

import html
import re
from typing import Optional, Tuple

LAKH = 100_000
CRORE = 10_000_000
DEFAULT_RATES = {"INR": 1.0, "USD": 88.0, "EUR": 95.0, "GBP": 110.0}


def html_to_text(raw: str) -> str:
    if not raw:
        return ""
    s = html.unescape(raw)  # Greenhouse sends escaped HTML
    s = re.sub(r"<(?:br|/p|/li|/div|/h\d)\s*/?>", "\n", s, flags=re.I)
    s = re.sub(r"<[^>]+>", " ", s)
    s = html.unescape(s)
    s = re.sub(r"[ \t\u00a0]+", " ", s)
    return re.sub(r"\n\s*\n+", "\n", s).strip()


_NUM = r"(\d+(?:\.\d+)?)"
_SEP = r"\s*(?:-|–|—|to)\s*"
_INR = r"(?:₹|INR|Rs\.?)"
_LPA_UNIT = r"(?:LPA|lakhs?|lacs?|L\b)"
_MONEY = r"(\d{1,3}(?:,\d{3})+|\d{2,3}(?:\.\d)?\s?[kK])"
_CUR = r"(\$|US\$|USD\s*|£|GBP\s*|€|EUR\s*)"

_LPA_RANGE = re.compile(rf"{_INR}?\s*{_NUM}\s*{_LPA_UNIT}?{_SEP}{_INR}?\s*{_NUM}\s*{_LPA_UNIT}", re.I)
_LPA_SINGLE = re.compile(rf"{_NUM}\s*(?:LPA|lakhs?|lacs?)\b", re.I)
_CRORE = re.compile(rf"{_NUM}(?:{_SEP}{_NUM})?\s*(?:cr|crores?)\b", re.I)
_INR_FULL = re.compile(rf"{_INR}\s*(\d[\d,]{{5,11}})(?:{_SEP}{_INR}?\s*(\d[\d,]{{5,11}}))?", re.I)
_FOREIGN = re.compile(rf"{_CUR}\s*{_MONEY}(?:{_SEP}{_CUR}?\s*{_MONEY})?", re.I)


def _money(s: str) -> float:
    s = s.replace(",", "").replace(" ", "").lower()
    return float(s[:-1]) * 1000 if s.endswith("k") else float(s)


def _cur_code(sym: str) -> str:
    s = sym.strip().upper()
    if s in ("$", "US$", "USD"):
        return "USD"
    if s in ("£", "GBP"):
        return "GBP"
    return "EUR"


def parse_salary(text: str, rates: Optional[dict] = None) -> Optional[Tuple[float, float]]:
    """Returns (min, max) annual salary in INR, or None if nothing credible is found."""
    if not text:
        return None
    rates = rates or DEFAULT_RATES

    for m in _LPA_RANGE.finditer(text):
        lo, hi = sorted((float(m.group(1)), float(m.group(2))))
        if 3 <= lo and hi <= 500:
            return lo * LAKH, hi * LAKH
    for m in _LPA_SINGLE.finditer(text):
        v = float(m.group(1))
        if 3 <= v <= 500:
            return v * LAKH, v * LAKH
    for m in _CRORE.finditer(text):
        lo = float(m.group(1))
        hi = float(m.group(2)) if m.group(2) else lo
        if 0.1 <= lo <= hi <= 20:
            return lo * CRORE, hi * CRORE
    for m in _INR_FULL.finditer(text):
        lo = float(m.group(1).replace(",", ""))
        hi = float(m.group(2).replace(",", "")) if m.group(2) else lo
        if "month" in text[m.end(): m.end() + 25].lower():
            lo, hi = lo * 12, hi * 12
        if lo >= 300_000:
            return min(lo, hi), max(lo, hi)
    for m in _FOREIGN.finditer(text):
        fx = rates.get(_cur_code(m.group(1)))
        lo = _money(m.group(2))
        hi = _money(m.group(4)) if m.group(4) else lo
        if fx and lo >= 20_000:
            return min(lo, hi) * fx, max(lo, hi) * fx
    return None


_EXP = re.compile(r"(\d{1,2})\s*(\+)?\s*(?:(?:-|–|—|to)\s*(\d{1,2})\s*\+?)?\s*(?:years?|yrs?)\b", re.I)


def parse_experience(text: str) -> Tuple[Optional[int], Optional[int]]:
    """Returns (min_years, max_years). Looks only at numbers that sit next to the word 'experience'.
    When several are found, the largest minimum wins (that is usually the headline requirement)."""
    best = None
    for m in _EXP.finditer(text or ""):
        ctx = text[max(0, m.start() - 80): m.end() + 80].lower()
        if "experience" not in ctx:
            continue
        lo = int(m.group(1))
        hi = int(m.group(3)) if m.group(3) else None
        if lo > 40 or (hi is not None and (hi < lo or hi > 45)):
            continue
        if best is None or lo > best[0]:
            best = (lo, hi)
    return best or (None, None)
