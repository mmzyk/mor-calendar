"""Sheet download and process-local schedule cache."""
import csv
import io
import time
import urllib.request
from typing import NamedTuple

from .models import Practice
from .parser import parse_schedule
from .settings import SHEET_URL

CSV_CACHE_PATH = "schedule_cache.csv"


def fetch_sheet_as_csv(url: str, save_csv: bool = False) -> list[list[str]]:
    """Download the Google Sheet as CSV and return rows as a list of lists."""
    try:
        req = urllib.request.Request(
            url,
            headers={"User-Agent": "Mozilla/5.0 (swim-schedule-app/1.0)"},
        )
        with urllib.request.urlopen(req, timeout=10) as response:
            raw = response.read().decode("utf-8")
        if save_csv:
            with open(CSV_CACHE_PATH, "w", encoding="utf-8") as f:
                f.write(raw)
            print(f"  💾  Saved raw CSV to {CSV_CACHE_PATH}")
        reader = csv.reader(io.StringIO(raw))
        rows = [row for row in reader]
        return rows
    except urllib.error.HTTPError as e:
        raise RuntimeError(f"HTTP error fetching sheet: {e.code} {e.reason}")
    except urllib.error.URLError as e:
        raise RuntimeError(f"Network error: {e.reason}. Make sure you have an internet connection.")


class Snapshot(NamedTuple):
    events: list[Practice]
    fetched_at: float


_cache = Snapshot([], 0.0)


def load_snapshot(max_age_minutes: int = 30, save_csv: bool = False) -> Snapshot:
    """Publish the records and timestamp together only after a successful refresh."""
    global _cache
    current = _cache
    if current.events and time.time() - current.fetched_at < max_age_minutes * 60:
        return current
    rows = fetch_sheet_as_csv(SHEET_URL, save_csv=save_csv)
    refreshed = Snapshot(parse_schedule(rows), time.time())
    _cache = refreshed
    return refreshed


def load_schedule(max_age_minutes: int = 30, save_csv: bool = False) -> list[Practice]:
    return load_snapshot(max_age_minutes, save_csv).events


def get_cache_fetched_at() -> float:
    return _cache.fetched_at
