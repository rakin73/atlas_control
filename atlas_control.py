"""Atlas v0.2 — exact-preview approvals for a synthetic paper book."""
import argparse
from datetime import datetime, timezone
import json
from pathlib import Path
import socket
import sys
import tempfile

from control import Blocked, Journal
from research_gateway import ProviderReply, Rates, ResearchGateway, SimulatedAdapter
from upstream import PIN, preview


def deny_network(*args, **kwargs):
    raise RuntimeError("This Atlas release is offline-only; network calls are blocked")


def demo(directory):
    directory.mkdir(parents=True, exist_ok=True)
    # Each demo has its own DB. Never overwrite a previous run's journal.
    import uuid
    db = directory / ("demo-" + str(uuid.uuid4()) + ".sqlite3")
    journal = Journal(db)
    journal.initialize({"cash": 10000, "positions": {}})
    proposal = journal.propose(preview(journal.book()))
    try:
        journal.commit_paper(proposal["id"], proposal["hash"])
        raise AssertionError("Unapproved preview was recorded")
    except Blocked:
        pass
    # Demo mode is a simulated operator. The manual CLI never auto-approves.
    journal.approve(proposal["id"], proposal["hash"], "SIMULATED_DEMO_OPERATOR")
    journal.commit_paper(proposal["id"], proposal["hash"])
    calls = []
    period = datetime.now(timezone.utc).strftime("%Y-%m")
    journal.set_budget(period, 100)
    def worker(request):
        calls.append(1)
        return ProviderReply({"finding": "Synthetic demonstration response; not AI research"},
                             request.input_tokens, 10, "fixture-demo-1")
    gateway = ResearchGateway(journal, SimulatedAdapter("fixed-demo-v1", "1",
                              Rates("free-fixture-1", 0, 0), worker))
    request = {"role": "critic", "prompt": "Inspect this invented fixture.",
               "prompt_version": "1", "policy_version": "atlas-synthetic-v0.2",
               "cutoff": "2026-11-28T00:00:00+00:00",
               "evidence": {"facts": "invented fixture; no AI inference"}}
    gateway.run(**request)
    second = gateway.run(**request)
    summary = {"mode": "SYNTHETIC_OFFLINE_DEMO", "upstream_commit": PIN,
               "unapproved_commit_blocked": True, "demo_operator": "SIMULATED_DEMO_OPERATOR",
               "book": journal.book(), "events_verified": journal.verify_events(),
               "fixture_worker_calls": len(calls), "second_request_cached": second["cached"],
               "research_cost_actual_cents": 0, "real_model_calls": 0,
               "gateway_receipt": second["receipt"],
               "notice": "Fictional instruments, fixed signals and invented prices. This is not a return test or live paper trading."}
    output = db.with_suffix(".json")
    output.write_text(json.dumps(summary, indent=2) + "\n")
    print(json.dumps({"summary": str(output), **summary}, indent=2))


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--db", type=Path, default=Path("runs/atlas.sqlite3"))
    sub = parser.add_subparsers(dest="command", required=True)
    sub.add_parser("init")
    sub.add_parser("preview-demo")
    sub.add_parser("status")
    sub.add_parser("verify")
    p = sub.add_parser("demo")
    p.add_argument("--out", type=Path, default=Path("runs"))
    for name in ("show", "approve", "reject", "commit-paper"):
        p = sub.add_parser(name)
        p.add_argument("id")
        if name in ("approve", "commit-paper"):
            p.add_argument("--hash", required=True)
        if name == "approve":
            p.add_argument("--actor", required=True)
    args = parser.parse_args()
    # Fixed no-network operation even if the caller's shell contains API keys.
    socket.socket.connect = deny_network
    socket.socket.connect_ex = deny_network
    if args.command == "demo":
        demo(args.out)
        return
    journal = Journal(args.db)
    if args.command == "init":
        journal.initialize({"cash": 10000, "positions": {}})
        print("Initialized fictional $10,000 paper book; no account opened")
    elif args.command == "preview-demo":
        print(json.dumps(journal.propose(preview(journal.book())), indent=2))
    elif args.command == "status":
        print(json.dumps(journal.book(), indent=2))
    elif args.command == "verify":
        print(f"Verified {journal.verify_events()} hash-linked local events")
    elif args.command == "show":
        print(json.dumps(journal.proposal(args.id), indent=2))
    elif args.command == "approve":
        journal.approve(args.id, args.hash, args.actor)
        print("Recorded local operator approval for the exact synthetic preview")
    elif args.command == "reject":
        journal.reject(args.id)
        print("Rejected paper proposal")
    elif args.command == "commit-paper":
        journal.commit_paper(args.id, args.hash)
        print("Recorded the approved synthetic preview; no orders submitted")


if __name__ == "__main__":
    try:
        main()
    except (ValueError, KeyError, RuntimeError, OSError) as error:
        sys.exit(f"Stopped: {error}")
