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


class TestScheduleBrowser(unittest.TestCase):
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

    def setUp(self):
        self.page = self.browser.new_page(color_scheme="light")
        self.addCleanup(self.page.close)
        self.page.set_default_timeout(5000)
        # No network access or writes to the host clipboard.
        self.page.route("**/*", lambda route: route.abort())
        self.page.route("https://localhost/", lambda route: route.fulfill(
            content_type="text/html; charset=utf-8", body=self.html
        ))
        self.page.add_init_script("""
            Object.defineProperty(navigator, 'clipboard', {
                value: {writeText: async text => {window.copied = text}}
            })
        """)
        self.page.goto("https://localhost/")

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
