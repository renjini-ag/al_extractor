"""Writer for extracted URL query parameters.

Formats the parameter dict produced by ``parse_query_params`` into a human-
readable text file with one ``key = value`` line per entry.
"""

from __future__ import annotations

from collections import OrderedDict
from pathlib import Path


def format_params(params: OrderedDict, headline: str = "=== URL Request Parameters ===") -> str:
    """Return the formatted parameter block as a string.

    Parameters
    ----------
    params:
        ``OrderedDict`` returned by ``parse_query_params``.  Values may be
        plain strings (``"first"`` policy) or lists of strings (``"list"``
        policy).
    headline:
        Optional header line prepended to the output.

    Returns
    -------
    str
        Formatted text with a trailing newline.
    """
    lines: list[str] = []
    if headline:
        lines.append(headline)
    for key in params:  # already sorted by the extractor
        val = params[key]
        if isinstance(val, list):
            for v in val:
                lines.append(f"{key} = {v}")
        else:
            lines.append(f"{key} = {val}")
    return "\n".join(lines) + "\n"


def write_params(
    params: OrderedDict,
    out_path: str | Path,
    headline: str = "=== URL Request Parameters ===",
) -> str:
    """Format *params* and write the result to *out_path* (UTF-8).

    Returns the formatted text so callers can also print it without re-reading.
    """
    text = format_params(params, headline=headline)
    Path(out_path).write_text(text, encoding="utf-8")
    return text
