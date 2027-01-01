import unittest
from copy import deepcopy
from datetime import date

from mor_schedule.parser import parse_schedule
from mor_schedule.queries import (
    get_display_groups, get_groups_for_dates, get_practices_for_date,
    group_events_by_group, schedule_window, select_feed,
)
from mor_schedule.settings import CORE_GROUPS
from tests.fixtures import GRID, TODAY


class TestGetPracticesForDate(unittest.TestCase):
    def setUp(self):
        self.events = [
            {"date": date(2026, 3, 31), "time": "6:00 AM",  "group": "Junior",
             "location": "Pool A", "notes": "", "day_of_week": "Tuesday",   "date_raw": "3/31/2026"},
            {"date": date(2026, 3, 31), "time": "7:30 AM",  "group": "Senior",
             "location": "Pool B", "notes": "", "day_of_week": "Tuesday",   "date_raw": "3/31/2026"},
            {"date": date(2026, 4,  1), "time": "6:00 AM",  "group": "All",
             "location": "Pool A", "notes": "", "day_of_week": "Wednesday", "date_raw": "4/1/2026"},
        ]

    def test_returns_all_sessions_for_day(self):
        result = get_practices_for_date(self.events, date(2026, 3, 31))
        self.assertEqual(len(result), 2)

    def test_returns_single_session(self):
        result = get_practices_for_date(self.events, date(2026, 4, 1))
        self.assertEqual(len(result), 1)
        self.assertEqual(result[0]["group"], "All")

    def test_no_match_returns_empty(self):
        result = get_practices_for_date(self.events, date(2026, 1, 1))
        self.assertEqual(result, [])


class TestGroupEventsByGroup(unittest.TestCase):
    def _ev(self, group, time):
        return {"group": group, "time": time, "location": "", "notes": "",
                "date": date(2026, 4, 6), "date_raw": "4/6/2026", "day_of_week": "Monday"}

    def test_empty_returns_empty(self):
        self.assertEqual(group_events_by_group([]), [])

    def test_single_group_single_session(self):
        events = [self._ev("Senior Elite", "5:00-6:30am")]
        result = group_events_by_group(events)
        self.assertEqual(len(result), 1)
        self.assertEqual(result[0]["group"], "Senior Elite")
        self.assertEqual(len(result[0]["sessions"]), 1)

    def test_single_group_two_sessions_collapsed(self):
        events = [self._ev("Senior Elite", "5:00-6:30am"),
                  self._ev("Senior Elite", "3:30-5:30pm")]
        result = group_events_by_group(events)
        self.assertEqual(len(result), 1)
        self.assertEqual(result[0]["group"], "Senior Elite")
        self.assertEqual(len(result[0]["sessions"]), 2)
        times = [s["time"] for s in result[0]["sessions"]]
        self.assertIn("5:00-6:30am", times)
        self.assertIn("3:30-5:30pm", times)

    def test_two_groups_returned_separately(self):
        events = [self._ev("AG 3", "4:30pm"),
                  self._ev("Senior Elite", "5:00am")]
        result = group_events_by_group(events)
        self.assertEqual(len(result), 2)
        self.assertEqual(result[0]["group"], "AG 3")
        self.assertEqual(result[1]["group"], "Senior Elite")

    def test_mixed_groups_preserves_order_and_collapses_correctly(self):
        events = [self._ev("AG 3", "4:30pm"),
                  self._ev("Senior Elite", "5:00am"),
                  self._ev("Senior Elite", "3:30pm")]
        result = group_events_by_group(events)
        self.assertEqual(len(result), 2)
        self.assertEqual(result[0]["group"], "AG 3")
        self.assertEqual(len(result[0]["sessions"]), 1)
        self.assertEqual(result[1]["group"], "Senior Elite")
        self.assertEqual(len(result[1]["sessions"]), 2)


class TestGetGroupsForDates(unittest.TestCase):
    def _ev(self, group, d):
        return {"group": group, "time": "5:00am", "location": "", "notes": "",
                "date": d, "date_raw": "", "day_of_week": d.strftime("%A")}

    def test_empty_events_returns_empty(self):
        self.assertEqual(get_groups_for_dates([], [date(2026, 4, 6)]), [])

    def test_empty_dates_returns_empty(self):
        events = [self._ev("Senior Elite", date(2026, 4, 6))]
        self.assertEqual(get_groups_for_dates(events, []), [])

    def test_returns_groups_on_matching_dates(self):
        events = [
            self._ev("Senior Elite", date(2026, 4, 6)),
            self._ev("AG 3", date(2026, 4, 7)),
        ]
        result = get_groups_for_dates(events, [date(2026, 4, 6), date(2026, 4, 7)])
        self.assertEqual(result, ["Senior Elite", "AG 3"])

    def test_excludes_groups_outside_date_window(self):
        events = [
            self._ev("Senior Elite", date(2026, 4, 6)),
            self._ev("AG 3", date(2026, 5, 1)),
        ]
        result = get_groups_for_dates(events, [date(2026, 4, 6)])
        self.assertEqual(result, ["Senior Elite"])

    def test_excludes_all_swimmers(self):
        events = [
            self._ev("All Swimmers", date(2026, 4, 6)),
            self._ev("Senior Elite", date(2026, 4, 6)),
        ]
        result = get_groups_for_dates(events, [date(2026, 4, 6)])
        self.assertEqual(result, ["Senior Elite"])

    def test_deduplicates_groups(self):
        events = [
            self._ev("Senior Elite", date(2026, 4, 6)),
            self._ev("Senior Elite", date(2026, 4, 7)),
        ]
        result = get_groups_for_dates(events, [date(2026, 4, 6), date(2026, 4, 7)])
        self.assertEqual(result, ["Senior Elite"])


