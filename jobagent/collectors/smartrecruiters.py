"""Collector for the official public SmartRecruiters Posting API."""
from __future__ import annotations

from ..models import Job
from ..parsing import html_to_text
from .common import get_json, make_session, parse_dt


def parse(data, company, identifier=None):
    jobs = []
    for posting in (data or {}).get("content", []):
        uuid = str(posting.get("uuid") or posting.get("id") or "")
        location = posting.get("location") or {}
        location_parts = [location.get("city"), location.get("region"), location.get("country")]
        location_text = ", ".join(part for part in location_parts if part)
        if location.get("remote"):
            location_text = "Remote" + (" - " + location_text if location_text else "")
        elif location.get("hybrid"):
            location_text = (location_text + " - " if location_text else "") + "Hybrid"

        description = posting.get("description") or posting.get("jobDescription") or ""
        if isinstance(description, dict):
            description = description.get("text") or description.get("value") or ""

        # Public career pages use the company and posting UUID/job-ad identifiers.
        apply_id = posting.get("jobAdId") or uuid
        apply_url = posting.get("applyUrl") or ""
        ref = str(posting.get("ref") or "")
        if not apply_url and ref.startswith(("http://", "https://")):
            apply_url = ref
        if not apply_url and identifier and apply_id:
            apply_url = f"https://jobs.smartrecruiters.com/{identifier}/{apply_id}"

        jobs.append(Job(
            source="smartrecruiters",
            company=company,
            job_id=uuid or str(posting.get("jobAdId") or ""),
            title=posting.get("name") or posting.get("title") or "",
            location=location_text,
            url=apply_url,
            description=html_to_text(description),
            posted_at=parse_dt(posting.get("releasedDate")),
            posted_is_reliable=posting.get("releasedDate") is not None,
        ))
    return jobs


def fetch(identifier, company, **_):
    """Fetch active PUBLIC postings for one approved company identifier."""
    url = f"https://api.smartrecruiters.com/v1/companies/{identifier}/postings"
    data = get_json(make_session(), url, params={"destination": "PUBLIC", "locationType": "ANY", "limit": 100})
    return None if data is None else parse(data, company, identifier)
