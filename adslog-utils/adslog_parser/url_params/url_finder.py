"""URL finder – locates the first URL with query parameters in a log file.

The URL may be split (wrapped) across multiple consecutive lines.  This
module provides two pure functions:

* ``find_first_url_index``  – return the line index where the URL starts.
* ``collect_wrapped_url``   – join the URL line(s) into a single string.
"""

from __future__ import annotations

from .validators import is_stop_marker, DEFAULT_STOP_MARKERS


def find_first_url_index(lines: list[str]) -> int | None:
    """Return the 0-based index of the first line that contains a URL with '?'.

    A line qualifies when it contains ``http`` (case-insensitive) **and** a
    ``?`` character.  Returns ``None`` when no such line is found.
    """
    for i, line in enumerate(lines):
        lower = line.lower()
        if "?" in lower and ("http://" in lower or "https://" in lower):
            return i
    return None


def collect_wrapped_url(
    lines: list[str],
    start_index: int,
    stop_markers: list[str] | None = None,
) -> str:
    """Collect and join a (possibly wrapped) URL starting at *start_index*.

    Starting at *start_index*, lines are stripped and concatenated **without**
    a separator until a stop-marker line is encountered (exclusive).  The URL
    substring is extracted from the first line by locating the earliest
    ``http`` occurrence; subsequent lines are appended verbatim (stripped).

    Parameters
    ----------
    lines:
        All log lines (read with ``splitlines()``).
    start_index:
        Index of the line on which the URL begins (from
        ``find_first_url_index``).
    stop_markers:
        Optional override for stop-marker prefixes; defaults to
        ``DEFAULT_STOP_MARKERS``.

    Returns
    -------
    str
        The full URL as a single string, or an empty string when the start
        line contains no ``http`` fragment.
    """
    markers = stop_markers if stop_markers is not None else DEFAULT_STOP_MARKERS
    parts: list[str] = []

    for idx, line in enumerate(lines[start_index:], start=start_index):
        stripped = line.strip()

        # Stop when we hit a boundary marker
        if idx > start_index and is_stop_marker(stripped, markers):
            break

        if idx == start_index:
            # Extract URL fragment from the first line (starts at first "http")
            lower = stripped.lower()
            http_pos = lower.find("https://")
            if http_pos == -1:
                http_pos = lower.find("http://")
            if http_pos == -1:
                return ""  # no URL on the designated line
            parts.append(stripped[http_pos:])
        else:
            # Continuation line: stop if it looks like a new log entry or stop marker
            if is_stop_marker(stripped, markers):
                break
            # An empty line or a line that clearly isn't a URL fragment ends wrapping
            if not stripped:
                break
            parts.append(stripped)

    return "".join(parts)
