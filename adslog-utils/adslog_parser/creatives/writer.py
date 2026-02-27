"""Writer for extracted VAST/VMAP creatives.

Formats the list of creative dicts produced by ``extract_creatives`` into a
human-readable text file.
"""

from __future__ import annotations

from pathlib import Path

_TRACKING_EVENTS: tuple[str, ...] = (
    "start",
    "firstQuartile",
    "midpoint",
    "thirdQuartile",
    "complete",
)


def format_creatives(
    creatives: list[dict],
    headline: str = "=== Creatives Extracted ===",
) -> str:
    """Return the formatted creative block as a string.

    Output layout per creative::

        Creative ID: <id>  |  Ad ID: <ad_id>  |  Duration: <HH:MM:SS>
        MediaFile: <url>
        Default Impressions:
          <url>
          ...  (or "- None")
        Tracking URLs:
          start:
            <url>  (or "- None")
          firstQuartile:
            ...
          midpoint:
          thirdQuartile:
          complete:
    """
    lines: list[str] = [headline, ""]

    for c in creatives:
        cid = c.get("creative_id", "")
        aid = c.get("ad_id", "")
        dur = c.get("duration", "")
        murl = c.get("media_url", "")
        imps: list[str] = c.get("impressions", [])
        tracking: dict[str, list[str]] = c.get("tracking", {})

        lines.append(f"Creative ID: {cid}  |  Ad ID: {aid}  |  Duration: {dur}")
        lines.append(f"MediaFile: {murl}")
        imp_count = len(imps)
        lines.append(f"Default Impressions ({imp_count}):")
        if imps:
            for i, url in enumerate(imps, 1):
                lines.append(f"  {i}. {url}")
        else:
            lines.append("  - None")

        lines.append("Tracking URLs:")
        for event in _TRACKING_EVENTS:
            urls = tracking.get(event, [])
            url_count = len(urls)
            lines.append(f"  {event} ({url_count}):")
            if urls:
                for i, url in enumerate(urls, 1):
                    lines.append(f"    {i}. {url}")
            else:
                lines.append("    - None")

        lines.append("")  # blank separator between creatives

    return "\n".join(lines) + "\n"


def write_creatives(
    creatives: list[dict],
    out_path: str | Path,
    headline: str = "=== Creatives Extracted ===",
) -> str:
    """Format *creatives* and write the result to *out_path* (UTF-8).

    Returns the formatted text.
    """
    text = format_creatives(creatives, headline=headline)
    Path(out_path).write_text(text, encoding="utf-8")
    return text
