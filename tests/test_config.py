"""Configuration precedence, validation and application wiring."""
import os
import runpy
import subprocess
import sys
import tempfile
import unittest
from datetime import date
from pathlib import Path
from unittest.mock import patch

from mor_schedule import config, settings


class TestConfig(unittest.TestCase):
    def setUp(self):
        self.enterContext(patch.dict(os.environ, clear=True))
        folder = self.enterContext(tempfile.TemporaryDirectory())
        self.path = Path(folder) / "team.toml"
        self.enterContext(patch.object(config, "DEFAULT_FILE", self.path))

    def test_missing_default_file_uses_python_defaults(self):
        cfg = config.load_config()
        self.assertEqual(cfg.text("team.name", "TEAM_NAME", "Home"), "Home")
        self.assertEqual(cfg.groups(["Senior"]), ["Senior"])

    def test_selected_file_replaces_default(self):
        self.path.write_text('[team]\nname = "Default"')
        other = self.path.with_name("other.toml")
        other.write_text('[team]\nname = "Other"')
        os.environ["CONFIG_FILE"] = str(other)
        self.assertEqual(config.load_config().text("team.name", "TEAM_NAME", "Home"), "Other")

    def test_explicit_missing_file_reports_path(self):
        os.environ["CONFIG_FILE"] = str(self.path)
        with self.assertRaisesRegex(ValueError, "team.toml"):
            config.load_config()

    def test_invalid_toml_reports_path(self):
        self.path.write_text("[broken")
        with self.assertRaisesRegex(ValueError, "team.toml"):
            config.load_config()

    def test_expected_table(self):
        self.path.write_text('team = "Home"')
        with self.assertRaisesRegex(ValueError, "team"):
            config.load_config().timezone()

    def test_empty_team_name_rejected(self):
        os.environ["TEAM_NAME"] = " "
        with self.assertRaisesRegex(ValueError, "TEAM_NAME"):
            config.load_config().text("team.name", "TEAM_NAME", "Home")

    def test_group_order_and_override(self):
        self.path.write_text('[groups]\ncore = ["Junior", "Senior"]')
        cfg = config.load_config()
        self.assertEqual(cfg.groups([]), ["Junior", "Senior"])
        os.environ["CORE_GROUPS"] = "Senior Elite, AG 4"
        self.assertEqual(cfg.groups([]), ["Senior Elite", "AG 4"])
        os.environ["CORE_GROUPS"] = ""
        self.assertEqual(cfg.groups(["AG 4"]), [])

    def test_bad_group_names(self):
        for groups in ("AG 4", [3], [" "], ["Senior", ""]):
            with self.subTest(groups=groups), self.assertRaisesRegex(ValueError, "CORE_GROUPS"):
                config.Config({"groups": {"core": groups}}).groups([])

    def test_invalid_timezone(self):
        os.environ["TEAM_TIMEZONE"] = "Missing/Zone"
        with self.assertRaisesRegex(ValueError, "TEAM_TIMEZONE"):
            config.load_config().timezone()

    def test_boolean_overrides(self):
        cfg = config.Config({"cache": {"save_csv": True}})
        for value in ("1", "YES", "true", "no", "false", "0", "", "off"):
            os.environ["SAVE_CSV"] = value
            self.assertEqual(cfg.boolean("cache.save_csv", "SAVE_CSV", False), value in ("1", "YES", "true"))

    def test_banner_override_can_enable_or_disable(self):
        cfg = config.Config({})
        for value, enabled in (("yes", True), ("false", False)):
            os.environ["SHOW_BANNER"] = value
            self.assertEqual(cfg.boolean("banner.enabled", "SHOW_BANNER", not enabled), enabled)

    def test_invalid_boolean(self):
        for value in ("maybe", 2):
            with self.subTest(value=value), self.assertRaisesRegex(ValueError, "SHOW_BANNER"):
                config.Config({"banner": {"enabled": value}}).boolean("banner.enabled", "SHOW_BANNER", False)

    def test_integer_limits(self):
        for value in (-1, True, 2.5, "abc", 65536):
            with self.subTest(value=value), self.assertRaisesRegex(ValueError, "PORT"):
                config.Config({"server": {"port": value}}).integer("server.port", "PORT", 8080, maximum=65535)

    def test_invalid_navigation(self):
        for url in ("javascript:alert(1)", "/relative", "https://"):
            os.environ["TEAM_WEBSITE"] = url
            with self.assertRaisesRegex(ValueError, "TEAM_WEBSITE"):
                config.load_config().navigation_url("team_website", "https://example.org")

    def test_display_date_can_be_cleared(self):
        cfg = config.Config({"display": {"date": date(2026, 3, 9)}})
        self.assertEqual(cfg.display_date(), "2026-03-09")
        os.environ["DISPLAY_DATE"] = ""
        self.assertEqual(cfg.display_date(), "")

    def test_invalid_date_type(self):
        with self.assertRaisesRegex(ValueError, "DISPLAY_DATE"):
            config.Config({"display": {"date": 23}}).display_date()

    def test_team_settings_ignore_web_configuration(self):
        self.path.write_text('[team]\nname = "Home"\ntimezone = "UTC"\nsheet_id = "test-id"')
        os.environ.update(TEAM_NAME="Away", CACHE_TTL_MINUTES="invalid", PORT="invalid")
        # Execute in a fresh namespace without mutating the imported settings.
        values = runpy.run_path(settings.__file__, run_name="mor_schedule.test_settings")
        self.assertEqual(values["TEAM_NAME"], "Away")
        self.assertEqual(values["TEAM_TIMEZONE"], "UTC")
        self.assertEqual(values["SHEET_PAGE_URL"], "https://docs.google.com/spreadsheets/d/test-id")
        self.assertTrue(values["SHEET_URL"].endswith("/export?format=csv&id=test-id"))

    def test_web_settings_use_independent_overrides(self):
        from mor_schedule import web_settings
        self.path.write_text("""
[cache]
ttl_minutes = 12
save_csv = true
[banner]
enabled = true
message = "Hello"
[navigation]
team_website = "https://example.org"
[server]
port = 9001
[display]
date = 2026-03-09
""")
        os.environ.update(CACHE_TTL_MINUTES="0", BANNER_TEXT="Updated", RALEIGH_URL="https://example.org/r")
        with patch.object(settings, "CONFIG", config.load_config()):
            values = runpy.run_path(web_settings.__file__, run_name="mor_schedule.test_web_settings")
        self.assertEqual(values["CACHE_TTL_MINUTES"], 0)
        self.assertTrue(values["SAVE_CSV"])
        self.assertTrue(values["SHOW_BANNER"])
        self.assertEqual(values["BANNER_TEXT"], "Updated")
        self.assertEqual(values["NAVIGATION"]["team_website"], "https://example.org")
        self.assertEqual(values["NAVIGATION"]["raleigh_url"], "https://example.org/r")
        self.assertEqual(values["server_port"](), 9001)
        self.assertEqual(values["display_date_override"](), "2026-03-09")

    def test_fresh_process_renders_configured_page_and_feed(self):
        self.path.write_text("""
[team]
name = "Test Team"
timezone = "UTC"
[display]
date = 2026-03-09
[banner]
enabled = true
message = "Original"
""")
        # A fresh interpreter imports the same startup settings as a server worker.
        program = """
from unittest.mock import patch
from mor_schedule.parser import parse_schedule
from tests.fixtures import GRID
from web_app import app
with patch("web_app.load_snapshot", return_value=(parse_schedule(GRID), 1)):
    client = app.test_client()
    print(client.get("/").text)
    print(client.get("/schedule.ics?group=Senior+Elite").text)
"""
        output = subprocess.check_output(
            [sys.executable, "-c", program],
            cwd=Path(__file__).resolve().parents[1],
            env={"CONFIG_FILE": str(self.path), "BANNER_TEXT": "Updated message"},
            text=True,
        )
        self.assertIn("Test Team - Practice Schedule", output)
        self.assertIn("Updated message", output)
        self.assertIn("12:00 AM UTC", output)
        self.assertIn("Test Team Practices - Senior Elite", output)
        self.assertIn("DTSTART:20260309T050000Z", output)
