from jobagent.main import load
from jobagent.collectors import collect_all

cfg = load("config.yaml")
companies = load("companies.yaml")
jobs, stats = collect_all(companies, cfg["fx_to_inr"])
dated = [j for j in jobs if j.posted_at is not None]
dated.sort(key=lambda j: j.posted_at, reverse=True)
print(f"collected {len(jobs)} jobs; {len(dated)} have reliable posting dates")
for i, j in enumerate(dated[:5], 1):
    print(f"{i}. {j.posted_at.isoformat()} | {j.company} | {j.title} | {j.location} | {j.url}")
