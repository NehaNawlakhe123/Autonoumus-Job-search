from __future__ import annotations

from concurrent.futures import ThreadPoolExecutor

from . import ashby, greenhouse, lever, smartrecruiters

FETCHERS = {
    "greenhouse": greenhouse.fetch,
    "lever": lever.fetch,
    "ashby": ashby.fetch,
    "smartrecruiters": smartrecruiters.fetch,
}


def entries(companies):
    for ats, items in (companies or {}).items():
        if ats not in FETCHERS:
            continue
        for it in items or []:
            if isinstance(it, str):
                it = {"slug": it}
            name = it.get("name") or it["slug"].replace("-", " ").title()
            yield ats, {**it, "name": name}


def collect_all(companies, rates, workers=8):
    """Returns (jobs, stats). A bad slug (404) or a failing site never stops the run."""
    jobs, stats = [], {"ok": 0, "missing": [], "errors": [], "sources": {}, "format_changes": []}

    def work(item):
        ats, e = item
        try:
            return ats, e, FETCHERS[ats](e["slug"], e["name"], rates=rates, region=e.get("region")), None
        except Exception as ex:  # noqa: BLE001 - one site failing must not kill the run
            return ats, e, None, ex

    with ThreadPoolExecutor(workers) as pool:
        for ats, e, res, err in pool.map(work, list(entries(companies))):
            label = f"{ats}/{e['slug']}"
            if err is not None:
                stats["errors"].append(f"{label}: {err}")
                stats["sources"][label] = {"jobs": 0, "status": "error"}
            elif res is None:
                stats["missing"].append(label)
                stats["sources"][label] = {"jobs": 0, "status": "missing"}
            else:
                stats["ok"] += 1
                stats["sources"][label] = {"jobs": len(res), "status": "ok"}
                jobs.extend(res)
    return jobs, stats
