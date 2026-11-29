"""Fetch a compact run history from intervals.icu and save it to data/processed/run_history_{date}.json.

The file is an intermediate input for analyze_week.py and the consolidation
step; it is not part of the coach dataset.
"""

import json
import os
import sys
from datetime import date, timedelta
from pathlib import Path

# Allow running the script directly without installing the package
sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "src"))

from intervals_icu.client import get_run_history_activities
from intervals_icu.config import API_KEY, ATHLETE_ID
from intervals_icu.running import run_history_days

_DEFAULT_PROCESSED_DIR = Path(__file__).resolve().parents[1] / "data" / "processed"
OUTPUT_DIR = Path(os.environ.get("INTERVALS_PROCESSED_DIR", str(_DEFAULT_PROCESSED_DIR)))

# get_activities.py fetches from Monday of the previous week, so raw
# activities can be up to 13 days old regardless of LOOKBACK_DAYS.
_RAW_ACTIVITY_WINDOW_DAYS = 14


def _lookback_days() -> int:
    raw = os.environ.get("LOOKBACK_DAYS", "7")
    try:
        value = int(raw)
    except ValueError:
        return 7
    return value if value >= 1 else 7


def main() -> None:
    if not API_KEY:
        print("Error: INTERVALS_API_KEY is not set. Copy .env.example to .env and fill in your key.")
        sys.exit(1)
    if not ATHLETE_ID:
        print("Error: ATHLETE_ID is not set. Copy .env.example to .env and fill in your athlete ID.")
        sys.exit(1)

    today = date.today()
    history_days = run_history_days(max(_lookback_days(), _RAW_ACTIVITY_WINDOW_DAYS))
    oldest = today - timedelta(days=history_days)
    runs = get_run_history_activities(
        API_KEY, ATHLETE_ID, oldest.isoformat(), today.isoformat()
    )

    OUTPUT_DIR.mkdir(parents=True, exist_ok=True)
    output_file = OUTPUT_DIR / f"run_history_{today.isoformat()}.json"
    output_file.write_text(json.dumps(runs, indent=2))

    print(f"Saved {len(runs)} runs since {oldest.isoformat()} to {output_file}")


if __name__ == "__main__":
    main()
