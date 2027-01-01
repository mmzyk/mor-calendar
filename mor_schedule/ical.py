"""Serialize selected practice sessions for calendar subscribers."""
import re
from datetime import datetime, timedelta, timezone
from zoneinfo import ZoneInfo

from icalendar import Calendar, Event as IcsEvent

from .models import Practice
from .parsing import parse_time_range
from .settings import TEAM_NAME, TEAM_TIMEZONE

_TEAM_ZONE = ZoneInfo(TEAM_TIMEZONE)


def _slug(text: str) -> str:
    return re.sub(r"[^a-z0-9]+", "-", text.lower()).strip("-")


def build_ics(events: list[Practice], group: str = "") -> bytes:
    """Build an iCalendar feed from parsed practice events.

    Times are emitted in UTC (converted from team time per-date, so DST is
    handled correctly). Events whose time string can't be parsed become
    all-day events rather than being dropped. When ``group`` is given, its
    name is appended to the calendar title so a single-group subscription
    is distinguishable in the user's calendar app.
    """
    calname = f"{TEAM_NAME} Practices"
    if group:
        calname += f" - {group}"

    cal = Calendar()
    cal.add("prodid", f"-//{TEAM_NAME}//swim-schedule//EN")
    cal.add("version", "2.0")
    # NAME (RFC 7986) is the standard calendar-name property preferred by
    # newer clients; X-WR-CALNAME is the legacy field older clients read.
    # Emit both to maximize the chance the name is displayed.
    cal.add("name", calname)
    cal.add("x-wr-calname", calname)
    cal.add("x-wr-timezone", TEAM_TIMEZONE)

    for ev in events:
        vevent = IcsEvent()
        # UID must be stable across fetches so calendar clients update
        # events in place instead of duplicating them.
        vevent.add("uid", f"{ev['date'].isoformat()}-{_slug(ev['group'])}-{_slug(ev['time'])}@mor-swim-schedule")
        vevent.add("summary", f"{ev['group']}: {ev['time']}")
        vevent.add("dtstamp", datetime.now(timezone.utc))

        parsed = parse_time_range(ev["time"])
        if parsed:
            start_t, end_t = parsed
            vevent.add("dtstart", datetime.combine(ev["date"], start_t, tzinfo=_TEAM_ZONE).astimezone(timezone.utc))
            vevent.add("dtend", datetime.combine(ev["date"], end_t, tzinfo=_TEAM_ZONE).astimezone(timezone.utc))
        else:
            vevent.add("dtstart", ev["date"])
            vevent.add("dtend", ev["date"] + timedelta(days=1))

        cal.add_component(vevent)

    return cal.to_ical()
