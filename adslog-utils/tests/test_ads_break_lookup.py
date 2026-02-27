"""Unit tests for break-centric lookup via aggregate_for_break."""

from __future__ import annotations

import sys
import unittest
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent.parent))

from adslog_parser.events.aggregator import aggregate_for_break


def _line(ts: str, event_payload: str) -> str:
    prefix = ts[:10].replace("-", " ")
    return f"{prefix} ADS: {ts} - {event_payload}"


# 2 breaks: 23080889 and 99999999, both under session 1
LINES = [
    # --- break 23080889 ---
    _line("2026-02-05 19:08:18,100", "Playlist:1, 0, 23080889, 0, 30000, ,"),
    _line("2026-02-05 19:08:18,200", "BreakDescriptor:foo, 1, bar, 23080889"),
    _line("2026-02-05 19:08:18,300", "Cue:x, 1, y, 23080889"),
    _line("2026-02-05 19:08:19,000", "Entered:x, 1, y, 5001, 23080889"),
    _line("2026-02-05 19:08:49,000", "Exited:x, 1, y, 23080889, 5001"),
    _line("2026-02-05 19:08:50,000",
          "AdBreakResult:NoCueReceived, FDSWHD, 1, 23080889, 1, 6, "
          "1772139688624, 0, d5ace1d9-7e48-4af7-ba75-2f95a5028c41_detail"),
    _line("2026-02-05 19:08:51,000",
          "AdBreakResult:SpliceSuccess, FDSWHD, 1, 23080889, 1, 6, "
          "1772139688624, 0, e6bcf2ea-1234-5678-abcd-000000000001_detail"),
    # --- break 99999999 (different break, same session) ---
    _line("2026-02-05 19:09:00,000", "Playlist:1, 0, 99999999, 0, 15000, x"),
    _line("2026-02-05 19:09:01,000", "Entered:x, 1, y, 7001, 99999999"),
]


class TestAggregateForBreak(unittest.TestCase):
    def setUp(self):
        self.data = aggregate_for_break(LINES, "23080889")

    def test_only_target_break(self):
        """Only break 23080889 should appear."""
        for sid, breaks in self.data.items():
            self.assertIn("23080889", breaks)
            self.assertNotIn("99999999", breaks)

    def test_session_present(self):
        self.assertIn("1", self.data)

    def test_adbreak_results_count(self):
        abrs = self.data["1"]["23080889"]["adbreak_results"]
        self.assertEqual(len(abrs), 2)

    def test_adbreak_results_time_order(self):
        abrs = self.data["1"]["23080889"]["adbreak_results"]
        self.assertEqual(abrs[0]["status"], "NoCueReceived")
        self.assertEqual(abrs[1]["status"], "SpliceSuccess")

    def test_exttxid_preserved(self):
        """exttxid must keep the full string including _detail suffix."""
        abrs = self.data["1"]["23080889"]["adbreak_results"]
        for r in abrs:
            self.assertIsNotNone(r["exttxid"])
            self.assertTrue(r["exttxid"].endswith("_detail"))

    def test_entries_exits(self):
        brk = self.data["1"]["23080889"]
        self.assertEqual(len(brk["entries"]), 1)
        self.assertEqual(len(brk["exits"]), 1)
        self.assertEqual(brk["entries"][0]["ad_id"], 5001)

    def test_derived_unique_ads(self):
        der = self.data["1"]["23080889"]["derived"]
        self.assertEqual(der["unique_ads"], 1)

    def test_derived_pairs(self):
        der = self.data["1"]["23080889"]["derived"]
        self.assertEqual(der["entry_exit_pairs"], 1)

    def test_empty_break_id(self):
        """Querying a non-existent break returns empty dict."""
        result = aggregate_for_break(LINES, "000000")
        self.assertEqual(result, {})


if __name__ == "__main__":
    unittest.main()
