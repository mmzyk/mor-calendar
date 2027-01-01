"""Tests for web_app.py"""
import os
import unittest
from datetime import date, datetime, timezone
from unittest.mock import patch
from zoneinfo import ZoneInfo

from icalendar import Calendar

import web_app
from mor_schedule.parser import parse_schedule
from tests.fixtures import GRID, TODAY, fixture_events


def linked_asset(html, path):
    """Inspect the resource the rendered page links to, using Flask's static route."""
    if f'"{path}"' not in html:
        raise AssertionError(f"Page did not reference {path}")
    with web_app.app.test_client().get(path) as response:
        if response.status_code != 200:
            raise AssertionError(f"{path} returned {response.status_code}")
        return response.get_data(as_text=True)


class TestResolveDisplayDate(unittest.TestCase):

    def _call(self):
        from web_app import _resolve_display_date
        return _resolve_display_date()

    def test_uses_eastern_timezone(self):
        # 1:00 AM UTC on June 2 is 9:00 PM EDT on June 1 (UTC-4 in summer).
        # A UTC-based implementation would return June 2; Eastern must return June 1.
        eastern_dt = datetime(2026, 6, 1, 21, 0, 0, tzinfo=ZoneInfo("America/New_York"))
        with patch.dict(os.environ, {"DISPLAY_DATE": ""}):
            with patch("web_app.datetime") as mock_dt:
                mock_dt.now.return_value = eastern_dt
                result = self._call()
        mock_dt.now.assert_called_once_with(ZoneInfo("America/New_York"))
        self.assertEqual(result, date(2026, 6, 1))

    def test_display_date_env_overrides_clock(self):
        with patch.dict(os.environ, {"DISPLAY_DATE": "2026-01-15"}):
            result = self._call()
        self.assertEqual(result, date(2026, 1, 15))

    def test_invalid_display_date_raises(self):
        with patch.dict(os.environ, {"DISPLAY_DATE": "not-a-date"}):
            with self.assertRaises(ValueError):
                self._call()


class TestScheduleIcsRoute(unittest.TestCase):

    def setUp(self):
        from web_app import app
        self.client = app.test_client()

    def _get(self, path="/schedule.ics", events=None):
        if events is None:
            events = fixture_events()
        # Pin "today" before all fixture dates so no fixture event is stale.
        with patch.dict(os.environ, {"DISPLAY_DATE": "2026-01-01"}):
            with patch("web_app.load_snapshot", return_value=(events, 0)):
                return self.client.get(path)

    def test_returns_valid_calendar_content_type(self):
        resp = self._get()
        self.assertEqual(resp.status_code, 200)
        self.assertIn("text/calendar", resp.content_type)
        body = resp.get_data(as_text=True)
        self.assertIn("BEGIN:VCALENDAR", body)
        self.assertIn("END:VCALENDAR", body)

    def test_output_round_trips_through_icalendar_parser(self):
        resp = self._get()
        cal = Calendar.from_ical(resp.get_data(as_text=True))
        vevents = [c for c in cal.walk("VEVENT")]
        self.assertEqual(len(vevents), 3)

    def test_group_filter_is_case_insensitive(self):
        body = self._get("/schedule.ics?group=senior+elite").get_data(as_text=True)
        self.assertIn("Senior Elite", body)
        self.assertNotIn("AG 4", body)
        self.assertNotIn("Senior 1", body)

    def test_unknown_group_returns_empty_calendar(self):
        resp = self._get("/schedule.ics?group=Nonexistent")
        self.assertEqual(resp.status_code, 200)
        self.assertNotIn("BEGIN:VEVENT", resp.get_data(as_text=True))

    def _calname(self, path="/schedule.ics"):
        cal = Calendar.from_ical(self._get(path).get_data(as_text=True))
        return str(cal.get("x-wr-calname"))

    def test_all_groups_feed_title_has_all_groups_suffix(self):
        # The all-groups feed uses an explicit "All Groups" suffix so it
        # matches the naming style of the per-group feeds.
        self.assertEqual(self._calname(), "MOR North Raleigh Swim Team Practices - All Groups")

    def test_group_feed_title_reflects_group_name(self):
        self.assertEqual(
            self._calname("/schedule.ics?group=Senior+Elite"),
            "MOR North Raleigh Swim Team Practices - Senior Elite",
        )

    def test_group_feed_title_uses_canonical_group_casing(self):
        # Query casing differs; title should use the group's real name.
        self.assertEqual(
            self._calname("/schedule.ics?group=senior+elite"),
            "MOR North Raleigh Swim Team Practices - Senior Elite",
        )

    def _name(self, path="/schedule.ics"):
        # RFC 7986 NAME property, preferred by newer calendar clients.
        cal = Calendar.from_ical(self._get(path).get_data(as_text=True))
        return str(cal.get("name"))

    def test_rfc7986_name_matches_calname_for_all_groups(self):
        self.assertEqual(self._name(), self._calname())
        self.assertEqual(self._name(), "MOR North Raleigh Swim Team Practices - All Groups")

    def test_rfc7986_name_reflects_group_and_matches_calname(self):
        path = "/schedule.ics?group=Senior+Elite"
        self.assertEqual(self._name(path), self._calname(path))
        self.assertEqual(self._name(path), "MOR North Raleigh Swim Team Practices - Senior Elite")

    def test_uids_are_stable_across_requests(self):
        def uids(body):
            return sorted(line for line in body.splitlines() if line.startswith("UID"))
        first = uids(self._get().get_data(as_text=True))
        second = uids(self._get().get_data(as_text=True))
        self.assertEqual(len(first), 3)
        self.assertEqual(first, second)

    def test_feed_omits_events_older_than_a_week(self):
        # The sheet retains past seasons; without pruning, the feed bloats
        # past what calendar apps accept. Events > 7 days old must be dropped.
        old = {
            "date": date(2024, 1, 5),
            "date_raw": "1/5/2024",
            "day_of_week": "Friday",
            "group": "Senior Elite",
            "time": "5:00-6:30am RAV",
            "location": "",
            "notes": "",
        }
        body = self._get(events=fixture_events() + [old]).get_data(as_text=True)
        self.assertNotIn("2024-01-05", body)
        self.assertIn("2026-06-01", body)  # current events still present

    def test_fetch_failure_returns_503(self):
        with patch("web_app.load_snapshot", side_effect=RuntimeError("boom")):
            resp = self.client.get("/schedule.ics")
        self.assertEqual(resp.status_code, 503)


