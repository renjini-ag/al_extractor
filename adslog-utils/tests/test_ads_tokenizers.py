"""Unit tests for adslog_parser.events.tokenizers."""

from __future__ import annotations

import sys
import unittest
from pathlib import Path

# Ensure the project root is importable
sys.path.insert(0, str(Path(__file__).resolve().parent.parent))

from adslog_parser.events.tokenizers import parse_line, split_tokens, safe_int


class TestParseLine(unittest.TestCase):
    """parse_line must extract app_ts, event, and payload_raw."""

    def test_playlist(self):
        line = (
            "Feb 16 22:33:56 ADS: 2026-02-16 22:33:56,170 "
            "- Playlist:20, 0, 23041209, 0, 30000, ,"
        )
        r = parse_line(line)
        self.assertIsNotNone(r)
        self.assertEqual(r["app_ts"], "2026-02-16 22:33:56,170")
        self.assertEqual(r["event"], "Playlist")
        self.assertIn("20", r["payload_raw"])

    def test_adbreak_result(self):
        line = (
            "Feb 26 21:01:28  ADS: 2026-02-26 21:01:28,980 "
            "- AdBreakResult:NoCueReceived, FDSWHD, 1, 23080889, 1, 6, "
            "1772139688624, 0, d5ace1d9-7e48-4af7-ba75-2f95a5028c41_detail"
        )
        r = parse_line(line)
        self.assertIsNotNone(r)
        self.assertEqual(r["event"], "AdBreakResult")
        self.assertEqual(r["app_ts"], "2026-02-26 21:01:28,980")

    def test_break_descriptor(self):
        line = (
            "Feb 05 19:08:18 ADS: 2026-02-05 19:08:18,100 "
            "- BreakDescriptor:foo, 99, bar, 55555"
        )
        r = parse_line(line)
        self.assertIsNotNone(r)
        self.assertEqual(r["event"], "BreakDescriptor")

    def test_cue(self):
        line = (
            "Feb 05 19:08:18 ADS: 2026-02-05 19:08:18,200 "
            "- Cue:x, 99, y, 55555"
        )
        r = parse_line(line)
        self.assertIsNotNone(r)
        self.assertEqual(r["event"], "Cue")

    def test_entered(self):
        line = (
            "Feb 05 19:08:18 ADS: 2026-02-05 19:08:18,300 "
            "- Entered:x, 99, y, 1001, 55555"
        )
        r = parse_line(line)
        self.assertIsNotNone(r)
        self.assertEqual(r["event"], "Entered")

    def test_tier2_entered(self):
        line = (
            "Feb 05 19:08:18 ADS: 2026-02-05 19:08:18,310 "
            "- Tier2AdEntered:99, x, 55555, 1001"
        )
        r = parse_line(line)
        self.assertIsNotNone(r)
        self.assertEqual(r["event"], "Tier2AdEntered")

    def test_exited(self):
        line = (
            "Feb 05 19:08:18 ADS: 2026-02-05 19:08:18,400 "
            "- Exited:x, 99, y, 1001, 55555"
        )
        r = parse_line(line)
        self.assertIsNotNone(r)
        self.assertEqual(r["event"], "Exited")

    def test_tier2_exited(self):
        line = (
            "Feb 05 19:08:18 ADS: 2026-02-05 19:08:18,410 "
            "- Tier2AdExited:99, x, 55555, 1001"
        )
        r = parse_line(line)
        self.assertIsNotNone(r)
        self.assertEqual(r["event"], "Tier2AdExited")

    def test_no_ads_prefix_returns_none(self):
        self.assertIsNone(parse_line("just a random log line"))

    def test_missing_ts_returns_none(self):
        self.assertIsNone(parse_line("ADS: bad-ts - Playlist:1,2,3"))

    def test_empty_line_returns_none(self):
        self.assertIsNone(parse_line(""))


class TestSplitTokens(unittest.TestCase):
    """split_tokens must preserve empty tokens (LEAP detection)."""

    def test_normal_split(self):
        tokens = split_tokens("20, 0, 23041209, 0, 30000")
        self.assertEqual(tokens, ["20", "0", "23041209", "0", "30000"])

    def test_trailing_comma_keeps_empty(self):
        tokens = split_tokens("20, 0, 23041209, 0, 30000, ,")
        # last token should be empty string
        self.assertEqual(tokens[-1], "")
        self.assertEqual(tokens[-2], "")

    def test_single_trailing_comma(self):
        tokens = split_tokens("a, b,")
        self.assertEqual(tokens, ["a", "b", ""])


class TestSafeInt(unittest.TestCase):
    def test_valid(self):
        self.assertEqual(safe_int("42"), 42)

    def test_none_input(self):
        self.assertIsNone(safe_int(None))

    def test_non_numeric(self):
        self.assertIsNone(safe_int("abc"))

    def test_empty_string(self):
        self.assertIsNone(safe_int(""))

    def test_float_string(self):
        self.assertIsNone(safe_int("3.14"))


if __name__ == "__main__":
    unittest.main()
