import sys
import unittest
from pathlib import Path

SRC = Path(__file__).resolve().parents[1] / "src"
sys.path.insert(0, str(SRC))

from core import holidays  # noqa: E402

LOCAL = {"name": "설날", "name_en": "Lunar New Year"}
NO_LOCAL = {"name": "New Year's Day", "name_en": "New Year's Day"}


class HolidayLabelTest(unittest.TestCase):
    def test_local_name_when_language_matches_country(self):
        self.assertEqual(holidays.holiday_label(LOCAL, "ko", "KR"), "설날")

    def test_english_when_language_country_differs(self):
        self.assertEqual(holidays.holiday_label(LOCAL, "ko", "US"), "Lunar New Year")

    def test_english_when_language_has_no_country(self):
        self.assertEqual(holidays.holiday_label(LOCAL, "zz", "KR"), "Lunar New Year")

    def test_english_when_no_local_name(self):
        self.assertEqual(holidays.holiday_label(NO_LOCAL, "ja", "JP"), "New Year's Day")

    def test_japanese_uses_local_name(self):
        entry = {"name": "元日", "name_en": "New Year's Day"}
        self.assertEqual(holidays.holiday_label(entry, "ja", "JP"), "元日")

    def test_missing_country_uses_english(self):
        self.assertEqual(holidays.holiday_label(LOCAL, "ko", None), "Lunar New Year")

    def test_parse_year_keeps_local_and_english_names(self):
        entries = holidays.parse_year([
            {"date": "2026-01-01", "name": "New Year's Day", "localName": "元日"},
            {"date": "2026-07-04", "name": "Independence Day"},
        ])
        self.assertEqual(holidays.holiday_label(entries["2026-01-01"], "ja", "JP"), "元日")
        self.assertEqual(holidays.holiday_label(entries["2026-07-04"], "ja", "US"), "Independence Day")


if __name__ == "__main__":
    unittest.main()
