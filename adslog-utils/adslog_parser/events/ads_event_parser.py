"""ADS event parser – per-second collector and event-specific field extractors.

All public functions are tolerant of malformed / short token lists and will
never raise on bad input.
"""

from __future__ import annotations

from .tokenizers import parse_line, split_tokens, safe_int

# Events we care about
ALLOWED_EVENTS = frozenset(
    {
        "BreakDescriptor",
        "Playlist",
        "Cue",
        "AdBreakResult",
        "Entered",
        "Tier2AdEntered",
        "Exited",
        "Tier2AdExited",
    }
)


# ---- helpers ---------------------------------------------------------------

def _tok(tokens: list[str], idx: int) -> str | None:
    """Safe index into *tokens*; returns ``None`` when out of range."""
    if 0 <= idx < len(tokens):
        return tokens[idx] if tokens[idx] != "" else None
    return None


def _tok_raw(tokens: list[str], idx: int) -> str | None:
    """Safe index that preserves empty strings (needed for LEAP detection)."""
    if 0 <= idx < len(tokens):
        return tokens[idx]
    return None


# ---- public API ------------------------------------------------------------

def match_second(app_ts: str, target_app_second: str | None) -> bool:
    """Return True when *app_ts* starts with *target_app_second*."""
    if not target_app_second:
        return False
    return app_ts.startswith(target_app_second)


def parse_playlist(tokens: list[str]) -> dict:
    """Extract Playlist-specific fields from *tokens*.

    Token layout:
      [0] session_id  [1] unknown  [2] break_id  [3] total_ads
      [4] duration_ms  [5..5+N-1] ad_ids  [5+N..5+2N-1] ad_durations
    LEAP when last token is empty string.
    """
    dur = safe_int(_tok(tokens, 4))
    total_ads = safe_int(_tok(tokens, 3)) or 0

    # Build per-ad list for non-LEAP playlists that carry ad IDs + durations
    ad_list: list[dict] = []
    if total_ads > 0:
        ad_start = 5
        dur_start = 5 + total_ads
        for i in range(total_ads):
            ad_id_v = safe_int(_tok(tokens, ad_start + i))
            ad_dur_v = safe_int(_tok(tokens, dur_start + i))
            ad_list.append({"ad_id": ad_id_v, "duration_ms": ad_dur_v})

    return {
        "ad_session_id": safe_int(_tok(tokens, 0)),
        "break_id": safe_int(_tok(tokens, 2)),
        "total_ads": total_ads,
        "duration_ms": dur,
        "duration_sec": dur // 1000 if dur is not None else None,
        "leap": _tok_raw(tokens, len(tokens) - 1) == "" if tokens else False,
        "ad_list": ad_list,
    }


def parse_adbreak_result(tokens: list[str]) -> dict:
    """Extract AdBreakResult-specific fields from *tokens*."""
    exttxid: str | None = _tok(tokens, len(tokens) - 1) if tokens else None
    return {
        "status": _tok(tokens, 0),
        "network": _tok(tokens, 1),
        "session_id": safe_int(_tok(tokens, 2)),
        "break_id": safe_int(_tok(tokens, 3)),
        "exttxid": exttxid,
    }


def extract_ids(event: str, tokens: list[str]) -> dict:
    """Best-effort extraction of session_id / break_id / ad_id for any event.

    Uses the per-event token-index map from the spec.  Never raises.
    """
    sid: int | None = None
    bid: int | None = None
    aid: int | None = None

    try:
        if event == "Playlist":
            sid = safe_int(_tok(tokens, 0))
            bid = safe_int(_tok(tokens, 2))
        elif event == "BreakDescriptor":
            sid = safe_int(_tok(tokens, 1))
            bid = safe_int(_tok(tokens, 3))
        elif event == "Cue":
            sid = safe_int(_tok(tokens, 1))
            bid = safe_int(_tok(tokens, 3))
        elif event == "Entered":
            sid = safe_int(_tok(tokens, 1))
            aid = safe_int(_tok(tokens, 3))
            bid = safe_int(_tok(tokens, 4))
        elif event == "Tier2AdEntered":
            sid = safe_int(_tok(tokens, 0))
            bid = safe_int(_tok(tokens, 2))
            aid = safe_int(_tok(tokens, 3))
        elif event == "Exited":
            sid = safe_int(_tok(tokens, 1))
            bid = safe_int(_tok(tokens, 3))
            aid = safe_int(_tok(tokens, 4))
        elif event == "Tier2AdExited":
            sid = safe_int(_tok(tokens, 0))
            bid = safe_int(_tok(tokens, 2))
            aid = safe_int(_tok(tokens, 3))
        elif event == "AdBreakResult":
            sid = safe_int(_tok(tokens, 2))
            bid = safe_int(_tok(tokens, 3))
    except Exception:  # pragma: no cover – defensive
        pass

    return {"session_id": sid, "break_id": bid, "ad_id": aid}


def collect_events_at_second(
    lines: list[str],
    target_app_second: str | None,
) -> list[dict]:
    """Return normalised event dicts for every ADS line matching *target_app_second*.

    Each dict has keys: ``kind``, ``app_ts``, ``session_id``, ``break_id``,
    ``ad_id``, ``details``.
    """
    results: list[dict] = []
    for line in lines:
        parsed = parse_line(line)
        if parsed is None:
            continue
        app_ts = parsed["app_ts"]
        event = parsed["event"]
        if event not in ALLOWED_EVENTS:
            continue
        if not match_second(app_ts, target_app_second):
            continue

        tokens = split_tokens(parsed["payload_raw"])
        ids = extract_ids(event, tokens)

        details: dict = {}
        if event == "Playlist":
            details = parse_playlist(tokens)
        elif event == "AdBreakResult":
            details = parse_adbreak_result(tokens)

        results.append(
            {
                "kind": event,
                "app_ts": app_ts,
                "session_id": ids["session_id"],
                "break_id": ids["break_id"],
                "ad_id": ids["ad_id"],
                "details": details,
            }
        )
    return results
