"""Unit tests for adslog_parser.events.aggregator – Session → Break rollup."""

from __future__ import annotations

import sys
import unittest
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent.parent))

from adslog_parser.events.aggregator import aggregate_all


def _line(ts: str, event_payload: str) -> str:
    prefix = ts[:10].replace("-", " ")  # rough syslog prefix (not parsed)
    return f"{prefix} ADS: {ts} - {event_payload}"


# 1 session (25) / 1 break (22931351)
# Playlist → leap=True, duration_ms=60000
# 1 BreakDescriptor, 1 Cue
# 2 Entered + 2 Exited (ad_ids 3001, 3002)
# 2 AdBreakResults: NoCueReceived then SpliceSuccess
LINES = [
    _line("2026-02-05 19:08:18,100", "Playlist:25, 0, 22931351, 0, 60000, ,"),
    _line("2026-02-05 19:08:18,200", "BreakDescriptor:foo, 25, bar, 22931351"),
    _line("2026-02-05 19:08:18,300", "Cue:x, 25, y, 22931351"),
    _line("2026-02-05 19:08:19,000", "Entered:x, 25, y, 3001, 22931351"),
    _line("2026-02-05 19:08:19,100", "Entered:x, 25, y, 3002, 22931351"),
    _line("2026-02-05 19:08:49,000", "Exited:x, 25, y, 22931351, 3001"),
    _line("2026-02-05 19:08:49,100", "Exited:x, 25, y, 22931351, 3002"),
    _line("2026-02-05 19:08:50,000",
          "AdBreakResult:NoCueReceived, NET1, 25, 22931351, 1, 6, 111, 0, uuid1_detail"),
    _line("2026-02-05 19:08:51,000",
          "AdBreakResult:SpliceSuccess, NET2, 25, 22931351, 1, 6, 222, 0, uuid2_detail"),
]


class TestAggregateAll(unittest.TestCase):
    def setUp(self):
        self.data = aggregate_all(LINES)

    # -- grouping -----------------------------------------------------------
    def test_session_key(self):
        self.assertIn("25", self.data)

    def test_break_key(self):
        self.assertIn("22931351", self.data["25"])

    # -- playlist -----------------------------------------------------------
    def test_playlist_fields(self):
        pl = self.data["25"]["22931351"]["playlist"]
        self.assertIsNotNone(pl)
        self.assertEqual(pl["duration_ms"], 60000)
        self.assertEqual(pl["duration_sec"], 60)
        self.assertTrue(pl["leap"])
        self.assertEqual(pl["ad_session_id"], 25)
        self.assertEqual(pl["break_id"], 22931351)

    # -- adbreak_results ----------------------------------------------------
    def test_adbreak_results_count(self):
        abrs = self.data["25"]["22931351"]["adbreak_results"]
        self.assertEqual(len(abrs), 2)

    def test_adbreak_results_order(self):
        abrs = self.data["25"]["22931351"]["adbreak_results"]
        self.assertEqual(abrs[0]["status"], "NoCueReceived")
        self.assertEqual(abrs[1]["status"], "SpliceSuccess")

    def test_adbreak_result_latest(self):
        latest = self.data["25"]["22931351"]["adbreak_result_latest"]
        self.assertEqual(latest["status"], "SpliceSuccess")

    def test_adbreak_result_success(self):
        success = self.data["25"]["22931351"]["adbreak_result_success"]
        self.assertIsNotNone(success)
        self.assertEqual(success["status"], "SpliceSuccess")

    # -- entries / exits ----------------------------------------------------
    def test_entries_count(self):
        self.assertEqual(len(self.data["25"]["22931351"]["entries"]), 2)

    def test_exits_count(self):
        self.assertEqual(len(self.data["25"]["22931351"]["exits"]), 2)

    # -- derived ------------------------------------------------------------
    def test_unique_ads(self):
        der = self.data["25"]["22931351"]["derived"]
        self.assertEqual(der["unique_ads"], 2)

    def test_entry_exit_pairs(self):
        der = self.data["25"]["22931351"]["derived"]
        self.assertEqual(der["entry_exit_pairs"], 2)

    def test_durations_per_ad(self):
        dur = self.data["25"]["22931351"]["derived"]["durations_per_ad"]
        self.assertIn("3001", dur)
        self.assertIn("3002", dur)
        # 19:08:49,000 - 19:08:19,000 = 30.0s
        self.assertAlmostEqual(dur["3001"], 30.0, places=1)
        # 19:08:49,100 - 19:08:19,100 = 30.0s
        self.assertAlmostEqual(dur["3002"], 30.0, places=1)

    def test_no_anomalies(self):
        anom = self.data["25"]["22931351"]["derived"]["anomalies"]
        self.assertEqual(anom, [])

    # -- cues / break_descriptor -------------------------------------------
    def test_cues(self):
        self.assertEqual(len(self.data["25"]["22931351"]["cues"]), 1)

    def test_break_descriptor(self):
        bd = self.data["25"]["22931351"]["break_descriptor"]
        self.assertIsNotNone(bd)


if __name__ == "__main__":
    unittest.main()
