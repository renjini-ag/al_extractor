"""CLI entry-point for adslog-utils.

Usage examples
--------------
    python -m cli.adslog events --in ads_event.log --app-second "2026-02-26 21:01:28"
    python -m cli.adslog events --in ads_event.log --aggregate
    python -m cli.adslog events --in ads_event.log --aggregate --json agg.json
    python -m cli.adslog events --in ads_event.log --break 23080889
    python -m cli.adslog params --in log.txt --out request_params.txt --dup-policy first
    python -m cli.adslog creatives --in log.txt --out creatives.txt
"""

from __future__ import annotations

import argparse
import json
import sys
from pathlib import Path

# Allow running from the project root via  python -m cli.adslog
# by ensuring the project root is on sys.path.
_PROJECT_ROOT = Path(__file__).resolve().parent.parent
if str(_PROJECT_ROOT) not in sys.path:
    sys.path.insert(0, str(_PROJECT_ROOT))

from adslog_parser.events.ads_event_parser import collect_events_at_second  # noqa: E402
from adslog_parser.events.aggregator import aggregate_all, aggregate_for_break  # noqa: E402
from adslog_parser.url_params.url_finder import find_first_url_index, collect_wrapped_url  # noqa: E402
from adslog_parser.url_params.query_extractor import parse_query_params  # noqa: E402
from adslog_parser.url_params.writer import write_params  # noqa: E402
from adslog_parser.creatives.xml_finder import find_xml_block  # noqa: E402
from adslog_parser.creatives.creative_extractor import extract_creatives  # noqa: E402
from adslog_parser.creatives.writer import write_creatives  # noqa: E402


# ---------------------------------------------------------------------------
# Text formatters
# ---------------------------------------------------------------------------

def _fmt_per_second(events: list[dict], app_second: str) -> str:
    """Format per-second collector output."""
    lines: list[str] = [f'=== ADS Events @ app="{app_second}" ===']

    groups: dict[str, list[dict]] = {
        "BreakDescriptor": [],
        "Playlist": [],
        "Cue": [],
        "AdBreakResult": [],
        "Entered/Tier2AdEntered": [],
        "Exited/Tier2AdExited": [],
    }

    for ev in events:
        kind = ev["kind"]
        if kind == "BreakDescriptor":
            groups["BreakDescriptor"].append(ev)
        elif kind == "Playlist":
            groups["Playlist"].append(ev)
        elif kind == "Cue":
            groups["Cue"].append(ev)
        elif kind == "AdBreakResult":
            groups["AdBreakResult"].append(ev)
        elif kind in ("Entered", "Tier2AdEntered"):
            groups["Entered/Tier2AdEntered"].append(ev)
        elif kind in ("Exited", "Tier2AdExited"):
            groups["Exited/Tier2AdExited"].append(ev)

    if groups["BreakDescriptor"]:
        lines.append("BreakDescriptor:")
        for ev in groups["BreakDescriptor"]:
            det = str(ev.get("details", ""))[:80]
            lines.append(
                f"  - app_ts={ev['app_ts']} break_id={ev['break_id']} details={det}"
            )

    if groups["Playlist"]:
        lines.append("Playlist:")
        for ev in groups["Playlist"]:
            d = ev.get("details", {})
            lines.append(
                f"  - app_ts={ev['app_ts']} session={ev['session_id']} "
                f"break_id={ev['break_id']} duration_ms={d.get('duration_ms')} "
                f"(duration_sec={d.get('duration_sec')}) leap={d.get('leap')}"
            )

    if groups["Cue"]:
        lines.append("Cue:")
        for ev in groups["Cue"]:
            lines.append(f"  - app_ts={ev['app_ts']} break_id={ev['break_id']}")

    if groups["AdBreakResult"]:
        lines.append("AdBreakResult:")
        for ev in groups["AdBreakResult"]:
            d = ev.get("details", {})
            lines.append(
                f"  - app_ts={ev['app_ts']} status={d.get('status')} "
                f"network={d.get('network')} break_id={ev['break_id']} "
                f"exttxid={d.get('exttxid')}"
            )

    if groups["Entered/Tier2AdEntered"]:
        lines.append("Entered/Tier2AdEntered:")
        for ev in groups["Entered/Tier2AdEntered"]:
            lines.append(
                f"  - app_ts={ev['app_ts']} ad_id={ev['ad_id']} break_id={ev['break_id']}"
            )

    if groups["Exited/Tier2AdExited"]:
        lines.append("Exited/Tier2AdExited:")
        for ev in groups["Exited/Tier2AdExited"]:
            lines.append(
                f"  - app_ts={ev['app_ts']} ad_id={ev['ad_id']} break_id={ev['break_id']}"
            )

    return "\n".join(lines) + "\n"


