from __future__ import annotations

from ..models import Job
from ..parsing import html_to_text
from .common import get_json, make_session, parse_dt


def parse(data, company):
    jobs = []
    for j in (data or {}).get("jobs", []):
        if j.get("isListed") is False:
            continue
        locs = [j.get("location", "")]
        for s in j.get("secondaryLocations") or []:
            locs.append(s.get("location", "") if isinstance(s, dict) else str(s))
        comp = j.get("compensation") or {}
        sal = comp.get("scrapeableCompensationSalarySummary") or comp.get("compensationTierSummary") or ""
        jobs.append(Job(
            source="ashby", company=company, job_id=str(j.get("id", "")),
            title=j.get("title", ""), location="; ".join(l for l in locs if l),
            url=j.get("applyUrl") or j.get("jobUrl", ""),
            description=j.get("descriptionPlain") or html_to_text(j.get("descriptionHtml", "")),
            posted_at=parse_dt(j.get("publishedAt")), posted_is_reliable=True,
            salary_text=sal,
            workplace=j.get("workplaceType") or ("Remote" if j.get("isRemote") else ""),
        ))
    return jobs


def fetch(slug, company, **_):
    data = get_json(make_session(), f"https://api.ashbyhq.com/posting-api/job-board/{slug}",
                    params={"includeCompensation": "true"})
    return None if data is None else parse(data, company)
