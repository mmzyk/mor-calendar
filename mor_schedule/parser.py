"""Convert the weekly Google Sheets grid into practice records."""
import re
from datetime import date

from .models import Practice
from .parsing import parse_date


# ── Grid-format sheet parsing ─────────────────────────────────────────────────
# The sheet is laid out as a weekly grid, not a flat list, and spans multiple
# years of data appended end-to-end.
#
#   Row type A — week header (two known formats):
#       old: "Jan29-Feb4"    col1: "Mon. 1/29"  col2: "Tues. 1/30"  ...
#       new: "April 6-12"   col1: "Mon. 4/6"   col2: "Tues. 4/7"   ...
#   Row type B — group row:
#       col0: "Senior Elite" col1: "5:00-6:30am RAV"  col2: ""  ...
#   Row type C — continuation / blank col0 (extra Senior Elite PM session)
#   Row type D — blank row — skipped
#
# Columns 1–7 always correspond to Mon–Sun of the current week block.
# The year for each week is resolved per-cell from the day-of-week label.

# Matches week-range labels in several observed formats:
#   no spaces:            "Jan29-Feb4", "April1-7"
#   space after month:    "April 6-12", "March 30-April5", "Sept 29-Oct 5"
#   spaces around dash:   "Aug31 - Sept 6", "Sept 28 - Oct4", "Dec 30 - Jan 5"
#   month omitted on end: "Nov24 - 30"
# Whitespace is allowed on either side of the hyphen/en-dash, and the trailing
# month name is optional (the end day can be a bare number in the same month).
_WEEK_RANGE_RE = re.compile(r"^[A-Za-z]+\s*\d+\s*[-–]\s*[A-Za-z]*\s*\d+$")

# Extracts the M/D portion from day-header cells like "Mon. 1/29" or "Thurs. 2/1"
_DAY_CELL_RE = re.compile(r"\b(\d{1,2}/\d{1,2})\b")

# Matches the day-of-week abbreviation at the start of a column header cell
_DAY_ABBR_RE = re.compile(r"^(Mon|Tues|Wed|Thurs|Fri|Sat|Sun)\.?\s+", re.IGNORECASE)
_WEEKDAY_MAP = {"mon": 0, "tues": 1, "wed": 2, "thurs": 3, "fri": 4, "sat": 5, "sun": 6}


def _extract_year(rows: list[list[str]], fallback_year: int | None = None) -> int:
    """Scan the first few rows for a 4-digit year (e.g. from the title row)."""
    for row in rows[:4]:
        for cell in row:
            m = re.search(r"\b(20\d{2})\b", cell)
            if m:
                return int(m.group(1))
    return fallback_year if fallback_year is not None else date.today().year


def _is_week_header(row: list[str]) -> bool:
    """Return True if col0 looks like a week-range label."""
    return bool(row) and bool(_WEEK_RANGE_RE.match(row[0].strip()))


def _parse_day_cell(cell: str, title_year: int) -> "date | None":
    """
    Parse a day-header cell like 'Mon. 4/6' into a date object.

    The day-of-week abbreviation (Mon., Tues., etc.) is used to find the
    correct year: starting from title_year and searching outward, we return
    the first year where that M/D actually falls on the labeled weekday.
    This handles sheets that span multiple years — each week block resolves
    its own year independently.
    """
    date_m = _DAY_CELL_RE.search(cell)
    if not date_m:
        return None
    month_day = date_m.group(1)

    day_m = _DAY_ABBR_RE.match(cell.strip())
    if not day_m:
        # No day label — fall back to title year
        return parse_date(f"{month_day}/{title_year}")

    expected_weekday = _WEEKDAY_MAP[day_m.group(1).lower()]
    # Search title_year first, then expand outward so the closest year wins
    candidates = [title_year]
    for delta in range(1, 4):
        candidates += [title_year - delta, title_year + delta]
    for y in candidates:
        d = parse_date(f"{month_day}/{y}")
        if d and d.weekday() == expected_weekday:
            return d
    return parse_date(f"{month_day}/{title_year}")


def parse_schedule(rows: list[list[str]], fallback_year: int | None = None) -> list[Practice]:
    """
    Parse the MOR grid-format CSV into a flat list of practice event dicts:
        {date, day_of_week, group, time, location, notes}

    The sheet uses a weekly grid layout:
    - Week header rows (col0 = date range) define the dates for cols 1-7 (Mon-Sun).
    - Group rows (col0 = group name) carry practice times in cols 1-7.
    - Cells containing "No Practice" or blank are skipped.
    """
    if not rows:
        return []

    title_year = _extract_year(rows, fallback_year)
    events: list[Practice] = []
    week_dates: list["date | None"] = []  # dates for cols 1–7 of current week

    last_group = ""

    for row in rows:
        if not any(c.strip() for c in row):
            continue  # blank row

        col0 = row[0].strip()

        if _is_week_header(row):
            # Extract Mon–Sun dates from cols 1–7, resolving each cell's year
            # independently from its day-of-week label.
            week_dates = [_parse_day_cell(row[col], title_year) if col < len(row) else None for col in range(1, 8)]
            continue

        if not week_dates:
            continue  # still in title/metadata rows before first week header

        if not col0:
            if not last_group:
                continue
            group = last_group
        else:
            group = col0
            last_group = col0

        for slot, practice_date in enumerate(week_dates):
            col_idx = slot + 1
            if practice_date is None or col_idx >= len(row):
                continue
            time_val = row[col_idx].strip()
            if not time_val or time_val.lower() == "no practice":
                continue

            events.append(
                {
                    "date": practice_date,
                    "date_raw": practice_date.strftime("%m/%d/%Y").lstrip("0").replace("/0", "/"),
                    "day_of_week": practice_date.strftime("%A"),
                    "group": group,
                    "time": time_val,
                    "location": "",
                    "notes": "",
                }
            )

    return events
