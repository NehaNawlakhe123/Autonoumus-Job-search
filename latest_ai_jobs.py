from jobagent.main import load
from jobagent.collectors import collect_all

cfg = load("config.yaml")
companies = load("companies.yaml")
jobs, stats = collect_all(companies, cfg["fx_to_inr"])
terms = ("ai engineer", "ml engineer", "machine learning", "artificial intelligence", "llm engineer", "generative ai", "agentic ai", "applied ai")
matched = []
for job in jobs:
    title = job.title.lower()
    if job.posted_at is not None and any(term in title for term in terms):
        matched.append(job)
matched.sort(key=lambda j: j.posted_at, reverse=True)
print(f"collected {len(jobs)} jobs; {len(matched)} have AI/ML-related text")
for i, job in enumerate(matched[:10], 1):
    print(f"{i}. {job.posted_at.isoformat()} | {job.company} | {job.title} | {job.location} | {job.url}")
