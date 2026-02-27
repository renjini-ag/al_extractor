"""Unit tests for VMAP/VAST creative extraction.

Covers:
- find_xml_block: detects <?xml, <VMAP, <vmap:VMAP, <VAST start markers
- extract_creatives: creative_id, ad_id, duration, last media URL,
                     default impressions, tracking URLs per event
- Namespace-agnostic parsing
- Malformed XML returns empty list
"""

import unittest

from adslog_parser.creatives.xml_finder import find_xml_block
from adslog_parser.creatives.creative_extractor import extract_creatives
from adslog_parser.creatives.writer import format_creatives


# ---------------------------------------------------------------------------
# Shared test XML
# ---------------------------------------------------------------------------

_VAST_XML = """\
<?xml version="1.0" encoding="UTF-8"?>
<VAST version="3.0">
  <Ad id="101">
    <InLine>
      <Error>http://error.example.com/err1</Error>
      <Impression>http://imp.example.com/imp1</Impression>
      <Creatives>
        <Creative id="cre-1" AdID="ad-001">
          <Linear>
            <Duration>00:00:30</Duration>
            <MediaFiles>
              <MediaFile type="video/mp4" width="640" height="360">
                http://cdn.example.com/first.mp4
              </MediaFile>
              <MediaFile type="video/mp4" width="1280" height="720">
                http://cdn.example.com/hd.mp4
              </MediaFile>
            </MediaFiles>
            <TrackingEvents>
              <Tracking event="start">http://track.example.com/start</Tracking>
              <Tracking event="firstQuartile">http://track.example.com/q1</Tracking>
              <Tracking event="midpoint">http://track.example.com/mid</Tracking>
              <Tracking event="thirdQuartile">http://track.example.com/q3</Tracking>
              <Tracking event="complete">http://track.example.com/complete</Tracking>
            </TrackingEvents>
          </Linear>
        </Creative>
      </Creatives>
    </InLine>
  </Ad>
  <Ad id="102">
    <InLine>
      <Creatives>
        <Creative id="cre-2" AdID="ad-002">
          <Linear>
            <Duration>00:00:15</Duration>
            <MediaFiles>
              <MediaFile type="video/mp4">
                http://cdn.example.com/short.mp4
              </MediaFile>
            </MediaFiles>
            <TrackingEvents>
              <Tracking event="start">http://track.example.com/start2</Tracking>
              <Tracking event="complete">http://track.example.com/complete2</Tracking>
            </TrackingEvents>
          </Linear>
        </Creative>
      </Creatives>
    </InLine>
  </Ad>
</VAST>
"""

_VAST_WITH_NAMESPACE = """\
<?xml version="1.0"?>
<ns2:VAST xmlns:ns2="http://www.iab.com/VAST">
  <Ad id="200">
    <InLine>
      <Creatives>
        <Creative id="cre-ns" AdID="ad-ns">
          <Linear>
            <Duration>00:01:00</Duration>
            <MediaFiles>
              <MediaFile>http://cdn.example.com/ns.mp4</MediaFile>
            </MediaFiles>
          </Linear>
        </Creative>
      </Creatives>
    </InLine>
  </Ad>
</ns2:VAST>
"""


# ---------------------------------------------------------------------------
# find_xml_block
# ---------------------------------------------------------------------------

