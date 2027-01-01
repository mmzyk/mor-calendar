import unittest
from copy import deepcopy

from mor_schedule.queries import schedule_window, select_feed
from tests.fixtures import GRID, TODAY
from mor_schedule.parser import parse_schedule


class TestQueries(unittest.TestCase):
    def test_window(self):
        events = parse_schedule(GRID)
        before = deepcopy(events)
        days, groups = schedule_window(events, TODAY)
        self.assertEqual(groups, ["Senior Elite", "Senior 3", "Clinic"])
        self.assertEqual(len(days), 8)
        self.assertEqual(days[0].session_count, 3)
        self.assertFalse(days[0].grouped[-1].named)
        self.assertEqual(days[0].absent_groups, ["Senior 3", "Clinic"])
        self.assertEqual(days[1].absent_groups, [])
        self.assertEqual(days[-1].grouped[0].group, "Clinic")
        self.assertEqual(events, before)

    def test_feed(self):
        events = parse_schedule(GRID)
        self.assertEqual(select_feed(events, TODAY, " senior ELITE "), (events[1:4], "Senior Elite"))
        self.assertEqual(select_feed(events, TODAY, "missing"), ([], ""))
