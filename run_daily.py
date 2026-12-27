"""
run_daily.py

Single entry point to run the full daily pipeline:
  1. Work out which recent weekdays are missing from the historical store
  2. Download each missing day's combined OI file from NSE
  3. Process it and append to the historical store

It deliberately does NOT fetch only "today": GitHub Actions often starts
scheduled jobs hours late, sometimes after midnight or the next morning. At
that point today's file isn't published yet and the previous day would be
missed for good. Looking back over recent days makes every run catch up on
whatever earlier runs missed.

Intended to be triggered by cron / GitHub Actions scheduled workflow, e.g.:

    0 19 * * 1-5  cd /path/to/OI_Automation && python run_daily.py
"""

import os
import sys
import time
from datetime import datetime, timedelta
from zoneinfo import ZoneInfo

import pandas as pd

from fetch_nse_data import get_session, download_combined_oi
from process_data import HISTORY_PATH, process_and_store

IST = ZoneInfo("Asia/Kolkata")
LOOKBACK_DAYS = 45
DELAY_SECONDS = 1.5


def missing_days(today: datetime, lookback_days: int = LOOKBACK_DAYS) -> list:
    """Weekdays in the lookback window (oldest first, today included) not in history."""
    stored = set()
    if os.path.exists(HISTORY_PATH):
        history = pd.read_csv(HISTORY_PATH, usecols=["Date"], parse_dates=["Date"])
        stored = set(history["Date"].dt.date)

    days = [today - timedelta(days=i) for i in range(lookback_days, -1, -1)]
    return [d for d in days if d.weekday() < 5 and d.date() not in stored]


def main() -> int:
    # NSE dates are Indian dates; GitHub's servers run on UTC.
    days = missing_days(datetime.now(IST))
    if not days:
        print("[info] History is already up to date")
        return 0

    print("[info] Days to check: " + ", ".join(d.strftime("%d-%b-%Y") for d in days))
    session = get_session()
    added, failed = 0, 0

    for i, day in enumerate(days):
        if i:
            time.sleep(DELAY_SECONDS)
        try:
            csv_path = download_combined_oi(day, session=session)
            if csv_path is None:
                continue  # market holiday, or today's file isn't out yet
            process_and_store(csv_path)
            added += 1
        except Exception as e:
            # Keep going: one bad day shouldn't block the others.
            print(f"[error] {day.strftime('%d-%b-%Y')}: {e}")
            failed += 1

    print(f"[info] Done: {added} day(s) added, {failed} failed")
    return 1 if failed else 0


if __name__ == "__main__":
    sys.exit(main())
