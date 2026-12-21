# Job agent (step 1)

Checks company career boards every hour, keeps only fresh jobs that fit your profile and are open to India,
and sends them to a Google Sheet and your email.

## What it does today
- Pulls jobs from Greenhouse, Lever and Ashby career boards (free, official feeds, direct apply links)
- Hard rules in code: title, India, years of experience, salary floor, freshness
- Remembers what it has seen, so nothing comes twice
- Under 5 hours first; if that gives fewer than 10, it widens to 24h then 72h (never relaxes the other rules)
- Writes a row per job to your Sheet and emails a digest

Coming next: LLM scoring and comments, feedback from your Decision column, ghost-job flags, tailored resumes.

## Setup (about 30 minutes)

1. **Private GitHub repo.** Push this folder to it.
2. **State branch.** The agent saves what it has seen on a branch called `state`. Create it once:
   ```
   git checkout --orphan state
   git rm -rf .
   git commit --allow-empty -m "state"
   git push origin state
   git checkout main
   ```
3. **Google Sheet.** Make a blank Sheet. In Google Cloud, create a project, turn on the Google Sheets API,
   create a service account and download its JSON key. Share the Sheet with the service account's email
   address as Editor.
4. **Gmail app password.** Turn on 2-step verification on navlakhe.17@gmail.com, then create an app password.
5. **Repo secrets** (Settings, Secrets and variables, Actions):
   - `GOOGLE_SERVICE_ACCOUNT_JSON` (whole JSON file contents)
   - `SHEET_ID` (the long id in the Sheet's URL)
   - `GMAIL_USER` (navlakhe.17@gmail.com)
   - `GMAIL_APP_PASSWORD`
6. **Check your company list.** Locally: `pip install -r requirements.txt` then
   `python -m jobagent.main --check-slugs`. Fix or remove anything marked MISSING in `companies.yaml`,
   and add the companies you care about.
7. **First run.** Actions tab, job-agent, Run workflow (leave dry run ticked) and read the log.
   Then run it again with dry run off. After that it runs by itself every hour.

## Reliability features
- Jobs are deduplicated by normalized company, title and location across sources.
- The state database tracks each ATS source and alerts after three consecutive zero-job runs.
- Job descriptions are checked for hidden instructions, invisible characters and hidden HTML links. The guard is informational and never executes text from a posting.
- Identical live digests are sent only once, preventing duplicate email/Sheet output after retries.
- Application lifecycle commands:
  ```bash
  python -m jobagent.main --applications
  python -m jobagent.main --set-status JOB_KEY applied --notes "Submitted"
  ```

## Things to know
- First run is a baseline: jobs with no reliable posted date are remembered but not sent, so you don't get a flood.
  Jobs that carry a real posted date (Lever, Ashby, Greenhouse first-published) are judged by that date.
- Salary floor, years, windows and title words are all in `config.yaml`.
- Hourly runs use roughly 700 to 1500 Actions minutes a month; private repos get 2000 free.
- GitHub can start scheduled runs a few minutes late. That is fine for a 5 hour window.
- `python -m pytest tests` runs the tests. `python -m jobagent.main --dry-run` prints results without sending anything.

## Phase 2 source: SmartRecruiters
- Uses the official public SmartRecruiters Posting API with `destination=PUBLIC`.
- The source is opt-in: add approved company identifiers under `smartrecruiters` in `companies.yaml`.
- No API key is required for public postings.
- The agent never uses login, application, internal, or candidate APIs.
