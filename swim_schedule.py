"""
Swim Team Practice Schedule Viewer
Reads the MOR North Raleigh swim team schedule from a public Google Sheet
and tells parents what practice times are today (or any day they choose).
"""

import argparse
import sys
from datetime import date

# Retain the original module's import surface for existing callers.
from mor_schedule.parser import parse_schedule, _extract_year, _is_week_header, _parse_day_cell
from mor_schedule.parsing import normalize, parse_date, parse_lookup, parse_time_range
from mor_schedule.settings import CORE_GROUPS, SHEET_ID, SHEET_URL, TEAM_NAME
from mor_schedule.source import CSV_CACHE_PATH, fetch_sheet_as_csv, get_cache_fetched_at, load_schedule
from mor_schedule.queries import (
    DaySchedule, day_schedule, schedule_window, get_practices_for_date,
    group_events_by_group, get_all_groups, get_groups_for_dates, get_display_groups,
)


def print_header():
    width = 56
    print("=" * width)
    print(f"  🏊  {TEAM_NAME}")
    print(f"      Practice Schedule Viewer")
    print("=" * width)


def print_day_result(events: list[dict], target: date, label: str = ""):
    _print_day(day_schedule(events, target), label)


def _print_day(day: DaySchedule, label: str = ""):
    day_str = day.date.strftime("%A, %B %d, %Y")
    tag = f" ({label})" if label else ""
    print(f"\n📅  {day_str}{tag}")
    print("-" * 56)

    if not day.grouped:
        print("  ✖  No practice scheduled for this day.\n")
        return

    print(f"  ✔  {day.session_count} practice session(s) found:\n")
    for g in day.grouped:
        if g.named:
            print(f"    👥  Group    : {g.group}")
        for ev in g.sessions:
            print(f"    🕐  Time     : {ev['time']}")
            if ev["location"]:
                print(f"    📍  Location : {ev['location']}")
            if ev["notes"]:
                print(f"    📝  Notes    : {ev['notes']}")
        print()


def interactive_mode(events: list[dict]):
    """Let the user keep querying dates until they quit."""
    today = date.today()
    days, _ = schedule_window(events, today)
    _print_day(days[0], label="Today")

    # Show next 7 days summary
    print("─" * 56)
    print("  📆  Upcoming practices (next 7 days):\n")
    found_any = False
    for day in days[1:]:
        if day.grouped:
            found_any = True
            print(f"  {day.date.strftime('%a %b %d')}:")
            for g in day.grouped:
                times = ", ".join(s["time"] for s in g.sessions)
                if g.named:
                    print(f"    {g.group}: {times}")
                else:
                    print(f"    {times}")
    if not found_any:
        print("  No upcoming practices found in the next 7 days.")
    print()

    # Interactive lookup
    print("─" * 56)
    print("  Enter a date to look up (or press Enter to quit).")
    print("  Format examples: 3/25/2026  |  March 25  |  2026-03-25")
    print()

    while True:
        try:
            user_input = input("  Date > ").strip()
        except (EOFError, KeyboardInterrupt):
            print("\n  Goodbye! 🏊")
            break

        if not user_input:
            print("  Goodbye! 🏊")
            break

        target, user_input = parse_lookup(user_input, today)
        if target is None:
            print(f"  ⚠  Couldn't parse '{user_input}'. Try MM/DD/YYYY or 'March 25'.\n")
            continue

        _print_day(day_schedule(events, target))


def main():
    parser = argparse.ArgumentParser(description="MOR Swim Schedule viewer")
    parser.add_argument("date", nargs="?", help="Date to look up (e.g. 3/25/2026)")
    parser.add_argument("--save-csv", action="store_true", help="Save raw CSV to schedule_cache.csv after fetching")
    args = parser.parse_args()

    print_header()
    print(f"\n  Fetching schedule from Google Sheets…")

    try:
        rows = fetch_sheet_as_csv(SHEET_URL, save_csv=args.save_csv)
    except RuntimeError as e:
        print(f"  ✗ {e}")
        sys.exit(1)
    events = parse_schedule(rows)

    if not events:
        print("\n  ⚠  No practice data found in the sheet.")
        print("  The sheet may be formatted differently than expected.")
        print(f"  Sheet URL: {SHEET_URL}")
        sys.exit(1)

    # Find date range
    dates = [e["date"] for e in events]
    print(f"  ✔  Loaded {len(events)} practice session(s)")
    print(f"     covering {min(dates).strftime('%b %d')} – {max(dates).strftime('%b %d, %Y')}\n")

    if args.date:
        target = parse_date(args.date)
        if target is None:
            print(f"  ⚠  Could not parse date argument: '{args.date}'")
            sys.exit(1)
        _print_day(day_schedule(events, target))
    else:
        interactive_mode(events)


if __name__ == "__main__":
    main()
