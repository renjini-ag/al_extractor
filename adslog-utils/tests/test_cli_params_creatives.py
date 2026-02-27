"""End-to-end CLI tests for the 'params' and 'creatives' subcommands.

All tests create temporary files and invoke ``cli.adslog.main()`` directly
(no subprocess) so they run fast and require only the standard library.
"""

import tempfile
import unittest
from pathlib import Path

import sys
import os

# Ensure the project root is importable
_HERE = Path(__file__).resolve().parent.parent
if str(_HERE) not in sys.path:
    sys.path.insert(0, str(_HERE))

from cli.adslog import main


# ---------------------------------------------------------------------------
# Shared helper
# ---------------------------------------------------------------------------

def _write_tmp(content: str, suffix: str = ".txt") -> Path:
    """Write *content* to a NamedTemporaryFile and return its path."""
    fd, path = tempfile.mkstemp(suffix=suffix)
    os.close(fd)
    Path(path).write_text(content, encoding="utf-8")
    return Path(path)


# ---------------------------------------------------------------------------
# 'params' subcommand – end-to-end
# ---------------------------------------------------------------------------

class TestCliParams(unittest.TestCase):

    _LOG_SINGLE = """\
Log started
GET https://ads.example.com/request?type=video&size=1920x1080&network=FDSWHD
Server Time: 12ms
Http Code: 200
"""

    _LOG_WRAPPED = """\
Request initiated
https://ads.example.com/request?type=video
&size=1920x1080
&network=FDSWHD
Http Code: 200
"""

    _LOG_NO_URL = """\
No URL in this file.
Server Time: 0ms
"""

    def test_single_line_url_params_written(self):
        in_path = _write_tmp(self._LOG_SINGLE)
        out_path = _write_tmp("")
        try:
            main(["params", "--in", str(in_path), "--out", str(out_path)])
            text = out_path.read_text(encoding="utf-8")
            self.assertIn("network = FDSWHD", text)
            self.assertIn("size = 1920x1080", text)
            self.assertIn("type = video", text)
        finally:
            in_path.unlink(missing_ok=True)
            out_path.unlink(missing_ok=True)

    def test_wrapped_url_params_written(self):
        in_path = _write_tmp(self._LOG_WRAPPED)
        out_path = _write_tmp("")
        try:
            main(["params", "--in", str(in_path), "--out", str(out_path)])
            text = out_path.read_text(encoding="utf-8")
            self.assertIn("network = FDSWHD", text)
            self.assertIn("size = 1920x1080", text)
        finally:
            in_path.unlink(missing_ok=True)
            out_path.unlink(missing_ok=True)

    def test_keys_sorted_alphabetically(self):
        in_path = _write_tmp(self._LOG_SINGLE)
        out_path = _write_tmp("")
        try:
            main(["params", "--in", str(in_path), "--out", str(out_path)])
            text = out_path.read_text(encoding="utf-8")
            lines = [l for l in text.splitlines() if " = " in l]
            keys = [l.split(" = ")[0].strip() for l in lines]
            self.assertEqual(keys, sorted(keys))
        finally:
            in_path.unlink(missing_ok=True)
            out_path.unlink(missing_ok=True)

    def test_dup_policy_first(self):
        log = "https://example.com/?color=red&color=blue\nServer Time: 1ms\n"
        in_path = _write_tmp(log)
        out_path = _write_tmp("")
        try:
            main(["params", "--in", str(in_path), "--out", str(out_path),
                  "--dup-policy", "first"])
            text = out_path.read_text(encoding="utf-8")
            self.assertIn("color = red", text)
            self.assertNotIn("color = blue", text)
        finally:
            in_path.unlink(missing_ok=True)
            out_path.unlink(missing_ok=True)

    def test_dup_policy_list(self):
        log = "https://example.com/?color=red&color=blue\nServer Time: 1ms\n"
        in_path = _write_tmp(log)
        out_path = _write_tmp("")
        try:
            main(["params", "--in", str(in_path), "--out", str(out_path),
                  "--dup-policy", "list"])
            text = out_path.read_text(encoding="utf-8")
            self.assertIn("color = red", text)
            self.assertIn("color = blue", text)
        finally:
            in_path.unlink(missing_ok=True)
            out_path.unlink(missing_ok=True)

    def test_no_url_exits_with_code_2(self):
        in_path = _write_tmp(self._LOG_NO_URL)
        out_path = _write_tmp("")
        try:
            with self.assertRaises(SystemExit) as ctx:
                main(["params", "--in", str(in_path), "--out", str(out_path)])
            self.assertEqual(ctx.exception.code, 2)
        finally:
            in_path.unlink(missing_ok=True)
            out_path.unlink(missing_ok=True)

    def test_missing_input_file_exits_with_code_2(self):
        with self.assertRaises(SystemExit) as ctx:
            main(["params", "--in", "/nonexistent/file.txt", "--out", "out.txt"])
        self.assertEqual(ctx.exception.code, 2)


