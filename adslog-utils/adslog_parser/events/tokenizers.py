"""Tokenizers for ADS event log lines.

Provides low-level helpers to split a raw syslog-style line into its ADS
components: application timestamp, event name, and comma-separated payload.
"""

from __future__ import annotations

import re

# ---------------------------------------------------------------------------
# Regex: everything before "ADS:" is ignored.  Then we capture:
#   app_ts  – YYYY-MM-DD HH:MM:SS,mmm
#   event   – word chars (letters/digits/underscore)
#   payload – everything after the first colon following the event name
# ---------------------------------------------------------------------------
_LINE_RE = re.compile(
    r"""
    ADS:\s*
    (?P<app_ts>\d{4}-\d{2}-\d{2}\s+\d{2}:\d{2}:\d{2},\d{3})
    \s*-\s*
    (?P<event>[A-Za-z0-9]+)
    :
    (?P<payload_raw>.*)
    """,
    re.VERBOSE,
)


def parse_line(line: str) -> dict | None:
    """Parse a single log line and return its ADS components.

    Returns
    -------
    dict  with keys ``app_ts``, ``event``, ``payload_raw``
    None  if the line does not match the ADS format.
    """
    if not line:
        return None
    m = _LINE_RE.search(line)
    if not m:
        return None
    return {
        "app_ts": m.group("app_ts"),
        "event": m.group("event"),
        "payload_raw": m.group("payload_raw"),
    }


def split_tokens(payload_raw: str) -> list[str]:
    """Split a comma-separated payload, stripping whitespace but keeping empties.

    Empty tokens (e.g. from trailing commas) are preserved – this is how we
    detect LEAP playlists.
    """
    return [tok.strip() for tok in payload_raw.split(",")]


def safe_int(x: str | None) -> int | None:
    """Convert *x* to ``int``, returning ``None`` on any failure."""
    if x is None:
        return None
    try:
        return int(x)
    except (ValueError, TypeError):
        return None
