import io
import unittest
from contextlib import redirect_stdout
from unittest.mock import patch

import swim_schedule as cli
from tests.fixtures import GRID, TODAY


class TestCLI(unittest.TestCase):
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

    def test_lookup_session_order(self):
        _, output = self.run_cli(["3/9/2026"])
        self.assertLess(output.index("5-6am"), output.index("3-4pm"))

    def test_lookup_suppresses_shared_group_label(self):
        _, output = self.run_cli(["3/9/2026"])
        self.assertNotIn("All Swimmers", output)

    def test_interactive(self):
        code, output = self.run_cli([], answers=["tomorrow", "March 9", ""])
        self.assertEqual(code, 0)
        self.assertIn("Clinic: 10-11am", output)
        self.assertNotIn("Later", output)

    def test_tomorrow_shortcut(self):
        _, output = self.run_cli([], answers=["tomorrow", ""])
        self.assertIn("No practice scheduled", output)

    def test_interactive_missing_year(self):
        _, output = self.run_cli([], answers=["March 9", ""])
        self.assertEqual(output.count("3 practice session(s) found"), 2)

    def assert_cli_error(self, args, rows, message):
        code, output = self.run_cli(args, rows)
        self.assertEqual(code, 1)
        self.assertIn(message, output)

    def test_invalid_date(self):
        self.assert_cli_error(["bad"], GRID, "Could not parse")

    def test_empty_sheet(self):
        self.assert_cli_error([], [], "No practice data")

    def test_no_upcoming_groups(self):
        rows = [["March 2026"], ["March 9-15", "Mon. 3/9"], ["AG 4", "5-6am"]]
        _, output = self.run_cli([], rows, answers=[""])
        self.assertIn("No upcoming practices found in the next 7 days.", output)

    def test_upcoming_shared_session_has_no_group_label(self):
        rows = [["March 2026"], ["March 9-15", "Tues. 3/10"], ["All Swimmers", "Meet"]]
        _, output = self.run_cli([], rows, answers=[""])
        self.assertIn("    Meet\n", output)
        self.assertNotIn("All Swimmers", output)
