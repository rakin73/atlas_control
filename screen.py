"""Deterministic offline financial-quality screen. See docs/FINANCIAL_SCREEN_SPEC.md.

Reads normalized snapshots and returns metrics, sources and data-quality flags. It gives no
investment advice, opens no connection and is separate from paper previews and approvals.
"""
import calendar
from datetime import date, timedelta
from decimal import ROUND_HALF_EVEN, Context, Decimal, localcontext

from control import digest
from financials import EASTERN, SCHEMA, parse_time, utc_text

SPEC_VERSION = "atlas-screen-spec-0.2"
UNIVERSE = ("0000320193", "0000789019")  # Apple, Microsoft: engineering test cases only
ELIGIBLE_FORMS = ("10-K", "10-K/A")  # exact match, never a prefix
ANNUAL_DAYS = (350, 380)
STALE_AFTER_MONTHS = 15  # configurable research heuristic, not an accounting rule
PLACES = Decimal("1E-10")
REQUIRED_CONCEPTS = ({"taxonomy": "us-gaap", "concept": "Assets", "unit": "USD", "period_type": "instant"},
                     {"taxonomy": "us-gaap", "concept": "NetIncomeLoss", "unit": "USD",
                      "period_type": "duration"})
ROLES = ("net_income", "ending_assets", "beginning_assets")

# (id, label, unit, required inputs)
METRICS = (
    ("annual_net_income_loss", "NetIncomeLoss for the annual period", "USD", ("net_income",)),
    ("asset_growth", "(ending Assets - beginning Assets) / beginning Assets", "fraction",
     ("ending_assets", "beginning_assets")),
    ("net_income_loss_to_average_assets", "NetIncomeLoss / average Assets", "fraction", ROLES),
)
NOTICES = (
    "Research data-quality baseline. Not investment advice; no recommendation, score or ranking.",
    "Not evidence of investment performance, and not point-in-time data.",
    "Company names, ticker and exchange are as reported at retrieval, not historical.",
    "NetIncomeLoss is generally the amount attributable to the parent, while Assets is consolidated. "
    "With material noncontrolling interests, NetIncomeLoss / average Assets mixes the two.",
)
PROVISIONAL_REASON = "Inputs and results have not been checked against the original filings."


class ScreenError(ValueError):
    """The run cannot proceed; no report is produced."""


def add_months(day, months):
    """Same day of a later month, clamped to that month's last day."""
    year, month = divmod(day.month - 1 + months, 12)
    year, month = day.year + year, month + 1
    return date(year, month, min(day.day, calendar.monthrange(year, month)[1]))


def _ratio(numerator, denominator):
    with localcontext(Context(prec=100, rounding=ROUND_HALF_EVEN)):
        result = (numerator / denominator).quantize(PLACES)
        return format(result if result else PLACES * 0, "f")  # never "-0.0000000000"


def _compute(metric_id, values):
    if metric_id == "annual_net_income_loss":
        return values["net_income"]
    with localcontext(Context(prec=100, rounding=ROUND_HALF_EVEN)):
        end, begin = Decimal(values["ending_assets"]), Decimal(values["beginning_assets"])
        if metric_id == "asset_growth":
            return _ratio(end - begin, begin)
        # 2 * NI / (begin + end) avoids rounding the average before dividing.
        return _ratio(2 * Decimal(values["net_income"]), begin + end)


def _select(rows):
    """Pick one value from the visible rows for a key. Eligibility comes BEFORE revision order."""
    selection = {"chosen": None, "reason": None, "eligible": [], "documents": []}
    if not rows:
        selection["reason"] = "NO_VISIBLE_VALUE"
        return selection
    eligible = [r for r in rows if r["form"] in ELIGIBLE_FORMS]
    if not eligible:
        selection["reason"] = "INELIGIBLE_SOURCES_ONLY"
        return selection
    newest = max(parse_time(r["available_at"]) for r in eligible)
    latest = [r for r in eligible if parse_time(r["available_at"]) == newest]
    selection.update(eligible=eligible, documents=sorted(r["document_id"] for r in latest))
    # Equal availability with different values is unresolved. No acceptance-time tie-break, no fallback.
    if len({Decimal(r["value"]) for r in latest}) != 1:
        selection["reason"] = "AMBIGUOUS_REVISION"
    else:
        selection["chosen"] = max(latest, key=lambda r: r["document_id"])
    return selection


