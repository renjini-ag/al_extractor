"""VMAP/VAST creative extractor.

Parses an XML string (VMAP or VAST) using only ``xml.etree.ElementTree``
and extracts per-creative metadata.  All tag comparisons are
**namespace-agnostic** – the local name (after the closing ``}``) is used.

Extracted fields per creative:
    creative_id  – ``id`` attribute of ``<Creative>``
    ad_id        – ``AdID`` attribute of ``<Creative>``
    duration     – text of ``<Linear><Duration>``
    media_url    – text of the **last** ``<MediaFile>`` under the creative
    impressions  – list of http-URLs from ``<Impression>`` tags only
    tracking     – dict keyed by event name → list[str] of http-URLs;
                   events: start, firstQuartile, midpoint, thirdQuartile, complete
"""

from __future__ import annotations

import xml.etree.ElementTree as ET

_TRACKING_EVENTS: tuple[str, ...] = (
    "start",
    "firstQuartile",
    "midpoint",
    "thirdQuartile",
    "complete",
)


# ---------------------------------------------------------------------------
# Internal helpers
# ---------------------------------------------------------------------------

def _local(tag: str) -> str:
    """Strip XML namespace prefix, e.g. ``'{ns}Tag'`` → ``'Tag'``."""
    if tag.startswith("{"):
        return tag.split("}", 1)[1]
    return tag


def _iter_local(element: ET.Element, local_name: str):
    """Yield all descendants (including *element*) whose local tag == *local_name*."""
    for child in element.iter():
        if _local(child.tag) == local_name:
            yield child


def _text(element: ET.Element | None) -> str:
    """Return stripped text of *element*, or ``''`` when element is ``None``."""
    if element is None or not element.text:
        return ""
    return element.text.strip()


# ---------------------------------------------------------------------------
# Public API
# ---------------------------------------------------------------------------

def extract_creatives(xml_text: str) -> list[dict]:
    """Parse *xml_text* and return a list of creative dicts.

    Never raises; returns ``[]`` on any parse error.

    Each dict has keys:
    ``creative_id``, ``ad_id``, ``duration``, ``media_url``,
    ``impressions``, ``tracking``.
    """
    try:
        root = ET.fromstring(xml_text)
    except ET.ParseError:
        return []

    creatives: list[dict] = []

    # VAST structure: Ad > InLine > [Impression*, Creatives > Creative*]
    # <Impression> lives at the InLine/Wrapper level, NOT inside <Creative>.
    # Collect impressions per Ad, then apply them to all creatives in that Ad.
    for ad_el in _iter_local(root, "Ad"):
        # Collect Impression URLs from direct children of InLine and Wrapper.
        ad_impressions: list[str] = []
        for container_tag in ("InLine", "Wrapper"):
            for container_el in _iter_local(ad_el, container_tag):
                for child in container_el:
                    if _local(child.tag) == "Impression":
                        url = _text(child)
                        if url and url.startswith("http"):
                            ad_impressions.append(url)

        for creative_el in _iter_local(ad_el, "Creative"):
            creative_id = creative_el.get("id", "")
            ad_id = creative_el.get("AdID", "")

            # --- Duration ---
            duration = ""
            for linear_el in _iter_local(creative_el, "Linear"):
                for dur_el in _iter_local(linear_el, "Duration"):
                    dur_text = _text(dur_el)
                    if dur_text:
                        duration = dur_text
                        break
                if duration:
                    break

            # --- Last MediaFile URL ---
            media_url = ""
            media_files = list(_iter_local(creative_el, "MediaFile"))
            if media_files:
                media_url = _text(media_files[-1])

            # --- Tracking URLs ---
            tracking: dict[str, list[str]] = {ev: [] for ev in _TRACKING_EVENTS}
            for tr_el in _iter_local(creative_el, "Tracking"):
                event = tr_el.get("event", "")
                if event in tracking:
                    url = _text(tr_el)
                    if url.startswith("http"):
                        tracking[event].append(url)

            creatives.append(
                {
                    "creative_id": creative_id,
                    "ad_id": ad_id,
                    "duration": duration,
                    "media_url": media_url,
                    "impressions": ad_impressions,
                    "tracking": tracking,
                }
            )

    return creatives
