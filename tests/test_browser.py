"""Run the real template and JavaScript in isolated Chromium contexts."""
import os
import unittest
from unittest.mock import patch

import web_app
from mor_schedule.parser import parse_schedule
from tests.fixtures import GRID, TODAY

try:
    from playwright.sync_api import expect, sync_playwright
except ModuleNotFoundError as error:
    if error.name != "playwright":
        raise
    raise unittest.SkipTest("Install requirements-dev.txt to run browser tests") from error


class ScheduleBrowserCase(unittest.TestCase):
    javascript_enabled = True

    @classmethod
    def setUpClass(cls):
        playwright = cls.enterClassContext(sync_playwright())
        cls.browser = playwright.chromium.launch()
        cls.addClassCleanup(cls.browser.close)
        with patch.dict(os.environ, DISPLAY_DATE=TODAY.isoformat()), \
                patch.object(web_app, "load_snapshot", return_value=(parse_schedule(GRID), 0)):
            response = web_app.app.test_client().get("/", base_url="https://localhost")
        if response.status_code != 200:
            raise AssertionError(response.status)
        cls.html = response.text

    def serve_static(self, route):
        path = route.request.url.removeprefix("https://localhost")
        with web_app.app.test_client().get(path) as response:
            route.fulfill(status=response.status_code, content_type=response.content_type, body=response.data)

    def setUp(self):
        self.page = self.browser.new_page(
            color_scheme="light", java_script_enabled=self.javascript_enabled
        )
        self.addCleanup(self.page.close)
        self.page.set_default_timeout(5000)
        # No network access or writes to the host clipboard.
        self.page.route("**/*", lambda route: route.abort())
        self.page.route("https://localhost/static/**", self.serve_static)
        self.page.route("https://localhost/", lambda route: route.fulfill(
            content_type="text/html; charset=utf-8", body=self.html
        ))
        self.page.add_init_script("""
            Object.defineProperty(navigator, 'clipboard', {
                value: {writeText: async text => {window.copied = text}}
            })
        """)
        self.page.goto("https://localhost/")


class TestScheduleBrowser(ScheduleBrowserCase):
    def test_keyboard_theme_toggle_persists(self):
        self.page.locator("#theme-toggle").press("Enter")
        self.page.reload()
        expect(self.page.locator("html")).to_have_attribute("data-theme", "dark")

    def test_group_filter_announces_and_persists(self):
        self.page.locator('.group-filter[data-group="Senior Elite"]').uncheck()
        expect(self.page.locator("#filter-status")).to_have_text("Showing 2 groups")
        self.page.reload()
        expect(self.page.locator('.session[data-group="Senior Elite"]')).to_be_hidden()
        expect(self.page.locator(".session:not([data-group])")).to_be_visible()

    def test_no_practice_toggle_persists(self):
        row = self.page.locator('.session[data-group="Senior 3"]')
        expect(row).to_be_hidden()
        self.page.locator("#show-no-practice").check()
        self.page.reload()
        expect(row).to_be_visible()

    def test_keyboard_section_toggle_persists(self):
        self.page.locator("#section-upcoming summary").press("Enter")
        expect(self.page.locator("#section-upcoming ul")).to_be_hidden()
        # Chromium dispatches the details toggle event after the DOM changes.
        self.page.wait_for_function(
            "localStorage.getItem('mor-section-open-section-upcoming') === 'false'"
        )
        self.page.reload()
        expect(self.page.locator("#section-upcoming ul")).to_be_hidden()

    def test_calendar_copy_announces_success(self):
        self.page.locator('[data-copy-target="ics-url-all"]').click()
        expect(self.page.locator("#copy-status")).to_have_text("Copied to clipboard")
        self.assertEqual(self.page.evaluate("window.copied"), "https://localhost/schedule.ics")

    def test_stylesheet_and_initial_theme(self):
        expect(self.page.locator("body")).to_have_css("max-width", "640px")
        self.page.evaluate("localStorage.setItem('mor-theme', 'dark')")
        self.page.route("https://localhost/static/js/schedule.js", lambda route: route.abort())
        self.page.reload()
        expect(self.page.locator("html")).to_have_attribute("data-theme", "dark")

    def test_upcoming_empty_message_tracks_group_selection(self):
        day = self.page.locator(".upcoming-day").last
        message = day.locator(".no-practice:not([data-group])")
        expect(message).to_be_hidden()
        self.page.locator('.group-filter[data-group="Clinic"]').uncheck()
        expect(message).to_be_visible()
        self.page.locator("#show-no-practice").check()
        expect(message).to_be_hidden()
        expect(day.locator('[data-group="Senior 3"]')).to_be_visible()


class TestWithoutJavaScript(ScheduleBrowserCase):
    javascript_enabled = False

    def test_schedule_and_calendar_remain_accessible(self):
        today = self.page.locator("#section-today")
        for text in ("Senior Elite", "5-6am", "3-4pm", "Meet"):
            expect(today.get_by_text(text, exact=True)).to_be_visible()

        upcoming = self.page.locator("#section-upcoming")
        expect(upcoming.locator("li")).to_have_count(7)
        expect(upcoming.get_by_text("Clinic: 10-11am")).to_be_visible()
        upcoming.locator("summary").press("Enter")
        expect(upcoming.locator("ul")).to_be_hidden()
        upcoming.locator("summary").press("Enter")
        expect(upcoming.locator("ul")).to_be_visible()

        expect(self.page.locator("#ics-url-all")).to_have_text("https://localhost/schedule.ics")
        self.page.locator("#section-calendar details summary").first.click()
        expect(self.page.locator('a[href="webcal://localhost/schedule.ics?group=Senior+Elite"]')).to_be_visible()

        for selector in (".filter-bar", "#theme-toggle", ".copy-btn", ".no-practice-row"):
            expect(self.page.locator(f"{selector}:visible")).to_have_count(0)
