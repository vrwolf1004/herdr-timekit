import json
import os
import sys
import unittest
from datetime import datetime
from pathlib import Path

SRC = Path(__file__).resolve().parents[1] / "src"
sys.path.insert(0, str(SRC))
os.environ.setdefault("HERDR_TIMEKIT_LANG", "en")

from core import clock  # noqa: E402
from extend import i18n  # noqa: E402

LOCALES = sorted((SRC / "locales").glob("*.json"))


def load(path):
    return json.loads(path.read_text(encoding="utf-8"))


class NowTextTest(unittest.TestCase):
    def setUp(self):
        i18n.set_language("ko")

    def tearDown(self):
        i18n.set_language("en")

    def test_default_style_is_unchanged(self):
        moment = datetime(2026, 12, 11, 15, 4)
        self.assertEqual(clock.now_text(moment, {}, i18n.t), "15:04")

    def test_kor12_uses_translated_period(self):
        moment = datetime(2026, 12, 11, 15, 4)
        self.assertEqual(clock.now_text(moment, {"now_style": "kor12"}, i18n.t), "오후 3:04")

    def test_full_kor_keeps_korean_units(self):
        moment = datetime(2026, 12, 11, 9, 5)
        self.assertEqual(clock.now_text(moment, {"now_style": "full_kor"}, i18n.t), "2026-12-11 오전 9시 05분")

    def test_full_en_switches_with_language(self):
        i18n.set_language("en")
        moment = datetime(2026, 12, 11, 9, 5)
        self.assertEqual(clock.now_text(moment, {"now_style": "full_en"}, i18n.t), "2026-12-11 AM 9:05")

    def test_every_locale_has_now_keys(self):
        for path in LOCALES:
            data = load(path)
            self.assertIn("now.clock", data, path.name)
            self.assertIn("now.full", data, path.name)
            self.assertEqual(data["box.timer"], data["section.timer"], path.name)


if __name__ == "__main__":
    unittest.main()