class TestIndexAdvertisesCalendarFeed(unittest.TestCase):
    """The home page must tell parents how to subscribe to the feed."""

    def _get_index(self):
        from web_app import app
        with patch("web_app.load_snapshot", return_value=(fixture_events(), 0)):
            with patch.dict(os.environ, {"DISPLAY_DATE": "2026-06-01"}):
                return app.test_client().get("/")

    def test_index_links_to_ics_feed_with_instructions(self):
        resp = self._get_index()
        self.assertEqual(resp.status_code, 200)
        body = resp.get_data(as_text=True)
        self.assertIn("/schedule.ics", body)
        self.assertIn("Google Calendar", body)
        self.assertIn("Apple Calendar", body)
        self.assertIn("Outlook", body)

    def test_index_offers_per_group_feed_urls(self):
        body = self._get_index().get_data(as_text=True)
        self.assertIn("group=Senior+Elite", body)

    def test_every_feed_url_has_a_matching_copy_button(self):
        import re
        body = self._get_index().get_data(as_text=True)
        url_ids = set(re.findall(r'<code class="ics-url" id="([^"]+)"', body))
        copy_targets = set(re.findall(r'class="copy-btn"[^>]*data-copy-target="([^"]+)"', body))
        self.assertGreaterEqual(len(url_ids), 2)  # at least the all-groups feed + one group feed
        self.assertEqual(url_ids, copy_targets)

    def test_copy_buttons_are_real_buttons_with_labels(self):
        import re
        body = self._get_index().get_data(as_text=True)
        buttons = re.findall(r'<button[^>]*class="copy-btn"[^>]*>', body)
        self.assertTrue(buttons)
        for btn in buttons:
            self.assertIn('type="button"', btn)
            self.assertIn("aria-label=", btn)

    def test_copy_status_live_region_present(self):
        body = self._get_index().get_data(as_text=True)
        self.assertIn('id="copy-status"', body)
        self.assertIn('aria-live="polite"', body)

    def test_every_feed_url_has_a_matching_webcal_link(self):
        import re
        body = self._get_index().get_data(as_text=True)
        url_ids = set(re.findall(r'<code class="ics-url" id="([^"]+)"', body))
        webcal_hrefs = re.findall(r'href="(webcal://[^"]+)"', body)
        self.assertEqual(len(webcal_hrefs), len(url_ids))
        self.assertTrue(any("group=Senior+Elite" in h for h in webcal_hrefs))

    def test_webcal_link_swaps_scheme_not_rest_of_url(self):
        body = self._get_index().get_data(as_text=True)
        self.assertIn("webcal://localhost/schedule.ics", body)


