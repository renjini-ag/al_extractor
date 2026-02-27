"""Validators and helpers for URL-parameter extraction.

Provides predicates used by both the finder and the CLI to decide whether a
log line is a URL continuation or a stop boundary.
"""

from __future__ import annotations

# Default stop-marker prefixes (case-insensitive)
DEFAULT_STOP_MARKERS: list[str] = [
    "server time",
    "http code",
    "<?xml",
    "<vmap",
    "<vast",
]


def is_stop_marker(line: str, stop_markers: list[str] | None = None) -> bool:
    """Return True when *line* starts with one of the stop-marker prefixes.

    Comparison is case-insensitive; leading whitespace is stripped first.
    Uses ``DEFAULT_STOP_MARKERS`` when *stop_markers* is not supplied.
    """
    markers = stop_markers if stop_markers is not None else DEFAULT_STOP_MARKERS
    lower = line.strip().lower()
    return any(lower.startswith(m.lower()) for m in markers)


def looks_like_param_line(line: str) -> bool:
    """Return True when *line* resembles part of a URL or query string.

    A line qualifies when it is non-empty and contains at least one of:
    ``=``, ``&``, ``?``, or starts with ``http``.
    """
    s = line.strip()
    if not s:
        return False
    return s.startswith("http") or "=" in s or "&" in s or "?" in s
