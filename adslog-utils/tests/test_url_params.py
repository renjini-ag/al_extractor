"""Unit tests for URL parameter extraction.

Covers:
- find_first_url_index: single-line URL, multi-line wrapped URL, missing URL
- collect_wrapped_url: stop-marker termination, empty-line termination
- parse_query_params: basic params, duplicate key with "first", duplicate key with "list"
- is_stop_marker / looks_like_param_line validators
"""

import unittest

from adslog_parser.url_params.url_finder import find_first_url_index, collect_wrapped_url
from adslog_parser.url_params.query_extractor import parse_query_params
from adslog_parser.url_params.validators import is_stop_marker, looks_like_param_line


# ---------------------------------------------------------------------------
# find_first_url_index
# ---------------------------------------------------------------------------

class TestFindFirstUrlIndex(unittest.TestCase):

    def test_single_line_url(self):
        lines = [
            "some log text",
            "GET https://example.com/path?foo=1&bar=2",
            "Http Code: 200",
        ]
        self.assertEqual(find_first_url_index(lines), 1)

    def test_first_of_multiple_urls(self):
        lines = [
            "https://first.example.com/?a=1",
            "https://second.example.com/?b=2",
        ]
        self.assertEqual(find_first_url_index(lines), 0)

    def test_returns_none_when_no_url(self):
        lines = ["no url here", "Server Time: 10ms", "just text"]
        self.assertIsNone(find_first_url_index(lines))

    def test_skips_url_without_query(self):
        lines = [
            "https://noquerystring.com/path",
            "https://has-query.com/path?x=1",
        ]
        self.assertEqual(find_first_url_index(lines), 1)

    def test_empty_list(self):
        self.assertIsNone(find_first_url_index([]))


# ---------------------------------------------------------------------------
# collect_wrapped_url
# ---------------------------------------------------------------------------

class TestCollectWrappedUrl(unittest.TestCase):

    def test_single_line_url(self):
        lines = [
            "prefix: https://example.com/path?foo=1&bar=2",
            "Server Time: 5ms",
        ]
        url = collect_wrapped_url(lines, 0)
        self.assertIn("https://example.com/path?foo=1&bar=2", url)

    def test_wrapped_url_stops_at_server_time(self):
        lines = [
            "https://example.com/path?foo=1",
            "&bar=2&baz=3",
            "Server Time: 5ms",
        ]
        url = collect_wrapped_url(lines, 0)
        self.assertIn("foo=1", url)
        self.assertIn("bar=2", url)
        self.assertNotIn("Server Time", url)

    def test_wrapped_url_stops_at_http_code(self):
        lines = [
            "https://ads.example.com/request?id=abc",
            "&size=300x250",
            "Http Code: 200",
        ]
        url = collect_wrapped_url(lines, 0)
        self.assertIn("id=abc", url)
        self.assertIn("size=300x250", url)
        self.assertNotIn("Http Code", url)

    def test_wrapped_url_stops_at_xml(self):
        lines = [
            "https://example.com/?x=1",
            "&y=2",
            "<?xml version='1.0'?>",
        ]
        url = collect_wrapped_url(lines, 0)
        self.assertIn("x=1", url)
        self.assertNotIn("<?xml", url)

    def test_wrapped_url_stops_at_vmap(self):
        lines = [
            "https://example.com/?x=1",
            "<vmap:VMAP>",
        ]
        url = collect_wrapped_url(lines, 0)
        self.assertIn("x=1", url)
        self.assertNotIn("<vmap", url)

    def test_empty_line_stops_wrapping(self):
        lines = [
            "https://example.com/?a=1",
            "&b=2",
            "",
            "&c=3",  # should not be collected
        ]
        url = collect_wrapped_url(lines, 0)
        self.assertIn("b=2", url)
        self.assertNotIn("c=3", url)

    def test_line_without_http_returns_empty(self):
        lines = ["just text no url"]
        url = collect_wrapped_url(lines, 0)
        self.assertEqual(url, "")


# ---------------------------------------------------------------------------
# parse_query_params
# ---------------------------------------------------------------------------

class TestParseQueryParams(unittest.TestCase):

    def test_basic_params(self):
        url = "https://example.com/path?name=Alice&age=30"
        params = parse_query_params(url)
        self.assertEqual(params["name"], "Alice")
        self.assertEqual(params["age"], "30")

    def test_no_query_string_returns_empty(self):
        url = "https://example.com/path"
        params = parse_query_params(url)
        self.assertEqual(len(params), 0)

    def test_duplicate_first_policy(self):
        url = "https://example.com/?color=red&color=blue&color=green"
        params = parse_query_params(url, duplicate_policy="first")
        self.assertEqual(params["color"], "red")

    def test_duplicate_list_policy(self):
        url = "https://example.com/?color=red&color=blue&color=green"
        params = parse_query_params(url, duplicate_policy="list")
        self.assertIsInstance(params["color"], list)
        self.assertEqual(params["color"], ["red", "blue", "green"])

    def test_sorted_keys(self):
        url = "https://example.com/?z=last&a=first&m=mid"
        params = parse_query_params(url)
        self.assertEqual(list(params.keys()), ["a", "m", "z"])

    def test_url_encoded_value(self):
        url = "https://example.com/?msg=hello%20world"
        params = parse_query_params(url)
        self.assertIn("msg", params)

    def test_fragment_stripped(self):
        url = "https://example.com/?x=1#section"
        params = parse_query_params(url)
        self.assertNotIn("#section", str(params))


# ---------------------------------------------------------------------------
# validators
# ---------------------------------------------------------------------------

class TestValidators(unittest.TestCase):

    def test_is_stop_marker_server_time(self):
        self.assertTrue(is_stop_marker("Server Time: 10ms"))
        self.assertTrue(is_stop_marker("server time: 10ms"))  # case-insensitive

    def test_is_stop_marker_http_code(self):
        self.assertTrue(is_stop_marker("Http Code: 200"))
        self.assertTrue(is_stop_marker("HTTP CODE: 200"))

    def test_is_stop_marker_xml(self):
        self.assertTrue(is_stop_marker("<?xml version='1.0'?>"))

    def test_is_stop_marker_vmap(self):
        self.assertTrue(is_stop_marker("<vmap:VMAP>"))
        self.assertTrue(is_stop_marker("<VMAP>"))

    def test_is_stop_marker_vast(self):
        self.assertTrue(is_stop_marker("<VAST version='3.0'>"))

    def test_is_not_stop_marker(self):
        self.assertFalse(is_stop_marker("https://example.com/?q=1"))
        self.assertFalse(is_stop_marker("&param=value"))

    def test_looks_like_param_line_with_equals(self):
        self.assertTrue(looks_like_param_line("key=value"))

    def test_looks_like_param_line_with_ampersand(self):
        self.assertTrue(looks_like_param_line("&key=value"))

    def test_looks_like_param_line_with_http(self):
        self.assertTrue(looks_like_param_line("https://example.com/"))

    def test_looks_like_param_line_empty(self):
        self.assertFalse(looks_like_param_line(""))
        self.assertFalse(looks_like_param_line("   "))

    def test_looks_like_param_line_plain_text(self):
        self.assertFalse(looks_like_param_line("just plain text"))


if __name__ == "__main__":
    unittest.main()