class TestCollapsibleSections(unittest.TestCase):
    """Today, Upcoming, and the calendar-feed section must each be a
    native <details> the user can collapse, with state persisted client-side."""

    def _get_index(self):
        from web_app import app
        with patch("web_app.load_snapshot", return_value=(fixture_events(), 0)):
            with patch.dict(os.environ, {"DISPLAY_DATE": "2026-06-01"}):
                return app.test_client().get("/")

    def test_each_major_section_is_an_open_details_element(self):
        import re
        body = self._get_index().get_data(as_text=True)
        for section_id in ("section-today", "section-upcoming", "section-calendar"):
            pattern = rf'<details id="{section_id}" class="section-toggle" open>'
            self.assertRegex(body, pattern, f"{section_id} is not a collapsible <details> section")

    def test_section_titles_are_real_headings_outside_summary(self):
        # A <summary> has a button role, whose descendants are presentational,
        # so a heading inside it is not exposed for heading navigation. The
        # real <h2>s must live outside the <summary>; the visible clickable
        # title inside the summary is a non-heading .section-title span.
        body = self._get_index().get_data(as_text=True)
        self.assertRegex(body, r'<h2[^>]*id="schedule"[^>]*>\s*Today')
        self.assertRegex(body, r'<h2[^>]*id="calendar"[^>]*>')
        self.assertNotRegex(body, r'<summary><h2')
        self.assertIn('class="section-title"', body)

    def test_skip_link_target_is_focusable(self):
        # The skip link points at #schedule; that target needs tabindex="-1"
        # so activating the link reliably moves keyboard focus to it.
        body = self._get_index().get_data(as_text=True)
        self.assertRegex(body, r'<h2[^>]*id="schedule"[^>]*tabindex="-1"')

    def test_details_tags_are_balanced(self):
        body = self._get_index().get_data(as_text=True)
        self.assertEqual(body.count("<details"), body.count("</details>"))

    def test_js_persists_section_open_state_via_toggle_event(self):
        body = self._get_index().get_data(as_text=True)
        body = linked_asset(body, "/static/js/schedule.js")
        self.assertIn("section-toggle", body)
        self.assertIn("addEventListener('toggle'", body)

    def test_section_toggle_marker_is_placed_at_end_of_header_line(self):
        body = self._get_index().get_data(as_text=True)
        body = linked_asset(body, "/static/css/schedule.css")
        # The default <summary> marker renders before block content, pushing
        # it above the heading. Suppressing it and laying the header out as
        # a flex row (marker as a trailing ::after) puts the marker at the
        # end of the same line as the heading text.
        self.assertIn(".section-toggle > summary", body)
        self.assertIn("list-style: none", body)
        self.assertIn("justify-content: space-between", body)


class TestLandmarksAndBanner(unittest.TestCase):
    import re

    def _get(self, show_banner=True):
        import web_app
        from web_app import app
        with patch("web_app.load_snapshot", return_value=(fixture_events(), 0)):
            with patch.dict(os.environ, {"DISPLAY_DATE": "2026-06-01"}):
                with patch.object(web_app.web_settings, "SHOW_BANNER", show_banner):
                    return app.test_client().get("/")

    def test_top_of_page_is_in_a_header_landmark(self):
        import re
        body = self._get().get_data(as_text=True)
        self.assertRegex(body, r"<header>\s*<h1")
        header = re.search(r"<header>.*?</header>", body, re.S).group(0)
        # The theme toggle must live inside the header so landmark navigation
        # can reach it.
        self.assertIn('id="theme-toggle"', header)

    def test_banner_is_marked_as_a_note(self):
        body = self._get(show_banner=True).get_data(as_text=True)
        self.assertRegex(body, r'<div class="banner" role="note"')

    def test_footer_uses_no_presentational_br(self):
        import re
        body = self._get().get_data(as_text=True)
        footer = re.search(r"<footer>.*?</footer>", body, re.S).group(0)
        self.assertNotIn("<br>", footer)

    def test_copy_button_meets_minimum_target_size(self):
        import re
        body = self._get().get_data(as_text=True)
        body = linked_asset(body, "/static/css/schedule.css")
        css = re.search(r"\.copy-btn\s*\{[^}]*\}", body).group(0)
        self.assertIn("min-height", css)
        self.assertIn("min-width", css)


