from __future__ import annotations

import argparse
import os
import hashlib
from collections import Counter
from datetime import datetime, timezone

import yaml

from . import report
from .collectors import collect_all, entries
from .filters import evaluate
from .posting_guard import guard_posting
from .profile import load_profile, validate_profile
from .reviewer import review_candidates
from .select import Candidate, age_of, select
from .store import Store


def load(path):
    with open(path, encoding="utf-8") as f:
        return yaml.safe_load(f)


def check_slugs(companies, rates):
    from .collectors import FETCHERS
    for ats, e in entries(companies):
        try:
            res = FETCHERS[ats](e["slug"], e["name"], rates=rates, region=e.get("region"))
            print(f"{'MISSING' if res is None else 'ok     '} {ats}/{e['slug']}" + ("" if res is None else f"  ({len(res)} jobs)"))
        except Exception as ex:  # noqa: BLE001
            print(f"ERROR   {ats}/{e['slug']}: {ex}")


def run(cfg, companies, dry_run=False, jobs=None, now=None):
    now = now or datetime.now(timezone.utc)
    stats = {"ok": 0, "missing": [], "errors": []}
    if jobs is None:
        jobs, stats = collect_all(companies, cfg["fx_to_inr"])
    print(f"collected {len(jobs)} jobs from {stats['ok']} boards; "
          f"{len(stats['missing'])} unknown slugs, {len(stats['errors'])} errors")

    profile = load_profile(cfg.get("profile_path", "profile.yaml"))
    profile_errors = validate_profile(profile)
    if profile_errors:
        print("profile validation:", "; ".join(profile_errors))

    for e in stats["errors"][:10]:
        print("  error:", e)

    store = Store(os.environ.get("STATE_DB", cfg["state_db"]))
    source_alerts = store.record_source_health(stats.get("sources", {}), now)
    first_run = store.is_empty()
    seen = store.record(jobs, now, baseline_undated=first_run)
    store.prune(now)
    sent_fp = store.emitted_fingerprints()
    widest = max([cfg["max_age_hours"]] + (cfg.get("fallback_windows_hours", []) if cfg.get("fill_to_min") else []))

    funnel, cands, batch_fp = Counter(), [], set()
    for job in jobs:
        s = seen[job.key]
        if s.emitted or job.fingerprint in sent_fp:
            funnel["already_sent"] += 1
            continue
        age, basis = age_of(job, s, now)
        if age is None:
            funnel["undated_first_run"] += 1
            continue
        if age > widest:
            funnel["too_old"] += 1
            continue
        v = evaluate(job, cfg)
        if not v.ok:
            funnel[v.drop_reason] += 1
            continue
        if job.fingerprint in batch_fp:
            funnel["duplicate"] += 1
            continue
        batch_fp.add(job.fingerprint)
        candidate = Candidate(job, v, age, basis)
        guard = guard_posting(job.description)
        candidate.posting_flags = guard.flags
        if guard.flags:
            funnel["posting_integrity_warning"] += 1
        cands.append(candidate)

    reviewed, reviewer_funnel = review_candidates(cands, cfg, profile)
    funnel.update(reviewer_funnel)
    chosen = select(reviewed, cfg)
    print(f"funnel: {dict(funnel)}  ->  {len(cands)} eligible, {len(reviewed)} reviewer-approved, {len(chosen)} selected")
    if not chosen:
        return chosen

    rows = [report.row(c, cfg, now) for c in chosen]
    subject, body = report.email_text(chosen, cfg, dict(funnel))
    if source_alerts:
        body += "\n\nSource health alerts (zero jobs for 3 runs): " + ", ".join(source_alerts)
    if dry_run:
        print("\n" + subject + "\n" + body)
        return chosen

    from .outputs import mailer, sheet
    digest_key = hashlib.sha1((subject + "|" + "|".join(sorted(c.job.key for c in chosen))).encode()).hexdigest()
    if store.digest_was_sent(digest_key):
        print("digest skipped: identical live run digest was already sent")
        return chosen
    if os.environ.get("GOOGLE_SERVICE_ACCOUNT_JSON") and os.environ.get("SHEET_ID"):
        sheet.append_rows(rows, cfg["sheet_tab"])
    else:
        print("sheet skipped: GOOGLE_SERVICE_ACCOUNT_JSON / SHEET_ID not set")
    email_sent = mailer.send(cfg["email_to"], subject, body)
    store.record_shortlist(chosen, now)
    if email_sent:
        store.mark_digest_sent(digest_key, subject, now)
        store.mark_emitted([c.job.key for c in chosen], now)
    else:
        print("email delivery incomplete: jobs remain retryable; review outputs/draft_email.txt")
    return chosen


def cli():
    p = argparse.ArgumentParser()
    p.add_argument("--config", default="config.yaml")
    p.add_argument("--companies", default="companies.yaml")
    p.add_argument("--dry-run", action="store_true", help="print results, write nothing, send nothing")
    p.add_argument("--check-slugs", action="store_true", help="test every company slug and exit")
    p.add_argument("--applications", action="store_true", help="list tracked applications and exit")
    p.add_argument("--set-status", nargs=2, metavar=("JOB_KEY", "STATUS"),
                   help="update an application lifecycle status")
    p.add_argument("--notes", default="", help="notes used with --set-status")
    a = p.parse_args()
    cfg, companies = load(a.config), load(a.companies)
    if a.applications or a.set_status:
        store = Store(os.environ.get("STATE_DB", cfg["state_db"]))
        if a.applications:
            for row in store.list_applications():
                print(" | ".join(str(row.get(key, "") or "") for key in
                                  ("job_key", "company", "title", "status", "match_score", "notes", "url")))
        if a.set_status:
            job_key, status = a.set_status
            if not store.update_application(job_key, status, a.notes):
                print(f"unknown job key or not shortlisted: {job_key}")
            else:
                print(f"updated {job_key}: {status}")
        return
    if a.check_slugs:
        check_slugs(companies, cfg["fx_to_inr"])
    else:
        run(cfg, companies, dry_run=a.dry_run)


if __name__ == "__main__":
    cli()
