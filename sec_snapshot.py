"""Create and inspect financial-source snapshots. Separate from the paper-approval commands."""
import argparse
import json
import os
from pathlib import Path
import socket
import sys

from financials import ConceptSpec, RawSource, SnapshotStore, diagnose, parse_time, values_as_of
from sec_source import USER_AGENT_ENV, SecClient

FIXTURE = Path(__file__).resolve().parent / "examples/sec_fixture"


def deny_network(*args, **kwargs):
    raise RuntimeError("This command is offline; network calls are blocked")


def load_fixture(directory=FIXTURE):
    """Return (cik, ticker, concepts, companyfacts, submissions) for the invented company."""
    request = json.loads((directory / "request.json").read_text())
    retrieved = parse_time(request["retrieved_at"])
    sources = [RawSource(role, f"fixture://sec_fixture/{role}.json", retrieved, "fixture",
                         (directory / f"{role}.json").read_bytes()) for role in ("companyfacts", "submissions")]
    return (request["cik"], request["ticker"], [ConceptSpec(**c) for c in request["concepts"]], *sources)


def concept_argument(text):
    parts = text.split(":")
    if len(parts) != 4:
        raise argparse.ArgumentTypeError("Use taxonomy:Concept:unit:instant|duration")
    try:
        return ConceptSpec(*parts)
    except ValueError as error:
        raise argparse.ArgumentTypeError(str(error)) from None


def report(snapshot, store):
    return {"snapshot_hash": snapshot["snapshot_hash"], "store": str(store.root),
            "origin": snapshot["sources"][0]["origin"], "identity": snapshot["identity"],
            "value_versions": len(snapshot["values"])}


def main(argv=None):
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--store", type=Path, default=Path("runs/snapshots"))
    sub = parser.add_subparsers(dest="command", required=True)
    sub.add_parser("fixture", help="Snapshot the invented offline fixture")
    p = sub.add_parser("show", help="Verify a stored snapshot and print it")
    p.add_argument("hash")
    p.add_argument("--as-of", help="Timezone-aware ISO time, e.g. 2024-06-01T00:00:00+00:00")
    fetch = sub.add_parser("fetch", help="Optional live SEC retrieval")
    fetch.add_argument("--live", action="store_true", help="Required to permit network access")
    check = sub.add_parser("check", help="Offline: list every parser problem in retained live responses")
    for p in (fetch, check):
        p.add_argument("--cik", required=True)
        p.add_argument("--ticker", required=True)
        p.add_argument("--concept", action="append", type=concept_argument, required=True,
                       help="taxonomy:Concept:unit:instant|duration (repeatable)")
    args = parser.parse_args(argv)
    store = SnapshotStore(args.store)
    if args.command == "fetch":
        client = SecClient(live=args.live, user_agent=os.environ.get(USER_AGENT_ENV))
        sources = []
        for role in ("companyfacts", "submissions"):
            sources.append(client.fetch(role, args.cik))
            store.put_raw(sources[-1])  # keep each response even if a later step fails
        result = report(store.create(args.cik, args.ticker, args.concept, *sources), store)
    else:
        socket.socket.connect = deny_network
        socket.socket.connect_ex = deny_network
        if args.command == "fixture":
            result = report(store.create(*load_fixture()), store)
        elif args.command == "check":
            sources = [store.latest_live_source(role, args.cik) for role in ("companyfacts", "submissions")]
            result = diagnose(args.cik, args.ticker, args.concept, *sources)
        else:
            result = store.load(args.hash)
            if args.as_of:
                result = values_as_of(result, parse_time(args.as_of))
    print(json.dumps(result, indent=2))
    if args.command == "check" and not result["compatible"]:
        sys.exit(3)  # 2 is argparse's usage-error code


if __name__ == "__main__":
    try:
        main()
    except (ValueError, KeyError, RuntimeError, OSError) as error:
        sys.exit(f"Stopped: {error}")