class TestSheetRoutes(unittest.TestCase):
    def get(self, path):
        events = parse_schedule(GRID)
        with patch.dict(os.environ, DISPLAY_DATE=TODAY.isoformat()), \
                patch.object(web_app, "load_snapshot", return_value=(events, 0)):
            return web_app.app.test_client().get(path, headers={"X-Forwarded-Proto": "https,http"})

    def test_page(self):
        page = self.get("/").get_data(as_text=True)
        self.assertIn('class="session no-practice-row" data-group="Senior 3"', page)

    def test_shared_group_has_no_filter(self):
        page = self.get("/").get_data(as_text=True)
        self.assertIn('<dl class="session">', page)
        self.assertNotIn('data-group="All Swimmers"', page)

    def test_transient_group_window(self):
        page = self.get("/").get_data(as_text=True)
        self.assertIn('data-group="Clinic"', page)
        self.assertNotIn('data-group="Later"', page)

    def test_forwarded_scheme(self):
        page = self.get("/").get_data(as_text=True)
        self.assertIn("https://localhost/schedule.ics", page)

    def test_feed(self):
        response = self.get("/schedule.ics")
        self.assertEqual(response.mimetype, "text/calendar")
        self.assertIn("mor-swim-schedule.ics", response.headers["Content-Disposition"])

    def test_feed_date_window(self):
        response = self.get("/schedule.ics")
        events = Calendar.from_ical(response.data).walk("VEVENT")
        self.assertEqual(len(events), 6)

    def test_feed_uid(self):
        events = Calendar.from_ical(self.get("/schedule.ics").data).walk("VEVENT")
        self.assertEqual(str(events[0]["uid"]), "2026-03-02-senior-elite-5-6am@mor-swim-schedule")

    def test_feed_dst_transition(self):
        events = Calendar.from_ical(self.get("/schedule.ics").data).walk("VEVENT")
        self.assertEqual(events[0]["dtstart"].dt, datetime(2026, 3, 2, 10, tzinfo=timezone.utc))
        self.assertEqual(events[1]["dtstart"].dt, datetime(2026, 3, 9, 9, tzinfo=timezone.utc))

    def test_feed_all_day_date(self):
        events = Calendar.from_ical(self.get("/schedule.ics").data).walk("VEVENT")
        self.assertEqual(events[3]["dtstart"].dt, TODAY)

    def test_feed_includes_future_sessions(self):
        events = Calendar.from_ical(self.get("/schedule.ics").data).walk("VEVENT")
        self.assertIn("Later", events[-1]["summary"])

    def test_error_responses(self):
        client = web_app.app.test_client()
        for path, mime in [("/", "text/html"), ("/schedule.ics", "text/plain")]:
            with patch.dict(os.environ, DISPLAY_DATE="invalid"), patch.object(web_app, "load_snapshot") as load:
                load.return_value = ([], 0)
                response = client.get(path)
                self.assertEqual((response.status_code, response.mimetype), (500, mime))
                self.assertIn("Configuration error", response.text)

    def test_fetch_failure_precedes_invalid_date(self):
        client = web_app.app.test_client()
        for path, mime in [("/", "text/html"), ("/schedule.ics", "text/plain")]:
            with patch.dict(os.environ, DISPLAY_DATE="invalid"), patch.object(web_app, "load_snapshot") as load:
                load.side_effect = RuntimeError("offline")
                response = client.get(path)
                self.assertEqual((response.status_code, response.mimetype), (503, mime))
                self.assertIn("Error fetching schedule: offline", response.text)


class TestStandaloneServer(unittest.TestCase):
    def test_command_line_port_overrides_environment(self):
        import runpy
        with patch.dict(os.environ, PORT="9000"), patch("sys.argv", ["web_app.py", "--port", "9001"]), \
                patch("flask.Flask.run") as run:
            runpy.run_module("web_app", run_name="__main__")
        run.assert_called_once_with(host="0.0.0.0", port=9001)