class TestFindXmlBlock(unittest.TestCase):

    def test_finds_xml_declaration(self):
        lines = ["some log line", "<?xml version='1.0'?>", "<VAST>"]
        block = find_xml_block(lines)
        self.assertIsNotNone(block)
        self.assertIn("<?xml", block)

    def test_finds_vmap_prefix(self):
        lines = ["log data", "<vmap:VMAP version='2.0'>", "</vmap:VMAP>"]
        block = find_xml_block(lines)
        self.assertIsNotNone(block)
        self.assertIn("vmap:VMAP", block)

    def test_finds_vmap_uppercase(self):
        lines = ["<VMAP>", "</VMAP>"]
        block = find_xml_block(lines)
        self.assertIsNotNone(block)

    def test_finds_vast_uppercase(self):
        lines = ["<VAST version='3.0'>", "</VAST>"]
        block = find_xml_block(lines)
        self.assertIsNotNone(block)

    def test_returns_none_when_no_xml(self):
        lines = ["plain text", "Server Time: 10ms"]
        self.assertIsNone(find_xml_block(lines))

    def test_includes_all_lines_after_start(self):
        lines = ["ignored", "<?xml?>", "line2", "line3"]
        block = find_xml_block(lines)
        self.assertIn("line2", block)
        self.assertIn("line3", block)
        self.assertNotIn("ignored", block)

    def test_empty_list(self):
        self.assertIsNone(find_xml_block([]))


# ---------------------------------------------------------------------------
# extract_creatives – basic
# ---------------------------------------------------------------------------

class TestExtractCreatives(unittest.TestCase):

    def setUp(self):
        self.creatives = extract_creatives(_VAST_XML)

    def test_two_creatives_found(self):
        self.assertEqual(len(self.creatives), 2)

    def test_first_creative_id(self):
        self.assertEqual(self.creatives[0]["creative_id"], "cre-1")

    def test_first_ad_id(self):
        self.assertEqual(self.creatives[0]["ad_id"], "ad-001")

    def test_first_duration(self):
        self.assertEqual(self.creatives[0]["duration"], "00:00:30")

    def test_last_media_file(self):
        # Two media files; must return the LAST one
        self.assertIn("hd.mp4", self.creatives[0]["media_url"])
        self.assertNotIn("first.mp4", self.creatives[0]["media_url"])

    def test_single_media_file(self):
        self.assertIn("short.mp4", self.creatives[1]["media_url"])

    def test_second_duration(self):
        self.assertEqual(self.creatives[1]["duration"], "00:00:15")

    def test_second_creative_id(self):
        self.assertEqual(self.creatives[1]["creative_id"], "cre-2")

    def test_default_impressions_contains_only_impression_tag(self):
        imps = self.creatives[0]["impressions"]
        # Only <Impression> URLs — no <Error> URLs
        self.assertTrue(any("imp1" in u for u in imps))
        self.assertFalse(any("err1" in u for u in imps))

    def test_default_impressions_count(self):
        imps = self.creatives[0]["impressions"]
        self.assertEqual(len(imps), 1)

    def test_no_impressions_for_second_creative(self):
        self.assertEqual(self.creatives[1]["impressions"], [])


# ---------------------------------------------------------------------------
# extract_creatives – tracking events
# ---------------------------------------------------------------------------

class TestCreativeTracking(unittest.TestCase):

    def setUp(self):
        self.creatives = extract_creatives(_VAST_XML)

    def test_all_five_tracking_events_present(self):
        tr = self.creatives[0]["tracking"]
        for ev in ("start", "firstQuartile", "midpoint", "thirdQuartile", "complete"):
            self.assertIn(ev, tr)

    def test_start_url(self):
        self.assertIn("http://track.example.com/start", self.creatives[0]["tracking"]["start"])

    def test_complete_url(self):
        self.assertIn("http://track.example.com/complete", self.creatives[0]["tracking"]["complete"])

    def test_missing_events_are_empty_list(self):
        tr = self.creatives[1]["tracking"]
        self.assertEqual(tr["firstQuartile"], [])
        self.assertEqual(tr["midpoint"], [])
        self.assertEqual(tr["thirdQuartile"], [])

    def test_second_creative_has_start_and_complete(self):
        tr = self.creatives[1]["tracking"]
        self.assertIn("http://track.example.com/start2", tr["start"])
        self.assertIn("http://track.example.com/complete2", tr["complete"])


# ---------------------------------------------------------------------------
# extract_creatives – namespace-agnostic
# ---------------------------------------------------------------------------

