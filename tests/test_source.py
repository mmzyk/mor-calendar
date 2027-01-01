import unittest
from unittest.mock import patch

from mor_schedule import source
from mor_schedule.source import fetch_sheet_as_csv
from tests.fixtures import GRID


class TestSource(unittest.TestCase):
    def setUp(self):
        self.enterContext(patch.object(source, "_cache", source.Snapshot([], 0)))
        self.clock = self.enterContext(patch("mor_schedule.source.time.time", return_value=100))
        self.fetch = self.enterContext(patch.object(source, "fetch_sheet_as_csv", return_value=GRID))

    def test_expiration(self):
        first = source.load_snapshot()
        self.clock.return_value = 1899
        self.assertIs(first, source.load_snapshot())
        self.fetch.assert_called_once_with(source.SHEET_URL, save_csv=False)
        self.clock.return_value = 1900
        self.assertEqual(source.load_snapshot(save_csv=True).fetched_at, 1900)
        self.fetch.assert_called_with(source.SHEET_URL, save_csv=True)

    def test_empty_results_are_retried(self):
        self.fetch.return_value = []
        source.load_snapshot()
        source.load_snapshot()
        self.assertEqual(self.fetch.call_count, 2)

    def test_failed_refresh(self):
        first = source.load_snapshot()
        self.clock.return_value = 401
        self.fetch.side_effect = RuntimeError("offline")
        with self.assertRaises(RuntimeError):
            source.load_snapshot(max_age_minutes=5)
        self.assertEqual(source.get_cache_fetched_at(), first.fetched_at)
        self.assertIs(source.load_schedule(), first.events)

    def test_optional_csv(self):
        with patch("urllib.request.urlopen") as fetch, patch("builtins.open") as file, patch("builtins.print"):
            fetch.return_value.__enter__.return_value.read.return_value = b"a,b\n"
            fetch_sheet_as_csv(source.SHEET_URL)
            file.assert_not_called()
            fetch_sheet_as_csv(source.SHEET_URL, save_csv=True)
            file.return_value.__enter__.return_value.write.assert_called_once_with("a,b\n")
