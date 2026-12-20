from __future__ import annotations

from ..models import Job
from ..parsing import html_to_text
from .common import get_json, make_session, parse_dt


def parse(data, company):
    jobs = []
    for j in (data or {}).get("jobs", []):
        first = parse_dt(j.get("first_published"))
        jobs.append(Job(
            source="greenhouse", company=company, job_id=str(j.get("id")),
            title=j.get("title", ""),
            location=(j.get("location") or {}).get("name", ""),
            url=j.get("absolute_url", ""),
            description=html_to_text(j.get("content", "")),
            posted_at=first or parse_dt(j.get("updated_at")),
            posted_is_reliable=first is not None,   # updated_at moves when someone edits a job
        ))
    return jobs


def fetch(slug, company, **_):
    data = get_json(make_session(), f"https://boards-api.greenhouse.io/v1/boards/{slug}/jobs",
                    params={"content": "true"})
    return None if data is None else parse(data, company)