def _lbl(label: str, value, indent: str) -> str:
    """Left-aligned label/value line."""
    return f"{indent}{label:<18} - {value}"


def _section(title: str, indent: str) -> str:
    return f"{indent}--- {title} ---"


def _fmt_break_bucket(bid: str, brk: dict, indent: str = "    ", sid: str = "") -> list[str]:
    """Format one break bucket with full human-readable detail."""
    lines: list[str] = []
    ind2 = indent + "  "
    ind3 = indent + "    "
    lines.append(f"{indent}Break {bid}")

    pl = brk.get("playlist")
    sid_display = (pl or {}).get("ad_session_id", sid or "n/a")
    first = brk.get("first_seen_app", "")
    lines.append(_section("Playlist", ind2))
    if pl:
        lines.append(_lbl("Event", "Playlist", ind3))
        lines.append(_lbl("app_ts", first or "n/a", ind3))
        lines.append(_lbl("Session id", pl.get("ad_session_id", "n/a"), ind3))
        lines.append(_lbl("Break id", pl.get("break_id", "n/a"), ind3))
        lines.append(_lbl("Total ads", pl.get("total_ads", 0), ind3))
        dur_ms = pl.get("duration_ms", "n/a")
        dur_s  = pl.get("duration_sec", "n/a")
        lines.append(_lbl("Break duration", f"{dur_ms} ms ({dur_s}s)", ind3))
        lines.append(_lbl("LEAP", pl.get("leap"), ind3))
        ad_list = pl.get("ad_list") or []
        for i, ad in enumerate(ad_list, 1):
            lines.append(_lbl(f"Ad {i}", ad.get("ad_id", "n/a"), ind3))
            lines.append(_lbl(f"Ad {i} duration", f"{ad.get('duration_ms', 'n/a')} ms", ind3))
    else:
        lines.append(_lbl("Event", "Playlist", ind3))
        lines.append(_lbl("app_ts", first or "n/a", ind3))
        lines.append(_lbl("Break id", bid, ind3))
        lines.append("  (no Playlist event captured)")

    # --- BreakDescriptor ---
    bd = (brk.get("break_descriptor") or "").strip()
    if bd:
        lines.append(_section("BreakDescriptor", ind2))
        lines.append(f"{ind3}{bd[:120]}")

    # --- Cues ---
    cues = brk.get("cues", [])
    if cues:
        lines.append(_section(f"Cues ({len(cues)})", ind2))
        for c in cues:
            lines.append(_lbl("app_ts", c["app_ts"], ind3))

    # --- AdBreakResults ---
    abrs = brk.get("adbreak_results", [])
    splice_abrs  = [r for r in abrs if r.get("status") == "SpliceSuccess"]
    nocue_abrs   = [r for r in abrs if r.get("status") == "NoCueReceived"]
    reqfail_abrs = [r for r in abrs if r.get("status") == "AdRequestFailed"]
    other_abrs   = [r for r in abrs if r.get("status") not in (
        "SpliceSuccess", "NoCueReceived", "AdRequestFailed")]
    lines.append(_section(f"AdBreakResults ({len(abrs)})", ind2))
    for label, group in (
        ("SpliceSuccess", splice_abrs),
        ("NoCueReceived", nocue_abrs),
        ("AdRequestFailed", reqfail_abrs),
        ("Other", other_abrs),
    ):
        if not group:
            continue
        lines.append(f"{ind3}[{label}] ({len(group)}):")
        for r in group:
            lines.append(_lbl("  app_ts", r["app_ts"], ind3))
            lines.append(_lbl("  Network", r.get("network", "n/a"), ind3))
            lines.append(_lbl("  Exttxid", r.get("exttxid", "n/a"), ind3))

    # --- Entries ---
    ents = brk.get("entries", [])
    lines.append(_section(f"Entries ({len(ents)})", ind2))
    for e in ents:
        kind = e.get("kind", "Entered")
        if kind == "Tier2AdEntered":
            lines.append(f"{ind3}[Tier2AdEntered]")
            lines.append(_lbl("  Event", "Tier 2 Ad Entered", ind3))
            lines.append(_lbl("  app_ts", e["app_ts"], ind3))
            lines.append(_lbl("  Session id", sid_display, ind3))
            lines.append(_lbl("  Channel id", e.get("channel_id", "n/a"), ind3))
            lines.append(_lbl("  Break id", bid, ind3))
            lines.append(_lbl("  Ad id", e.get("ad_id", "n/a"), ind3))
            lines.append(_lbl("  Exttxid", e.get("exttxid", "n/a"), ind3))
        else:
            lines.append(f"{ind3}[Entered]")
            lines.append(_lbl("  Event", "Ad Entered", ind3))
            lines.append(_lbl("  app_ts", e["app_ts"], ind3))
            lines.append(_lbl("  Session id", sid_display, ind3))
            lines.append(_lbl("  Break id", bid, ind3))
            lines.append(_lbl("  Ad id", e.get("ad_id", "n/a"), ind3))

    # --- Exits ---
    exts = brk.get("exits", [])
    lines.append(_section(f"Exits ({len(exts)})", ind2))
    for e in exts:
        kind = e.get("kind", "Exited")
        if kind == "Tier2AdExited":
            lines.append(f"{ind3}[Tier2AdExited]")
            lines.append(_lbl("  Event", "Tier 2 Ad Exited", ind3))
            lines.append(_lbl("  app_ts", e["app_ts"], ind3))
            lines.append(_lbl("  Session id", sid_display, ind3))
            lines.append(_lbl("  Channel id", e.get("channel_id", "n/a"), ind3))
            lines.append(_lbl("  Break id", bid, ind3))
            lines.append(_lbl("  Ad id", e.get("ad_id", "n/a"), ind3))
            lines.append(_lbl("  Exttxid", e.get("exttxid", "n/a"), ind3))
        else:
            lines.append(f"{ind3}[Exited]")
            lines.append(_lbl("  Event", "Ad Exited", ind3))
            lines.append(_lbl("  app_ts", e["app_ts"], ind3))
            lines.append(_lbl("  Session id", sid_display, ind3))
            lines.append(_lbl("  Break id", bid, ind3))
            lines.append(_lbl("  Ad id", e.get("ad_id", "n/a"), ind3))

    # --- Derived ---
    der = brk.get("derived", {})
    lines.append(_section("Derived", ind2))
    lines.append(_lbl("Unique ads", der.get("unique_ads", 0), ind3))
    lines.append(_lbl("Entry/exit pairs", der.get("entry_exit_pairs", 0), ind3))
    dur_map = der.get("durations_per_ad", {})
    if dur_map:
        lines.append(f"{ind3}{'Durations':<18} :")
        for ad_s, secs in dur_map.items():
            lines.append(f"{ind3}  ad_id {ad_s} = {secs}s")
    else:
        lines.append(_lbl("Durations", "(none)", ind3))
    anom = der.get("anomalies", [])
    lines.append(_lbl("Anomalies", "none" if not anom else "", ind3))
    for a in anom:
        lines.append(f"{ind3}  {a}")

    lines.append("")  # blank separator between breaks
    return lines