# ---------------------------------------------------------------------------
# 'creatives' subcommand – end-to-end
# ---------------------------------------------------------------------------

_VAST_LOG = """\
ADS response received
<?xml version="1.0" encoding="UTF-8"?>
<VAST version="3.0">
  <Ad id="1">
    <InLine>
      <Impression>http://imp.test/imp1</Impression>
      <Creatives>
        <Creative id="cre-A" AdID="adid-A">
          <Linear>
            <Duration>00:00:30</Duration>
            <MediaFiles>
              <MediaFile>http://cdn.test/video_low.mp4</MediaFile>
              <MediaFile>http://cdn.test/video_hd.mp4</MediaFile>
            </MediaFiles>
            <TrackingEvents>
              <Tracking event="start">http://track.test/start</Tracking>
              <Tracking event="complete">http://track.test/complete</Tracking>
            </TrackingEvents>
          </Linear>
        </Creative>
        <Creative id="cre-B" AdID="adid-B">
          <Linear>
            <Duration>00:00:15</Duration>
            <MediaFiles>
              <MediaFile>http://cdn.test/short.mp4</MediaFile>
            </MediaFiles>
          </Linear>
        </Creative>
      </Creatives>
    </InLine>
  </Ad>
</VAST>
"""

_NO_XML_LOG = """\
Just a plain log file
Server Time: 5ms
Http Code: 200
"""


class TestCliCreatives(unittest.TestCase):

    def test_two_creatives_in_output(self):
        in_path = _write_tmp(_VAST_LOG)
        out_path = _write_tmp("")
        try:
            main(["creatives", "--in", str(in_path), "--out", str(out_path)])
            text = out_path.read_text(encoding="utf-8")
            self.assertIn("cre-A", text)
            self.assertIn("cre-B", text)
        finally:
            in_path.unlink(missing_ok=True)
            out_path.unlink(missing_ok=True)

    def test_headline_in_output(self):
        in_path = _write_tmp(_VAST_LOG)
        out_path = _write_tmp("")
        try:
            main(["creatives", "--in", str(in_path), "--out", str(out_path)])
            text = out_path.read_text(encoding="utf-8")
            self.assertIn("=== Creatives Extracted ===", text)
        finally:
            in_path.unlink(missing_ok=True)
            out_path.unlink(missing_ok=True)

    def test_last_media_file_in_output(self):
        in_path = _write_tmp(_VAST_LOG)
        out_path = _write_tmp("")
        try:
            main(["creatives", "--in", str(in_path), "--out", str(out_path)])
            text = out_path.read_text(encoding="utf-8")
            # cre-A has two media files; only the last should appear
            self.assertIn("video_hd.mp4", text)
        finally:
            in_path.unlink(missing_ok=True)
            out_path.unlink(missing_ok=True)

    def test_duration_in_output(self):
        in_path = _write_tmp(_VAST_LOG)
        out_path = _write_tmp("")
        try:
            main(["creatives", "--in", str(in_path), "--out", str(out_path)])
            text = out_path.read_text(encoding="utf-8")
            self.assertIn("00:00:30", text)
            self.assertIn("00:00:15", text)
        finally:
            in_path.unlink(missing_ok=True)
            out_path.unlink(missing_ok=True)

    def test_tracking_start_url_in_output(self):
        in_path = _write_tmp(_VAST_LOG)
        out_path = _write_tmp("")
        try:
            main(["creatives", "--in", str(in_path), "--out", str(out_path)])
            text = out_path.read_text(encoding="utf-8")
            self.assertIn("http://track.test/start", text)
        finally:
            in_path.unlink(missing_ok=True)
            out_path.unlink(missing_ok=True)

    def test_impression_in_output(self):
        in_path = _write_tmp(_VAST_LOG)
        out_path = _write_tmp("")
        try:
            main(["creatives", "--in", str(in_path), "--out", str(out_path)])
            text = out_path.read_text(encoding="utf-8")
            self.assertIn("http://imp.test/imp1", text)
        finally:
            in_path.unlink(missing_ok=True)
            out_path.unlink(missing_ok=True)

    def test_no_xml_exits_with_code_2(self):
        in_path = _write_tmp(_NO_XML_LOG)
        out_path = _write_tmp("")
        try:
            with self.assertRaises(SystemExit) as ctx:
                main(["creatives", "--in", str(in_path), "--out", str(out_path)])
            self.assertEqual(ctx.exception.code, 2)
        finally:
            in_path.unlink(missing_ok=True)
            out_path.unlink(missing_ok=True)

    def test_missing_input_file_exits_with_code_2(self):
        with self.assertRaises(SystemExit) as ctx:
            main(["creatives", "--in", "/nonexistent/log.txt", "--out", "out.txt"])
        self.assertEqual(ctx.exception.code, 2)


if __name__ == "__main__":
    unittest.main()
