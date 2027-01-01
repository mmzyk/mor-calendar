import unittest
from datetime import date, time

from mor_schedule.parsing import normalize, parse_date, parse_lookup, parse_time_range


class TestNormalize(unittest.TestCase):
    def test_lowercases(self):
        self.assertEqual(normalize("Date"), "date")

    def test_strips_whitespace(self):
        self.assertEqual(normalize("  date  "), "date")

    def test_collapses_internal_spaces(self):
        self.assertEqual(normalize("Practice  Time"), "practice time")

    def test_empty_string(self):
        self.assertEqual(normalize(""), "")


class TestParseDate(unittest.TestCase):
    def test_slash_with_4digit_year(self):
        self.assertEqual(parse_date("3/25/2026"), date(2026, 3, 25))

    def test_slash_with_2digit_year(self):
        self.assertEqual(parse_date("3/25/26"), date(2026, 3, 25))

    def test_iso_format(self):
        self.assertEqual(parse_date("2026-03-25"), date(2026, 3, 25))

    def test_full_month_name(self):
        self.assertEqual(parse_date("March 25, 2026"), date(2026, 3, 25))

    def test_abbreviated_month(self):
        self.assertEqual(parse_date("Mar 25, 2026"), date(2026, 3, 25))

    def test_full_month_no_comma(self):
        self.assertEqual(parse_date("March 25 2026"), date(2026, 3, 25))

    def test_abbreviated_month_no_comma(self):
        self.assertEqual(parse_date("Mar 25 2026"), date(2026, 3, 25))

    def test_dash_format(self):
        self.assertEqual(parse_date("03-25-2026"), date(2026, 3, 25))

    def test_strips_surrounding_whitespace(self):
        self.assertEqual(parse_date("  3/25/2026  "), date(2026, 3, 25))

    def test_invalid_returns_none(self):
        self.assertIsNone(parse_date("not a date"))

    def test_empty_string_returns_none(self):
        self.assertIsNone(parse_date(""))

    def test_partial_date_returns_none(self):
        self.assertIsNone(parse_date("March 25"))


class TestParseTimeRange(unittest.TestCase):
    """parse_time_range turns sheet time strings into (start, end) times."""

    def _parse(self, text):
        return parse_time_range(text)

    def test_basic_am_range(self):
        self.assertEqual(self._parse("5:00-6:30am RAV"), (time(5, 0), time(6, 30)))

    def test_basic_pm_range_with_trailing_text(self):
        self.assertEqual(self._parse("3:30-5:30pm OPT +wts"), (time(15, 30), time(17, 30)))

    def test_uppercase_meridiem(self):
        self.assertEqual(self._parse("5:00-6:30PM GWC"), (time(17, 0), time(18, 30)))

    def test_abbreviated_meridiems_hour_only(self):
        # "10a-12p RAV SAT!" style used for Saturday practices
        self.assertEqual(self._parse("10a-12p RAV SAT!"), (time(10, 0), time(12, 0)))

    def test_hour_only_single_trailing_meridiem(self):
        self.assertEqual(self._parse("1-3p GWC SAT!"), (time(13, 0), time(15, 0)))

    def test_start_meridiem_inferred_from_end(self):
        self.assertEqual(self._parse("6:45-8:30pm GWC"), (time(18, 45), time(20, 30)))

    def test_start_flips_meridiem_when_range_would_be_backwards(self):
        # 11:00pm-1:00pm is invalid, so start must be 11:00am
        self.assertEqual(self._parse("11:00-1:00pm GWC"), (time(11, 0), time(13, 0)))

    def test_range_embedded_in_longer_text(self):
        self.assertEqual(self._parse("8:00-10:00am GWC / Qualifier"), (time(8, 0), time(10, 0)))

    def test_no_time_returns_none(self):
        self.assertIsNone(self._parse("Qualifier Meet"))

    def test_empty_string_returns_none(self):
        self.assertIsNone(self._parse(""))

    def test_no_meridiem_at_all_returns_none(self):
        # Ambiguous without am/pm anywhere — caller falls back to all-day
        self.assertIsNone(self._parse("3:30-5:30 OPT"))


    def test_invalid_minutes(self):
        self.assertIsNone(parse_time_range("5:60-6:30am"))

    def test_meridiem_inferred_from_start(self):
        self.assertEqual(parse_time_range("5am-6"), (time(5), time(6)))

    def test_explicit_backwards_range(self):
        self.assertIsNone(parse_time_range("5pm-4pm"))


class TestInteractiveLookup(unittest.TestCase):
    def test_today_uses_supplied_date(self):
        today = date(2026, 3, 9)
        self.assertEqual(parse_lookup("TODAY", today), (today, "TODAY"))

    def test_numeric_date_uses_supplied_year(self):
        self.assertEqual(parse_lookup("4/1", date(2026, 3, 9)), (date(2026, 4, 1), "4/1/2026"))

    def test_invalid_input_is_preserved(self):
        self.assertEqual(parse_lookup("oops", date(2026, 3, 9)), (None, "oops"))