class TestNamespaceAgnostic(unittest.TestCase):

    def test_namespaced_creative_extracted(self):
        creatives = extract_creatives(_VAST_WITH_NAMESPACE)
        self.assertEqual(len(creatives), 1)
        self.assertEqual(creatives[0]["creative_id"], "cre-ns")
        self.assertEqual(creatives[0]["duration"], "00:01:00")
        self.assertIn("ns.mp4", creatives[0]["media_url"])


# ---------------------------------------------------------------------------
# extract_creatives – edge cases
# ---------------------------------------------------------------------------

class TestExtractCreativesEdgeCases(unittest.TestCase):

    def test_malformed_xml_returns_empty(self):
        result = extract_creatives("<broken xml>><<")
        self.assertEqual(result, [])

    def test_empty_string_returns_empty(self):
        result = extract_creatives("")
        self.assertEqual(result, [])

    def test_no_creatives_in_valid_xml(self):
        result = extract_creatives("<VAST version='3.0'></VAST>")
        self.assertEqual(result, [])

    def test_creative_with_no_media_file(self):
        xml = """\
<VAST>
  <Ad><InLine><Creatives>
    <Creative id="X" AdID="Y">
      <Linear><Duration>00:00:05</Duration></Linear>
    </Creative>
  </Creatives></InLine></Ad>
</VAST>"""
        creatives = extract_creatives(xml)
        self.assertEqual(len(creatives), 1)
        self.assertEqual(creatives[0]["media_url"], "")

    def test_non_http_impression_ignored(self):
        xml = """\
<VAST>
  <Ad><InLine>
    <Impression>ftp://not-http.com/imp</Impression>
    <Impression>http://valid.com/imp</Impression>
    <Creatives>
      <Creative id="Z" AdID="ZZ">
        <Linear><Duration>00:00:05</Duration></Linear>
      </Creative>
    </Creatives>
  </InLine></Ad>
</VAST>"""
        creatives = extract_creatives(xml)
        imps = creatives[0]["impressions"]
        self.assertEqual(len(imps), 1)
        self.assertIn("valid.com", imps[0])

    def test_error_tag_not_in_impressions(self):
        xml = """\
<VAST>
  <Ad><InLine>
    <Error>http://error.example.com/err</Error>
    <Impression>http://imp.example.com/imp</Impression>
    <Creatives>
      <Creative id="E" AdID="EE">
        <Linear><Duration>00:00:05</Duration></Linear>
      </Creative>
    </Creatives>
  </InLine></Ad>
</VAST>"""
        creatives = extract_creatives(xml)
        imps = creatives[0]["impressions"]
        self.assertEqual(len(imps), 1)
        self.assertFalse(any("error.example.com" in u for u in imps))


# ---------------------------------------------------------------------------
# format_creatives (writer)
# ---------------------------------------------------------------------------

class TestFormatCreatives(unittest.TestCase):

    def setUp(self):
        self.creatives = extract_creatives(_VAST_XML)
        self.text = format_creatives(self.creatives)

    def test_headline_present(self):
        self.assertIn("=== Creatives Extracted ===", self.text)

    def test_creative_id_in_output(self):
        self.assertIn("cre-1", self.text)

    def test_ad_id_in_output(self):
        self.assertIn("ad-001", self.text)

    def test_duration_in_output(self):
        self.assertIn("00:00:30", self.text)

    def test_media_url_in_output(self):
        self.assertIn("hd.mp4", self.text)

    def test_tracking_event_labels(self):
        for ev in ("start", "firstQuartile", "midpoint", "thirdQuartile", "complete"):
            self.assertIn(ev + " (" , self.text)

    def test_impressions_show_count(self):
        self.assertIn("Default Impressions (", self.text)

    def test_urls_are_numbered(self):
        self.assertIn("1. http", self.text)

    def test_none_placeholder_when_no_urls(self):
        self.assertIn("- None", self.text)


if __name__ == "__main__":
    unittest.main()
