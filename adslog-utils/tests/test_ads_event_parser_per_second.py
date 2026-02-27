"""Unit tests for the per-second event collector in ads_event_parser."""

from __future__ import annotations

import sys
import unittest
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent.parent))

from adslog_parser.events.ads_event_parser import collect_events_at_second

# All synthetic lines share the same second: 2026-02-05 19:08:18
_SECOND = "2026-02-05 19:08:18"


def _line(ts_ms: str, event_payload: str) -> str:
    """Helper to build a realistic log line."""
    return f"Feb 05 19:08:18 ADS: 2026-02-05 19:08:18,{ts_ms} - {event_payload}"


# fmt: off
LINES = [
    _line("100", "BreakDescriptor:foo, 99, bar, 55555"),
    _line("150", "Playlist:25, 0, 22931351, 0, 60000, ,"),
    _line("200", "Cue:x, 99, y, 55555"),
    _line("250", "AdBreakResult:NoCueReceived, NET1, 99, 55555, 1, 6, 111, 0, abc_detail"),
    _line("300", "AdBreakResult:SpliceSuccess, NET2, 99, 55555, 1, 6, 222, 0, def_detail"),
    _line("350", "Entered:x, 99, y, 1001, 55555"),
    _line("360", "Tier2AdEntered:99, x, 55555, 2002"),
    _line("400", "Exited:x, 99, y, 55555, 1001"),
    _line("410", "Tier2AdExited:99, x, 55555, 2002"),
    # This line is at a DIFFERENT second – must be excluded
    "Feb 05 19:08:19 ADS: 2026-02-05 19:08:19,000 - Playlist:1, 0, 999, 0, 30000, ,",
]
# fmt: on


class TestCollectEventsAtSecond(unittest.TestCase):
    def setUp(self):
        self.events = collect_events_at_second(LINES, _SECOND)

    def test_count(self):
        """Should return 9 events (all at :18, not the :19 line)."""
        self.assertEqual(len(self.events), 9)

    def test_all_kinds_present(self):
        kinds = {e["kind"] for e in self.events}
        expected = {
            "BreakDescriptor",
            "Playlist",
            "Cue",
            "AdBreakResult",
            "Entered",
            "Tier2AdEntered",
            "Exited",
            "Tier2AdExited",
        }
        self.assertEqual(kinds, expected)

    def test_adbreak_result_both_statuses(self):
        abrs = [e for e in self.events if e["kind"] == "AdBreakResult"]
        self.assertEqual(len(abrs), 2)
        statuses = {e["details"]["status"] for e in abrs}
        self.assertIn("NoCueReceived", statuses)
        self.assertIn("SpliceSuccess", statuses)

    def test_playlist_details(self):
        pl = [e for e in self.events if e["kind"] == "Playlist"][0]
        self.assertEqual(pl["details"]["duration_ms"], 60000)
        self.assertEqual(pl["details"]["duration_sec"], 60)
        self.assertTrue(pl["details"]["leap"])

    def test_entered_ids(self):
        ent = [e for e in self.events if e["kind"] == "Entered"][0]
        self.assertEqual(ent["session_id"], 99)
        self.assertEqual(ent["ad_id"], 1001)
        self.assertEqual(ent["break_id"], 55555)

    def test_tier2_entered_ids(self):
        ent = [e for e in self.events if e["kind"] == "Tier2AdEntered"][0]
        self.assertEqual(ent["session_id"], 99)
        self.assertEqual(ent["break_id"], 55555)
        self.assertEqual(ent["ad_id"], 2002)

    def test_exited_ids(self):
        ext = [e for e in self.events if e["kind"] == "Exited"][0]
        self.assertEqual(ext["session_id"], 99)
        self.assertEqual(ext["ad_id"], 1001)
        self.assertEqual(ext["break_id"], 55555)

    def test_tier2_exited_ids(self):
        ext = [e for e in self.events if e["kind"] == "Tier2AdExited"][0]
        self.assertEqual(ext["session_id"], 99)
        self.assertEqual(ext["break_id"], 55555)
        self.assertEqual(ext["ad_id"], 2002)

    def test_no_match_returns_empty(self):
        result = collect_events_at_second(LINES, "2099-01-01 00:00:00")
        self.assertEqual(result, [])


if __name__ == "__main__":
    unittest.main()