def _fmt_aggregation(data: dict) -> str:
    lines: list[str] = ["=== ADS Aggregation (Session -> Break) ==="]
    for sid in sorted(data.keys(), key=lambda s: (s.isdigit(), s)):
        lines.append(f"  Session {sid}")
        for bid in sorted(data[sid].keys(), key=lambda s: (s.isdigit(), s)):
            lines.extend(_fmt_break_bucket(bid, data[sid][bid], sid=sid))
    return "\n".join(lines) + "\n"


def _fmt_break_summary(data: dict, break_id: str) -> str:
    lines: list[str] = [f"=== ADS Break Summary (break={break_id}) ==="]
    for sid in sorted(data.keys(), key=lambda s: (s.isdigit(), s)):
        lines.append(f"  Session {sid}")
        for bid in sorted(data[sid].keys(), key=lambda s: (s.isdigit(), s)):
            lines.extend(_fmt_break_bucket(bid, data[sid][bid], sid=sid))
    return "\n".join(lines) + "\n"


# ---------------------------------------------------------------------------
# Subcommand: params
# ---------------------------------------------------------------------------

def _cmd_params(args: argparse.Namespace) -> None:
    """Extract URL query parameters from *args.in* and write to *args.out*."""
    log_path = Path(getattr(args, "in"))
    if not log_path.exists():
        print(f"ERROR: file not found: {log_path}", file=sys.stderr)
        sys.exit(2)

    raw_lines = log_path.read_text(encoding="utf-8", errors="replace").splitlines()
    out_path = Path(args.out)
    dup_policy: str = args.dup_policy  # "first" or "list"

    idx = find_first_url_index(raw_lines)
    if idx is None:
        print("WARNING: no URL with query parameters found in input file.", file=sys.stderr)
        out_path.write_text("=== URL Request Parameters ===\n(no URL found)\n", encoding="utf-8")
        sys.exit(2)

    url = collect_wrapped_url(raw_lines, idx)
    if not url:
        print("WARNING: could not extract URL from the detected line.", file=sys.stderr)
        out_path.write_text("=== URL Request Parameters ===\n(no URL found)\n", encoding="utf-8")
        sys.exit(2)

    params = parse_query_params(url, duplicate_policy=dup_policy)
    txt = write_params(params, out_path)
    try:
        print(txt, end="")
    except UnicodeEncodeError:
        print(txt.encode(sys.stdout.encoding, errors="replace").decode(sys.stdout.encoding), end="")


