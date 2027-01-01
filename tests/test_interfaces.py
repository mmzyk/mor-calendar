"""Exercise the same sheet through each public interface."""
import io
import os
import unittest
from contextlib import redirect_stdout
from datetime import datetime, timezone
from unittest.mock import patch

from icalendar import Calendar

import swim_schedule as cli
import web_app
from tests.fixtures import GRID, TODAY


class TestInterfaces(unittest.TestCase):
    def run_cli(self, args, rows=GRID, answers=()):
        output = io.StringIO()
        with patch("sys.argv", ["swim_schedule.py", *args]), redirect_stdout(output), \
                patch.object(cli, "fetch_sheet_as_csv", return_value=rows), \
                patch.object(cli, "date") as clock, patch("builtins.input", side_effect=answers) as prompt:
            clock.today.return_value = TODAY
            try:
                cli.main()
            except SystemExit as exc:
                return exc.code, output.getvalue()
            if not args:
                prompt.assert_called_with("  Date > ")
        return 0, output.getvalue()

    def test_download_error(self):
        output = io.StringIO()
        with patch("sys.argv", ["swim_schedule.py"]), redirect_stdout(output), \
                patch.object(cli, "fetch_sheet_as_csv", side_effect=RuntimeError("offline")), \
                self.assertRaises(SystemExit) as error:
            cli.main()
        self.assertEqual(error.exception.code, 1)
        self.assertIn("offline", output.getvalue())

    def test_lookup(self):
        code, output = self.run_cli(["3/9/2026"])
        self.assertEqual(code, 0)
        self.assertIn("3 practice session(s) found", output)
        self.assertLess(output.index("5-6am"), output.index("3-4pm"))
        self.assertNotIn("All Swimmers", output)

    def test_interactive(self):
        code, output = self.run_cli([], answers=["tomorrow", "March 9", ""])
        self.assertEqual(code, 0)
        self.assertIn("Clinic: 10-11am", output)
        self.assertNotIn("Later", output)
        self.assertIn("No practice scheduled", output)
        self.assertEqual(output.count("3 practice session(s) found"), 2)

    def test_errors(self):
        for args, rows, message in [(["bad"], GRID, "Could not parse"), ([], [], "No practice data")]:
            code, output = self.run_cli(args, rows)
            self.assertEqual(code, 1)
            self.assertIn(message, output)

    def get(self, path):
        events = cli.parse_schedule(GRID)
        with patch.dict(os.environ, DISPLAY_DATE=TODAY.isoformat()), \
                patch.object(web_app, "load_snapshot", return_value=(events, 0)):
            return web_app.app.test_client().get(path, headers={"X-Forwarded-Proto": "https,http"})

    def test_page(self):
        page = self.get("/").get_data(as_text=True)
        self.assertIn('class="session no-practice-row" data-group="Senior 3"', page)
        self.assertIn('<dl class="session">', page)
        self.assertNotIn('data-group="All Swimmers"', page)
        self.assertIn('data-group="Clinic"', page)
        self.assertNotIn('data-group="Later"', page)
        self.assertIn("https://localhost/schedule.ics", page)

    def test_feed(self):
        response = self.get("/schedule.ics")
        self.assertEqual(response.mimetype, "text/calendar")
        self.assertIn("mor-swim-schedule.ics", response.headers["Content-Disposition"])
        events = Calendar.from_ical(response.data).walk("VEVENT")
        self.assertEqual(len(events), 6)
        self.assertEqual(str(events[0]["uid"]), "2026-03-02-senior-elite-5-6am@mor-swim-schedule")
        self.assertEqual(events[0]["dtstart"].dt, datetime(2026, 3, 2, 10, tzinfo=timezone.utc))
        self.assertEqual(events[1]["dtstart"].dt, datetime(2026, 3, 9, 9, tzinfo=timezone.utc))
        self.assertEqual(events[3]["dtstart"].dt, TODAY)
        self.assertIn("Later", events[-1]["summary"])

    def test_error_responses(self):
        client = web_app.app.test_client()
        for path, mime in [("/", "text/html"), ("/schedule.ics", "text/plain")]:
            with patch.dict(os.environ, DISPLAY_DATE="invalid"), patch.object(web_app, "load_snapshot") as load:
                load.return_value = ([], 0)
                response = client.get(path)
                self.assertEqual((response.status_code, response.mimetype), (500, mime))
                self.assertIn("Configuration error", response.text)
                load.side_effect = RuntimeError("offline")
                response = client.get(path)
                self.assertEqual((response.status_code, response.mimetype), (503, mime))
                self.assertIn("Error fetching schedule: offline", response.text)
