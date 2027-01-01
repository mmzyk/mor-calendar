import unittest
from unittest.mock import MagicMock, patch

from mor_schedule import source
from mor_schedule.source import fetch_sheet_as_csv
from mor_schedule.settings import SHEET_URL
from tests.fixtures import GRID


class TestFetchSheetAsCsv(unittest.TestCase):
    def test_parses_csv_response(self):
        fake_csv = "Date,Day,Group,Practice Time,Location,Notes\n3/31/2026,Tuesday,All,6:00 AM,Pool,\n"
        mock_response = MagicMock()
        mock_response.read.return_value = fake_csv.encode("utf-8")
        mock_response.__enter__ = lambda s: s
        mock_response.__exit__ = MagicMock(return_value=False)

        with patch("urllib.request.urlopen", return_value=mock_response):
            rows = fetch_sheet_as_csv(SHEET_URL)

        self.assertEqual(rows[0], ["Date", "Day", "Group", "Practice Time", "Location", "Notes"])
        self.assertEqual(rows[1][0], "3/31/2026")

    def test_http_error_raises(self):
        import urllib.error
        with patch("urllib.request.urlopen", side_effect=urllib.error.HTTPError(
            SHEET_URL, 403, "Forbidden", {}, None
        )):
            with self.assertRaises(RuntimeError):
                fetch_sheet_as_csv(SHEET_URL)

    def test_network_error_raises(self):
        import urllib.error
        with patch("urllib.request.urlopen", side_effect=urllib.error.URLError("unreachable")):
            with self.assertRaises(RuntimeError):
                fetch_sheet_as_csv(SHEET_URL)


class TestSource(unittest.TestCase):
    def setUp(self):
        self.enterContext(patch.object(source, "_cache", source.Snapshot([], 0)))
        self.clock = self.enterContext(patch("mor_schedule.source.time.time", return_value=100))
        self.fetch = self.enterContext(patch.object(source, "fetch_sheet_as_csv", return_value=GRID))

    def test_cache_hit_before_expiration(self):
        first = source.load_snapshot()
        self.clock.return_value = 1899
        self.assertIs(first, source.load_snapshot())
        self.fetch.assert_called_once_with(source.SHEET_URL, save_csv=False)

    def test_refresh_at_expiration(self):
        source.load_snapshot()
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

    def test_no_csv_write_by_default(self):
        with patch("urllib.request.urlopen") as fetch, patch("builtins.open") as file, patch("builtins.print"):
            fetch.return_value.__enter__.return_value.read.return_value = b"a,b\n"
            fetch_sheet_as_csv(source.SHEET_URL)
            file.assert_not_called()

    def test_csv_write_when_requested(self):
        with patch("urllib.request.urlopen") as fetch, patch("builtins.open") as file, patch("builtins.print"):
            fetch.return_value.__enter__.return_value.read.return_value = b"a,b\n"
            fetch_sheet_as_csv(source.SHEET_URL, save_csv=True)
            file.return_value.__enter__.return_value.write.assert_called_once_with("a,b\n")
