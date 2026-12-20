from __future__ import annotations

import time
from datetime import datetime, timezone
from typing import Optional

import requests


def make_session() -> requests.Session:
    s = requests.Session()
    s.headers["User-Agent"] = "jobagent/0.1 (personal job search)"
    return s


def get_json(session, url, params=None, retries=2, timeout=25):
    """Returns parsed JSON, or None on 404 (bad company slug). Raises after retries on other failures."""
    for i in range(retries + 1):
        try:
            r = session.get(url, params=params, timeout=timeout)
            if r.status_code == 404:
                return None
            if r.status_code >= 500 or r.status_code == 429:
                raise requests.HTTPError(f"HTTP {r.status_code}")
            r.raise_for_status()
            return r.json()
        except (requests.RequestException, ValueError):
            if i == retries:
                raise
            time.sleep(1.5 * (i + 1))


def parse_dt(v) -> Optional[datetime]:
    if v in (None, ""):
        return None
    try:
        if isinstance(v, (int, float)):
            return datetime.fromtimestamp(v / 1000, tz=timezone.utc)
        dt = datetime.fromisoformat(str(v).replace("Z", "+00:00"))
        return dt if dt.tzinfo else dt.replace(tzinfo=timezone.utc)
    except (ValueError, OSError):
        return None


def to_inr(amount: float, currency: str, rates: dict) -> Optional[float]:
    fx = (rates or {}).get((currency or "INR").upper())
    return amount * fx if fx else None
