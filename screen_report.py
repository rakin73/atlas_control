"""Run the offline financial screen on stored snapshots and print a report."""
import argparse
import json
from pathlib import Path
import socket
import sys

from financials import SnapshotStore, parse_time
from screen import STALE_AFTER_MONTHS, screen


def deny_network(*args, **kwargs):
    raise RuntimeError("The financial screen is offline; network calls are blocked")


def to_json(report):
    return json.dumps(report, sort_keys=True, indent=2) + "\n"


def _cell(metric):
    if metric["status"] == "available":
        return f"{int(metric['value']):,}" if metric["unit"] == "USD" and "." not in metric["value"] \
            else metric["value"]
    return "unavailable: " + ", ".join(
        r["code"] + (f" ({r['input']})" if r["input"] else "") for r in metric["reasons"])


def to_markdown(report):
    """The same facts as the JSON, laid out for checking against filings."""
    lines = ["# Financial screen report", "", f"**{report['report_status']}.** {report['provisional_reason']}", "",
             f"- Cutoff (`as_of`): {report['as_of']}",
             f"- Specification: `{report['spec_version']}`",
             f"- Stale after: {report['configuration']['stale_after_months']} months (research heuristic)",
             f"- Eligible forms: {', '.join(report['configuration']['eligible_forms'])}"]
    lines += [f"- {notice}" for notice in report["notices"]]
    for company in report["companies"]:
        lines += ["", f"## {company['entity_name']} ({company['ticker']}, CIK {company['cik']})", "",
                  f"- Snapshot: `{company['snapshot_hash']}`"]
        lines += [f"- Retrieved {s['retrieved_at']}: {s['url']}" for s in company["sources"]]
        lines += [f"- Latest annual period end: {company['latest_annual_period_end'] or 'none'}",
                  f"- Warnings: {', '.join(company['warnings']) or 'none'}"]
        if company["reasons"]:
            lines.append(f"- No results: {', '.join(company['reasons'])}")
            continue
        lines += ["", "Amounts are USD. Ratios are fractions (0.10 = 10%).", "",
                  "| Period start | Period end | Days | NetIncomeLoss | Asset growth | "
                  "NetIncomeLoss / average Assets | Flags |", "|---|---|---|---|---|---|---|"]
        for period in company["periods"]:
            flags = set(period["flags"]).union(*(m["flags"] for m in period["metrics"]))
            cells = [period["period_start"], period["period_end"], str(period["period_days"]),
                     *(_cell(m) for m in period["metrics"]), ", ".join(sorted(flags))]
            lines.append("| " + " | ".join(cells) + " |")
        lines += ["", "### Inputs to check", "",
                  "| Period end | Input | Balance or period end | Value (USD) | Accession | Form | Filed |",
                  "|---|---|---|---|---|---|---|"]
        for period in company["periods"]:
            # The ratio metric lists all three inputs.
            for item in period["metrics"][-1]["inputs"]:
                value = f"{int(item['value']):,}" if "value" in item and "." not in item["value"] \
                    else item.get("value", "not selected")
                cited = item.get("document_id") or ", ".join(item.get("conflicting_documents", [])) or "none"
                lines.append("| " + " | ".join([period["period_end"], item["role"], item["period_end"], value, cited,
                                               item.get("form", ""), item.get("filed_date", "")]) + " |")
        lines += ["", "### Consistency anchors", "",
                  "| Period end | Asset growth | NetIncomeLoss / average Assets |", "|---|---|---|"]
        for period in company["periods"]:
            lines.append("| " + " | ".join([period["period_end"], *(
                ", ".join(m["anchors"]) or "none" for m in period["metrics"][1:])]) + " |")
    return "\n".join(lines) + "\n"


def main(argv=None):
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--store", type=Path, default=Path("runs/snapshots"))
    parser.add_argument("--snapshot", action="append", required=True, metavar="HASH",
                        help="Snapshot hash; repeat for each company")
    parser.add_argument("--as-of", required=True, help="Timezone-aware cutoff, e.g. 2026-11-29T04:30:00+00:00")
    parser.add_argument("--stale-months", type=int, default=STALE_AFTER_MONTHS)
    parser.add_argument("--format", choices=("json", "markdown"), default="json")
    args = parser.parse_args(argv)
    socket.socket.connect = deny_network
    socket.socket.connect_ex = deny_network
    store = SnapshotStore(args.store)
    report = screen([store.load(h) for h in args.snapshot], parse_time(args.as_of),
                    stale_after_months=args.stale_months)
    sys.stdout.write(to_json(report) if args.format == "json" else to_markdown(report))


if __name__ == "__main__":
    try:
        main()
    except (ValueError, KeyError, RuntimeError, OSError) as error:
        sys.exit(f"Stopped: {error}")