# ---------------------------------------------------------------------------
# Subcommand: creatives
# ---------------------------------------------------------------------------

def _cmd_creatives(args: argparse.Namespace) -> None:
    """Extract VMAP/VAST creatives from *args.in* and write to *args.out*."""
    log_path = Path(getattr(args, "in"))
    if not log_path.exists():
        print(f"ERROR: file not found: {log_path}", file=sys.stderr)
        sys.exit(2)

    raw_lines = log_path.read_text(encoding="utf-8", errors="replace").splitlines()
    out_path = Path(args.out)

    xml_text = find_xml_block(raw_lines)
    if xml_text is None:
        print("WARNING: no XML block found in input file.", file=sys.stderr)
        out_path.write_text("=== Creatives Extracted ===\n(no XML block found)\n", encoding="utf-8")
        sys.exit(2)

    creatives = extract_creatives(xml_text)
    txt = write_creatives(creatives, out_path)
    try:
        print(txt, end="")
    except UnicodeEncodeError:
        print(txt.encode(sys.stdout.encoding, errors="replace").decode(sys.stdout.encoding), end="")


# ---------------------------------------------------------------------------
# Subcommand: events
# ---------------------------------------------------------------------------

def _cmd_events(args: argparse.Namespace) -> None:
    log_path = Path(getattr(args, "in"))
    if not log_path.exists():
        print(f"ERROR: file not found: {log_path}", file=sys.stderr)
        sys.exit(1)

    raw_lines = log_path.read_text(encoding="utf-8", errors="replace").splitlines()
    out_path = Path(args.out)

    break_id: str | None = str(args.break_id) if args.break_id is not None else None
    json_path: str | None = args.json

    if break_id is not None:
        data = aggregate_for_break(raw_lines, break_id)
        txt = _fmt_break_summary(data, break_id)
        out_path.write_text(txt, encoding="utf-8")
        print(txt, end="")
        if json_path:
            Path(json_path).write_text(
                json.dumps(data, indent=2, ensure_ascii=False), encoding="utf-8"
            )
    elif args.aggregate:
        data = aggregate_all(raw_lines)
        txt = _fmt_aggregation(data)
        out_path.write_text(txt, encoding="utf-8")
        print(txt, end="")
        if json_path:
            Path(json_path).write_text(
                json.dumps(data, indent=2, ensure_ascii=False), encoding="utf-8"
            )
    elif args.app_second:
        events = collect_events_at_second(raw_lines, args.app_second)
        txt = _fmt_per_second(events, args.app_second)
        out_path.write_text(txt, encoding="utf-8")
        print(txt, end="")
    else:
        print(
            "Hint: use --app-second, --aggregate, or --break to select a mode.",
            file=sys.stderr,
        )
        sys.exit(0)


# ---------------------------------------------------------------------------
# Arg-parse wiring
# ---------------------------------------------------------------------------

def build_parser() -> argparse.ArgumentParser:
    parser = argparse.ArgumentParser(
        prog="adslog",
        description="adslog-utils – ADS event log analysis CLI",
    )
    subs = parser.add_subparsers(dest="command")

    ev = subs.add_parser("events", help="ADS event analysis")
    ev.add_argument("--in", required=True, help="Input log file path", dest="in")
    ev.add_argument("--out", default="events_summary.txt", help="Text output path")
    ev.add_argument("--app-second", default=None, help="Per-second collector target")
    ev.add_argument("--aggregate", action="store_true", help="Full Session→Break rollup")
    ev.add_argument("--break", default=None, dest="break_id", help="Break-centric lookup")
    ev.add_argument("--json", default=None, help="JSON output path")
    pr = subs.add_parser("params", help="Extract URL query parameters from a log file")
    pr.add_argument("--in", required=True, help="Input log file path", dest="in")
    pr.add_argument("--out", default="request_params.txt", help="Text output path")
    pr.add_argument(
        "--dup-policy",
        default="first",
        choices=["first", "list"],
        dest="dup_policy",
        help="Duplicate-key policy: 'first' keeps first value, 'list' keeps all",
    )

    cr = subs.add_parser("creatives", help="Extract VMAP/VAST creatives from a log file")
    cr.add_argument("--in", required=True, help="Input log file path", dest="in")
    cr.add_argument("--out", default="creatives.txt", help="Text output path")
    return parser


def main(argv: list[str] | None = None) -> None:
    parser = build_parser()
    args = parser.parse_args(argv)

    if args.command == "events":
        _cmd_events(args)
    elif args.command == "params":
        _cmd_params(args)
    elif args.command == "creatives":
        _cmd_creatives(args)
    else:
        parser.print_help()


if __name__ == "__main__":
    main()
