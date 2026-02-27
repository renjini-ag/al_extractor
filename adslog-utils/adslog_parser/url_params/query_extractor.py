"""Query-parameter extractor.

Parses the query string of a URL into an ``OrderedDict`` of decoded values.
Duplicate-key handling is caller-controlled via *duplicate_policy*.
"""

from __future__ import annotations

from collections import OrderedDict
from urllib.parse import parse_qsl, unquote_plus


def parse_query_params(
    url: str,
    duplicate_policy: str = "first",
) -> OrderedDict:
    """Parse query parameters from *url* into an ``OrderedDict``.

    Parameters
    ----------
    url:
        The full URL string (may contain scheme, host, path, and query).
    duplicate_policy:
        ``"first"``  – when the same key appears more than once, keep only
                        the first value (result values are plain ``str``).
        ``"list"``   – accumulate all values for each key into a ``list``
                        (result values are always ``list[str]``).

    Returns
    -------
    OrderedDict
        Keys are sorted alphabetically for deterministic output.  Values are
        URL-decoded strings (or lists of strings when *duplicate_policy* is
        ``"list"``).  Returns an empty ``OrderedDict`` when *url* has no
        query component.
    """
    if "?" not in url:
        return OrderedDict()

    # Isolate the query string; strip any fragment anchor (#...)
    query_string = url.split("?", 1)[1].split("#")[0]

    # parse_qsl returns (key, value) pairs in order; values are percent-decoded
    pairs = parse_qsl(query_string, keep_blank_values=True, strict_parsing=False)

    # Accumulate into an intermediate dict to handle duplicates
    raw: dict[str, list[str]] = {}
    for key, value in pairs:
        decoded_value = unquote_plus(value) if "%" in value else value
        raw.setdefault(key, []).append(decoded_value)

    # Build result sorted by key
    result: OrderedDict = OrderedDict()
    for key in sorted(raw.keys()):
        values = raw[key]
        if duplicate_policy == "list":
            result[key] = values
        else:  # "first" (default)
            result[key] = values[0]

    return result
