import unittest

from mor_schedule.ical import build_ics
from tests.fixtures import fixture_events


class TestCalendarSerialization(unittest.TestCase):
    def test_timed_event_converts_edt_to_utc(self):
        # 3:30pm Eastern on June 1 is EDT (UTC-4) -> 19:30Z
        body = build_ics(fixture_events()).decode()
        self.assertIn("DTSTART:20260601T193000Z", body)
        self.assertIn("DTEND:20260601T213000Z", body)

    def test_timed_event_converts_est_to_utc(self):
        # 5:00am Eastern on Jan 15 is EST (UTC-5) -> 10:00Z
        body = build_ics(fixture_events()).decode()
        self.assertIn("DTSTART:20260115T100000Z", body)
        self.assertIn("DTEND:20260115T113000Z", body)

    def test_unparseable_time_becomes_all_day_event(self):
        body = build_ics(fixture_events()).decode()
        self.assertIn("DTSTART;VALUE=DATE:20260602", body)

    def test_summary_includes_group_and_time_text(self):
        body = build_ics(fixture_events()).decode()
        self.assertIn("Senior Elite", body)
        self.assertIn("3:30-5:30pm OPT +wts", body)
