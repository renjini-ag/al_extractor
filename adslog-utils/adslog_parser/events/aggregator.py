"""ADS event aggregator – Session → Break rollup with derived metrics.

Builds a nested ``dict[session_id_str][break_id_str]`` structure from raw
log lines and computes per-break rollups (unique ads, FIFO durations, etc.).
"""

from __future__ import annotations

from collections import defaultdict
from datetime import datetime

from .tokenizers import parse_line, split_tokens, safe_int
from .ads_event_parser import (
    ALLOWED_EVENTS,
    extract_ids,
    parse_playlist,
    parse_adbreak_result,
)

# ---- timestamp helper ------------------------------------------------------

_TS_FMT = "%Y-%m-%d %H:%M:%S,%f"


def _parse_ts(ts_str: str) -> datetime | None:
    """Parse an app_ts string; return *None* on any failure."""
    try:
        return datetime.strptime(ts_str, _TS_FMT)
    except (ValueError, TypeError):
        return None


def _find_exttxid(tokens: list[str]) -> str | None:
    """Return last token that ends with '_detail', else None."""
    for tok in reversed(tokens):
        if tok and tok.endswith("_detail"):
            return tok
    return None


# ---- empty break bucket ----------------------------------------------------

def _empty_break() -> dict:
    return {
        "first_seen_app": None,
        "playlist": None,
        "break_descriptor": None,
        "cues": [],
        "adbreak_results": [],
        "adbreak_result_latest": None,
        "adbreak_result_success": None,
        "entries": [],
        "exits": [],
        "derived": {
            "unique_ads": 0,
            "entry_exit_pairs": 0,
            "durations_per_ad": {},
            "anomalies": [],
        },
    }


# ---- derived rollup --------------------------------------------------------

def _compute_derived(brk: dict) -> None:
    """Compute derived metrics in-place for a single break bucket."""
    # unique_ads – distinct non-None ad_ids across entries + exits
    ad_ids: set[int] = set()
    for rec in brk["entries"] + brk["exits"]:
        if rec["ad_id"] is not None:
            ad_ids.add(rec["ad_id"])
    brk["derived"]["unique_ads"] = len(ad_ids)

    # FIFO match Entered → Exited by ad_id
    # Build queues of entry timestamps per ad_id
    entry_queues: dict[int, list[str]] = defaultdict(list)
    for rec in brk["entries"]:
        if rec["ad_id"] is not None:
            entry_queues[rec["ad_id"]].append(rec["app_ts"])

    durations: dict[str, float] = {}
    pairs = 0
    anomalies: list[str] = []

    for rec in brk["exits"]:
        aid = rec["ad_id"]
        if aid is None:
            continue
        if not entry_queues.get(aid):
            anomalies.append(f"Exit without matching entry for ad_id={aid}")
            continue
        entry_ts_str = entry_queues[aid].pop(0)
        exit_ts_str = rec["app_ts"]
        dt_enter = _parse_ts(entry_ts_str)
        dt_exit = _parse_ts(exit_ts_str)
        if dt_enter is None or dt_exit is None:
            continue
        delta = (dt_exit - dt_enter).total_seconds()
        if delta < 0:
            anomalies.append(
                f"Negative duration ({delta:.3f}s) for ad_id={aid}"
            )
        durations[str(aid)] = round(delta, 3)
        pairs += 1

    # Check for unmatched entries
    for aid, remaining in entry_queues.items():
        if remaining:
            anomalies.append(
                f"Entry without matching exit for ad_id={aid} "
                f"({len(remaining)} unmatched)"
            )

    brk["derived"]["durations_per_ad"] = durations
    brk["derived"]["entry_exit_pairs"] = pairs
    brk["derived"]["anomalies"] = anomalies


# ---- public API ------------------------------------------------------------

def aggregate_all(lines: list[str]) -> dict:
    """Parse all *lines* and return the full Session → Break aggregation dict.

    Keys are **strings** (session_id → break_id), values are break buckets
    with derived metrics already computed.
    """
    data: dict[str, dict[str, dict]] = {}

    for line in lines:
        parsed = parse_line(line)
        if parsed is None:
            continue
        event = parsed["event"]
        if event not in ALLOWED_EVENTS:
            continue

        tokens = split_tokens(parsed["payload_raw"])
        ids = extract_ids(event, tokens)
        app_ts: str = parsed["app_ts"]

        sid = ids["session_id"]
        bid = ids["break_id"]
        if sid is None or bid is None:
            continue  # can't bucket without both keys

        sid_s = str(sid)
        bid_s = str(bid)

        if sid_s not in data:
            data[sid_s] = {}
        if bid_s not in data[sid_s]:
            data[sid_s][bid_s] = _empty_break()

        brk = data[sid_s][bid_s]

        # first_seen_app
        if brk["first_seen_app"] is None:
            brk["first_seen_app"] = app_ts

        # Route by event type
        payload_raw = parsed["payload_raw"]
        if event == "Playlist":
            pl = parse_playlist(tokens)
            pl["raw"] = payload_raw
            brk["playlist"] = pl

        elif event == "BreakDescriptor":
            brk["break_descriptor"] = payload_raw

        elif event == "Cue":
            brk["cues"].append({"app_ts": app_ts, "raw": payload_raw})

        elif event == "AdBreakResult":
            abr = parse_adbreak_result(tokens)
            rec = {
                "app_ts": app_ts,
                "status": abr["status"],
                "network": abr["network"],
                "exttxid": abr["exttxid"],
                "raw": payload_raw,
            }
            brk["adbreak_results"].append(rec)
            brk["adbreak_result_latest"] = rec
            if abr["status"] == "SpliceSuccess":
                brk["adbreak_result_success"] = rec

        elif event in ("Entered", "Tier2AdEntered"):
            is_t2 = event == "Tier2AdEntered"
            channel_id = safe_int(tokens[1] if len(tokens) > 1 else None) if is_t2 else None
            exttxid = _find_exttxid(tokens) if is_t2 else None
            brk["entries"].append({
                "kind": event,
                "ad_id": ids["ad_id"],
                "app_ts": app_ts,
                "channel_id": channel_id,
                "exttxid": exttxid,
                "raw": payload_raw,
            })

        elif event in ("Exited", "Tier2AdExited"):
            is_t2 = event == "Tier2AdExited"
            channel_id = safe_int(tokens[1] if len(tokens) > 1 else None) if is_t2 else None
            exttxid = _find_exttxid(tokens) if is_t2 else None
            brk["exits"].append({
                "kind": event,
                "ad_id": ids["ad_id"],
                "app_ts": app_ts,
                "channel_id": channel_id,
                "exttxid": exttxid,
                "raw": payload_raw,
            })

    # Compute derived for every break
    for sid_s in data:
        for bid_s in data[sid_s]:
            _compute_derived(data[sid_s][bid_s])

    return data


def aggregate_for_break(lines: list[str], break_id: str) -> dict:
    """Return aggregation filtered to a single *break_id* (string compare).

    The returned dict has the same shape as ``aggregate_all`` but only
    contains entries where the break_id key matches *break_id*.
    """
    full = aggregate_all(lines)
    result: dict[str, dict[str, dict]] = {}
    bid_s = str(break_id)
    for sid_s, breaks in full.items():
        if bid_s in breaks:
            if sid_s not in result:
                result[sid_s] = {}
            result[sid_s][bid_s] = breaks[bid_s]
    return result
