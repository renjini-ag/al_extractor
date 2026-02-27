"""XML block finder for VMAP/VAST payloads.

Scans log lines for the start of an XML document (<?xml …>, <vmap:VMAP …>,
<VMAP …>, or <VAST …>) and returns the XML text as a single string, or
``None`` when no XML block is found.
"""

from __future__ import annotations

# Case-insensitive prefixes that mark the start of an XML block
_XML_START_PREFIXES: tuple[str, ...] = (
    "<?xml",
    "<vmap:vmap",
    "<vmap",
    "<vast",
)


def find_xml_block(lines: list[str]) -> str | None:
    """Return the XML text starting at the first XML-like line in *lines*.

    Detection is case-insensitive.  Everything from the detected start line
    to the last line in *lines* is joined with newlines and returned.
    Returns ``None`` when no XML start marker is found.
    """
    for i, line in enumerate(lines):
        stripped = line.strip().lower()
        if any(stripped.startswith(prefix) for prefix in _XML_START_PREFIXES):
            return "\n".join(lines[i:])
    return None