def _input(role, key, selection):
    concept, start, end = key
    entry = {"role": role, "concept": f"us-gaap:{concept}", "unit": "USD", "period_start": start,
             "period_end": end}
    chosen = selection["chosen"]
    if chosen is None:
        entry["conflicting_documents"] = selection["documents"]
        return entry
    entry.update(tied_documents=selection["documents"], **{name: chosen[name] for name in (
        "value", "document_id", "form", "filed_date", "accepted_at", "available_at", "content_hash",
        "source_url")})
    return entry


def _input_flags(visible, selection):
    chosen, flags = selection["chosen"], set()
    if len({Decimal(r["value"]) for r in selection["eligible"]}) > 1:
        flags.add("REVISED")
    if chosen is None:
        return flags
    if chosen["form"] == "10-K/A":
        flags.add("AMENDMENT_SOURCE")
    if chosen["accepted_at"] is None:
        flags.add("NO_ACCEPTANCE_TIME")
    if any(r["form"] not in ELIGIBLE_FORMS and Decimal(r["value"]) != Decimal(chosen["value"])
           and parse_time(r["available_at"]) >= parse_time(chosen["available_at"]) for r in visible):
        flags.add("INELIGIBLE_VALUE_DIFFERS")
    return flags


def _anchors(roles, selections):
    """Eligible filings that report every required input at exactly its selected value."""
    common = None
    for role in roles:
        wanted = Decimal(selections[role]["chosen"]["value"])
        documents = {r["document_id"] for r in selections[role]["eligible"] if Decimal(r["value"]) == wanted}
        common = documents if common is None else common & documents
    return sorted(common)


def _metric(spec, keys, rows, selections, overlapping):
    metric_id, label, unit, roles = spec
    reasons, flags, anchors = [], set(), []
    for role in roles:
        flags |= _input_flags(rows.get(keys[role], []), selections[role])
    if overlapping:
        reasons = [{"code": "OVERLAPPING_PERIODS", "input": None}]
    else:
        for role in roles:
            chosen = selections[role]["chosen"]
            if chosen is None:
                reasons.append({"code": selections[role]["reason"], "input": role})
            elif role != "net_income" and Decimal(chosen["value"]) <= 0:
                reasons.append({"code": "NON_POSITIVE_ASSETS", "input": role})
        if not reasons and len(roles) > 1:
            anchors = _anchors(roles, selections)
            if not anchors:
                reasons = [{"code": "INCONSISTENT_VINTAGE", "input": None}]
    result = {"id": metric_id, "label": label, "unit": unit,
              "status": "unavailable" if reasons else "available", "reasons": reasons,
              "anchors": anchors, "inputs": [_input(r, keys[r], selections[r]) for r in roles]}
    if not reasons:
        result["value"] = _compute(metric_id, {r: selections[r]["chosen"]["value"] for r in roles})
        if len({selections[r]["chosen"]["document_id"] for r in roles}) > 1:
            flags.add("MIXED_SOURCE_FILINGS")
    result["flags"] = sorted(flags)
    return result


def _check_snapshot(snapshot):
    body = {k: v for k, v in snapshot.items() if k != "snapshot_hash"}
    if snapshot.get("schema_version") != SCHEMA or digest(body) != snapshot.get("snapshot_hash"):
        raise ScreenError("Snapshot has an unknown schema or does not match its hash")
    if any(spec not in snapshot["requested_concepts"] for spec in REQUIRED_CONCEPTS):
        raise ScreenError("Snapshot needs us-gaap Assets (instant) and NetIncomeLoss (duration) in USD")
    origins = {s["origin"] for s in snapshot["sources"]}
    if "sec_live" in origins and snapshot["identity"]["cik"] not in UNIVERSE:
        raise ScreenError(f"CIK {snapshot['identity']['cik']} is outside the version 0.2 universe")