class TestGetDisplayGroups(unittest.TestCase):
    def _ev(self, group, d):
        return {"group": group, "time": "5:00am", "location": "", "notes": "",
                "date": d, "date_raw": "", "day_of_week": d.strftime("%A")}

    def test_core_groups_shown_even_with_no_practice_this_week(self):
        # Core groups practicing only in a later week are still listed for the
        # current (rest) week, which has no events at all.
        rest_week = [date(2026, 4, 6)]
        events = [self._ev(g, date(2026, 5, 4)) for g in CORE_GROUPS]  # outside week
        result = get_display_groups(events, rest_week)
        self.assertEqual(result, list(CORE_GROUPS))

    def test_core_groups_kept_in_canonical_order(self):
        events = [self._ev(g, date(2026, 4, 6)) for g in reversed(CORE_GROUPS)]
        result = get_display_groups(events, [date(2026, 4, 6)])
        self.assertEqual(result, list(CORE_GROUPS))

    def test_transient_group_appended_only_when_active(self):
        week = [date(2026, 4, 6)]
        events = [self._ev(g, date(2026, 4, 6)) for g in CORE_GROUPS]
        events.append(self._ev("Pre-season Clinic", date(2026, 4, 6)))
        result = get_display_groups(events, week)
        self.assertEqual(result[:len(CORE_GROUPS)], list(CORE_GROUPS))
        self.assertEqual(result[len(CORE_GROUPS):], ["Pre-season Clinic"])

    def test_transient_group_dropped_when_not_active_this_week(self):
        # Pre-season Clinic exists in the data but only in a past week.
        events = [
            self._ev("Senior Elite", date(2026, 4, 6)),
            self._ev("Pre-season Clinic", date(2026, 1, 5)),
        ]
        result = get_display_groups(events, [date(2026, 4, 6)])
        self.assertNotIn("Pre-season Clinic", result)

    def test_transient_group_not_duplicated_if_named_like_core(self):
        # A core group active this week must not be appended a second time.
        events = [self._ev("Senior Elite", date(2026, 4, 6))]
        result = get_display_groups(events, [date(2026, 4, 6)])
        self.assertEqual(result.count("Senior Elite"), 1)

    def test_unknown_core_group_omitted(self):
        # If a core group never appears anywhere in the data (e.g. renamed in the
        # sheet), it is not shown, so stale names don't linger in the box.
        events = [self._ev("Senior Elite", date(2026, 4, 6))]
        result = get_display_groups(events, [date(2026, 4, 6)])
        self.assertEqual(result, ["Senior Elite"])


class TestQueries(unittest.TestCase):
    def test_display_group_order(self):
        _, groups = schedule_window(parse_schedule(GRID), TODAY)
        self.assertEqual(groups, ["Senior Elite", "Senior 3", "Clinic"])

    def test_window_length(self):
        days, _ = schedule_window(parse_schedule(GRID), TODAY)
        self.assertEqual(len(days), 8)

    def test_session_count(self):
        days, _ = schedule_window(parse_schedule(GRID), TODAY)
        self.assertEqual(days[0].session_count, 3)

    def test_unnamed_session(self):
        days, _ = schedule_window(parse_schedule(GRID), TODAY)
        self.assertFalse(days[0].grouped[-1].named)

    def test_absent_groups(self):
        days, _ = schedule_window(parse_schedule(GRID), TODAY)
        self.assertEqual(days[0].absent_groups, ["Senior 3", "Clinic"])

    def test_empty_day_has_no_placeholders(self):
        days, _ = schedule_window(parse_schedule(GRID), TODAY)
        self.assertEqual(days[1].absent_groups, [])

    def test_last_day_included(self):
        days, _ = schedule_window(parse_schedule(GRID), TODAY)
        self.assertEqual(days[-1].grouped[0].group, "Clinic")

    def test_window_preserves_input(self):
        events = parse_schedule(GRID)
        before = deepcopy(events)
        schedule_window(events, TODAY)
        self.assertEqual(events, before)

    def test_feed(self):
        events = parse_schedule(GRID)
        self.assertEqual(select_feed(events, TODAY, " senior ELITE "), (events[1:4], "Senior Elite"))

    def test_unknown_feed_group(self):
        events = parse_schedule(GRID)
        self.assertEqual(select_feed(events, TODAY, "missing"), ([], ""))


class TestWindowOrder(unittest.TestCase):
    def test_outside_occurrence_does_not_set_order(self):
        events = [
            {"group": "Clinic", "date": date(2026, 3, 1)},
            {"group": "Masters", "date": TODAY},
            {"group": "Clinic", "date": TODAY},
        ]
        self.assertEqual(get_groups_for_dates(events, [TODAY]), ["Masters", "Clinic"])
