from __future__ import annotations

from ..models import Job
from ..parsing import html_to_text
from .common import get_json, make_session, parse_dt, to_inr


def parse(data, company, rates=None):
    jobs = []
    for j in data or []:
        cats = j.get("categories") or {}
        locs = cats.get("allLocations") or ([cats["location"]] if cats.get("location") else [])
        sr = j.get("salaryRange") or {}
        lo = hi = None
        if sr.get("min") and sr.get("max") and "year" in str(sr.get("interval", "")):
            lo = to_inr(sr["min"], sr.get("currency", "INR"), rates)
            hi = to_inr(sr["max"], sr.get("currency", "INR"), rates)
        desc = j.get("descriptionPlain") or html_to_text(j.get("description", ""))
        jobs.append(Job(
            source="lever", company=company, job_id=str(j.get("id", "")),
            title=j.get("text", ""), location="; ".join(locs),
            url=j.get("applyUrl") or j.get("hostedUrl", ""),
            description=(desc + "\n" + (j.get("additionalPlain") or "")).strip(),
            posted_at=parse_dt(j.get("createdAt")), posted_is_reliable=True,
            salary_min_inr=lo, salary_max_inr=hi,
            workplace=j.get("workplaceType", "") or "",
        ))
    return jobs


def fetch(slug, company, rates=None, region=None, **_):
    host = "api.eu.lever.co" if region == "eu" else "api.lever.co"
    data = get_json(make_session(), f"https://{host}/v0/postings/{slug}", params={"mode": "json"})
    return None if data is None else parse(data, company, rates)