def _company(snapshot, as_of, stale_after_months):
    retrieved = [parse_time(s["retrieved_at"]) for s in snapshot["sources"]]
    # 1. Visibility: nothing after the cutoff influences periods, values, flags or anchors.
    rows = {}
    for item in snapshot["values"]:
        if (item["taxonomy"], item["unit"]) == ("us-gaap", "USD") and item["concept"] in ("Assets", "NetIncomeLoss") \
                and parse_time(item["available_at"]) <= as_of:
            rows.setdefault((item["concept"], item["period_start"], item["period_end"]), []).append(item)
    periods = []
    for (concept, start, end), versions in rows.items():
        if concept == "NetIncomeLoss" and any(r["form"] in ELIGIBLE_FORMS for r in versions):
            first, last = date.fromisoformat(start), date.fromisoformat(end)
            if ANNUAL_DAYS[0] <= (last - first).days + 1 <= ANNUAL_DAYS[1]:
                periods.append((last, first))
    periods.sort()
    as_of_day = as_of.astimezone(EASTERN).date()
    results, previous_end = [], None
    for end, start in periods:
        days = (end - start).days + 1
        keys = {"net_income": ("NetIncomeLoss", start.isoformat(), end.isoformat()),
                "ending_assets": ("Assets", None, end.isoformat()),
                "beginning_assets": ("Assets", None, (start - timedelta(days=1)).isoformat())}
        selections = {role: _select(rows.get(key, [])) for role, key in keys.items()}
        overlapping = any((other_end, other_start) != (end, start) and other_start <= end and start <= other_end
                          for other_end, other_start in periods)
        flags = []
        if days == 371:
            flags.append("FIFTY_THREE_WEEK_YEAR")
        elif not 364 <= days <= 366:
            flags.append("NONSTANDARD_YEAR_LENGTH")
        if previous_end is not None and start > previous_end + timedelta(days=1):
            flags.append("PERIOD_GAP")
        if as_of_day > add_months(end, stale_after_months):
            flags.append("STALE_PERIOD")
        previous_end = end
        results.append({"period_start": start.isoformat(), "period_end": end.isoformat(), "period_days": days,
                        "flags": sorted(flags),
                        "metrics": [_metric(m, keys, rows, selections, overlapping) for m in METRICS]})

    warnings = []
    if as_of < max(retrieved):
        warnings.append("RECONSTRUCTED_FROM_LATER_RETRIEVAL")
    if as_of > min(retrieved):
        warnings.append("COVERAGE_INCOMPLETE_AFTER_RETRIEVAL")
    if any(s["origin"] != "sec_live" for s in snapshot["sources"]):
        warnings.append("NOT_LIVE_SOURCE")
    if results and "STALE_PERIOD" in results[-1]["flags"]:
        warnings.append("LATEST_ANNUAL_PERIOD_STALE")
    identity = snapshot["identity"]
    return {"cik": identity["cik"], "entity_name": identity["entity_name"], "ticker": identity["ticker"],
            "exchange": identity["exchange"], "identity_observed_at": identity["observed_at"],
            "snapshot_hash": snapshot["snapshot_hash"],
            "sources": [{k: s[k] for k in ("role", "origin", "url", "sha256", "retrieved_at")}
                        for s in snapshot["sources"]],
            "observed_by_as_of": as_of >= max(retrieved),
            "latest_annual_period_end": results[-1]["period_end"] if results else None,
            "warnings": warnings, "reasons": [] if results else ["NO_ELIGIBLE_ANNUAL_PERIOD"],
            "periods": results}


def screen(snapshots, as_of, *, stale_after_months=STALE_AFTER_MONTHS):
    """Build a report. Callers should obtain snapshots from SnapshotStore.load."""
    utc_text(as_of)  # refuses a naive cutoff
    if type(stale_after_months) is not int or not 1 <= stale_after_months <= 1200:
        raise ScreenError("Stale threshold must be a whole number of months from 1 to 1200")
    snapshots = list(snapshots)
    if not snapshots:
        raise ScreenError("At least one snapshot is required")
    for snapshot in snapshots:
        _check_snapshot(snapshot)
    snapshots.sort(key=lambda s: s["identity"]["cik"])
    if len({s["identity"]["cik"] for s in snapshots}) != len(snapshots):
        raise ScreenError("Supply only one snapshot per company")
    return {"spec_version": SPEC_VERSION, "report_status": "PROVISIONAL",
            "provisional_reason": PROVISIONAL_REASON, "as_of": utc_text(as_of),
            "configuration": {"eligible_forms": list(ELIGIBLE_FORMS), "annual_period_days": list(ANNUAL_DAYS),
                              "stale_after_months": stale_after_months},
            "notices": list(NOTICES),
            "companies": [_company(s, as_of, stale_after_months) for s in snapshots]}
