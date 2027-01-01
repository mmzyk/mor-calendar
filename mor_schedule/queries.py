"""Schedule selection and grouping shared by all interfaces."""
from collections.abc import Sequence
from dataclasses import dataclass
from datetime import date, timedelta

from .models import Practice
from .settings import CORE_GROUPS


def get_practices_for_date(events: list[Practice], target: date) -> list[Practice]:
    return [e for e in events if e["date"] == target]


def get_all_groups(events: list[Practice]) -> list[str]:
    """Return unique named group names in first-appearance order."""
    seen: set[str] = set()
    groups = []
    for ev in events:
        g = ev["group"]
        if _is_named_group(g) and g not in seen:
            seen.add(g)
            groups.append(g)
    return groups


def get_groups_for_dates(events: list[Practice], dates: "list[date]") -> list[str]:
    """Return unique named group names that have a practice on any of the given dates, in first-appearance order."""
    date_set = set(dates)
    seen: set[str] = set()
    groups = []
    for ev in events:
        if ev["date"] in date_set:
            g = ev["group"]
            if _is_named_group(g) and g not in seen:
                seen.add(g)
                groups.append(g)
    return groups


def get_display_groups(events: list[Practice], dates: "list[date]") -> list[str]:
    """Return the groups to list in the group box for the given week.

    CORE_GROUPS are always included (in canonical order) so year-round training
    groups stay visible even during weeks they have no practice. Any transient
    group with a practice on the given dates is appended in first-appearance
    order. A core group is only omitted if it never appears anywhere in the
    parsed schedule (e.g. it was renamed in the sheet), which keeps stale names
    out of the box.
    """
    core_set = set(CORE_GROUPS)
    known = set(get_all_groups(events))
    display = [g for g in CORE_GROUPS if g in known]
    for g in get_groups_for_dates(events, dates):
        if g not in core_set:
            display.append(g)
    return display


def group_events_by_group(events: list[Practice]) -> list[dict]:
    """Collapse multi-session events so each group appears once with all its sessions."""
    groups = []
    seen: dict[str, dict] = {}
    for ev in events:
        key = ev["group"]
        if key not in seen:
            entry = {"group": key, "sessions": []}
            seen[key] = entry
            groups.append(entry)
        seen[key]["sessions"].append(ev)
    return groups


def _is_named_group(group: str) -> bool:
    return bool(group) and group.lower() != "all swimmers"


@dataclass
class SessionGroup:
    group: str
    sessions: list[Practice]

    @property
    def named(self) -> bool:
        return _is_named_group(self.group)


@dataclass
class DaySchedule:
    date: date
    grouped: list[SessionGroup]
    absent_groups: list[str]

    @property
    def session_count(self) -> int:
        return sum(len(group.sessions) for group in self.grouped)


def day_schedule(events: list[Practice], target: date, groups: Sequence[str] = ()) -> DaySchedule:
    sessions = get_practices_for_date(events, target)
    grouped = [SessionGroup(**entry) for entry in group_events_by_group(sessions)]
    active = {entry.group for entry in grouped}
    absent = [name for name in groups if name not in active] if active else []
    return DaySchedule(target, grouped, absent)


def schedule_window(events: list[Practice], start: date) -> tuple[list[DaySchedule], list[str]]:
    """Include the start date and the following seven days, even on rest days."""
    dates = [start + timedelta(days=i) for i in range(8)]
    groups = get_display_groups(events, dates)
    return [day_schedule(events, day, groups) for day in dates], groups


def select_feed(events: list[Practice], today: date, group: str = "") -> tuple[list[Practice], str]:
    """Retain a week of history and all future sessions in sheet order."""
    cutoff = today - timedelta(days=7)
    key = group.strip().lower()
    selected = [
        event for event in events
        if event["date"] >= cutoff and (not key or event["group"].lower() == key)
    ]
    return selected, selected[0]["group"] if key and selected else ""
