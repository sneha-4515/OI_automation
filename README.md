# NSE MWPL Tracker Dashboard

Automatically tracks NSE's daily "Market Wide Position Limit" (MWPL) data,
computes % utilization for each symbol, and visualizes which stocks are
approaching or in the F&O ban period (>=95% of MWPL).

## Project structure

```
OI_Automation/
├── data/
│   ├── raw/              # daily downloaded zip/csv files land here
│   └── processed/        # mwpl_history.csv — the growing, de-duplicated dataset
├── fetch_nse_data.py     # downloads + extracts the daily NSE zip
├── process_data.py       # computes OI%/FutOI% of MWPL, appends to history
├── run_daily.py          # chains fetch -> process for any missing recent day (use this for cron)
├── backfill_data.py      # fetches & processes a RANGE of past days at once
├── dashboard.py          # Streamlit app
├── requirements.txt
└── README.md
```

## Setup

```bash
python -m venv venv
source venv/bin/activate        # Windows: venv\Scripts\activate
pip install -r requirements.txt
```

## Running manually

```bash
# Step 1: fetch + process every recent day that is missing (today included)
python run_daily.py

# Step 2: launch the dashboard
streamlit run dashboard.py
```

## Getting previous days' data (backfill)

`run_daily.py` automatically catches up on any weekday missing from the last
45 days. If you want history from further back, use `backfill_data.py`
instead — it loops over a date range, downloading and processing each day.

```bash
# Backfill the last 30 days (default)
python backfill_data.py

# Backfill the last 90 days
python backfill_data.py --days 90

# Backfill a specific date range
python backfill_data.py --start 01-01-2025 --end 31-01-2025
```

It automatically skips weekends, skips days already downloaded (safe to
re-run/interrupt), and waits a bit between requests so it doesn't hammer
NSE's servers. Note: NSE's public archive usually only keeps a limited
window of past files (commonly around a year), so very old dates may
simply come back empty — that's expected.

Once backfilled, everything (weekend skips, holidays, dedup) just feeds
into the same `data/processed/mwpl_history.csv` that `dashboard.py` reads,
so all the historical charts fill in automatically.

## Sharing the dashboard with someone non-technical (one link, always up to date)

The goal: your friend gets a single URL. He opens it in a browser, sees
today's data, and it's already updated the next day — no installs, no
Python, no terminal.

This works by combining two free services:
- **GitHub Actions** — runs `run_daily.py` on a schedule and pushes the new
  data into your repo automatically.
- **Streamlit Community Cloud** — hosts `dashboard.py` and reloads it
  automatically whenever your repo changes.

### One-time setup (you do this once)

1. **Put this project on GitHub.**
   - Create a free account at github.com if you don't have one.
   - Create a new repository (e.g. `nse-mwpl-dashboard`), then push this
     folder to it (or use GitHub Desktop if you prefer not to use the
     command line):
     ```bash
     git init
     git add .
     git commit -m "Initial commit"
     git branch -M main
     git remote add origin https://github.com/<your-username>/<repo-name>.git
     git push -u origin main
     ```
   - The `.github/workflows/daily.yml` file is already included — GitHub
     will pick it up automatically once pushed. It runs on weekdays at
     7:00 PM IST, and again the next morning at 8:17 AM IST (GitHub can
     start scheduled jobs hours late), and commits the day's new data back to your repo.
   - You can trigger it manually any time from your repo's **Actions**
     tab → "Daily NSE MWPL Fetch" → **Run workflow** (useful to test it
     works, or to run it right after pushing).

2. **Deploy the dashboard on Streamlit Community Cloud.**
   - Go to share.streamlit.io and sign in with your GitHub account.
   - Click **New app**, pick your repo/branch, and set the main file
     path to `dashboard.py`.
   - Click **Deploy**. You'll get a public URL that looks like
     `https://<something>.streamlit.app`.

3. **Send that URL to your friend.** That's it — nothing else to install
   on his side. Every weekday evening, GitHub Actions fetches the new
   data and pushes it; Streamlit Cloud picks up the change and the page
   he already has open (or reloads) shows the new day's numbers.

### If you'd rather not use GitHub Actions

**Option A — cron (self-hosting on your own machine or a VPS):** keep
your own PC/server running, and have cron trigger the fetch instead of
GitHub Actions:

```cron
0 19 * * 1-5 cd /path/to/OI_Automation && /path/to/venv/bin/python run_daily.py
```

You'd then also need to run `streamlit run dashboard.py` on a machine
your friend can reach (e.g. via a tool like ngrok, or hosting it
yourself) — GitHub Actions + Streamlit Cloud avoids all of this since
nothing needs to run on your own computer.

## Notes / things to verify before relying on this

- **Zip URL:** the URL pattern in `fetch_nse_data.py`
  (`ZIP_URL_TEMPLATE`) is based on NSE's known archive path structure. NSE
  occasionally reorganizes its archive URLs — if a download starts
  failing, open the sec-ban page in a browser, right-click the "Combined
  open interest across exchanges (.zip)" link, copy its address, and
  update the template.
- **Anti-bot protection:** NSE requires a warmed-up session (cookies from
  visiting the homepage first) or requests get a 403. This is handled in
  `get_session()`, but NSE has tightened this before (e.g. requiring
  additional headers or occasionally CAPTCHAs) — if downloads start
  failing outright, you may need a headless-browser fallback (e.g.
  Playwright) instead of plain `requests`.
- **Market holidays/weekends:** NSE won't publish a file — both
  `run_daily.py` and `backfill_data.py` already handle this gracefully
  (skip, no error).
- **GitHub Actions on a free/public repo:** works fine on the free tier.
  If your repo is private, GitHub Actions free minutes are limited per
  month — a few minutes/day for this job is well within that, but worth
  knowing.
