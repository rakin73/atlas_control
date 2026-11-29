"""The screen on compact extracts of real Apple and Microsoft responses.

Expected values are the specification's worked examples and an independent calculation from the
raw rows. Neither has been checked against the original filings. No test here needs runs/.
"""
from datetime import date, datetime, time, timedelta, timezone
from fractions import Fraction
import json
import unittest
from zoneinfo import ZoneInfo

from control import digest
from financials import SnapshotStore, parse_time
from screen import screen
from screen_report import to_json, to_markdown
from test_sec_real import EXTRACTS, RETAINED, ROOT, at, load

EXAMPLES = ROOT / "examples/screen"
EXAMPLE_CUTOFF = "2026-11-29T04:30:00+00:00"
NI, GROWTH, RATIO = "annual_net_income_loss", "asset_growth", "net_income_loss_to_average_assets"


# id: ticker, cutoff, period end, NetIncomeLoss (millions), growth, ratio,
#     cited [NI, ending, beginning], ratio anchors, ratio flags, period flags
WORKED = {
    "E1": ("AAPL", "2026-11-29T04:30:00", "2026-09-26", 132175, "0.1261186780", "0.3461034396",
           ["0000320193-26-000026"] * 3, ["0000320193-26-000026"], [], []),
    "E2": ("MSFT", "2026-11-29T04:30:00", "2026-06-30", 133749, "0.2251572286", "0.1942079849",
           ["0001193125-26-323660"] * 3, ["0001193125-26-323660"], [], []),
    "E3": ("AAPL", "2026-11-29T04:30:00", "2023-09-30", 96995, "-0.0004875905", "0.2750312616",
           ["0000320193-25-000079", "0000320193-24-000123", "0000320193-23-000106"], ["0000320193-23-000106"],
           ["MIXED_SOURCE_FILINGS"], ["FIFTY_THREE_WEEK_YEAR", "STALE_PERIOD"]),
    "E4a": ("AAPL", "2010-01-20T12:00:00", "2009-09-26", 5704, "0.3608359446", "0.1221112574",
            ["0001193125-09-214859"] * 3, ["0001193125-09-214859"], ["NO_ACCEPTANCE_TIME"], []),
    "E4b": ("AAPL", "2010-02-01T12:00:00", "2009-09-26", 8235, "0.3132343590", "0.1968400421",
            ["0001193125-10-012091"] * 3, ["0001193125-10-012091"],
            ["AMENDMENT_SOURCE", "NO_ACCEPTANCE_TIME", "REVISED"], []),
    "E5": ("MSFT", "2016-11-01T12:00:00", "2016-06-30", 16798, "0.1101724059", "0.0912523155",
           ["0001193125-16-662209"] * 3, ["0001193125-16-662209"],
           ["INELIGIBLE_VALUE_DIFFERS", "NO_ACCEPTANCE_TIME", "REVISED"], []),
    "E6a": ("MSFT", "2016-07-01T12:00:00", "2015-06-30", 12193, "0.0222700483", "0.0699526975",
            ["0001193125-15-272806"] * 3, ["0001193125-15-272806"], ["NO_ACCEPTANCE_TIME"], []),
    "E6b": ("MSFT", "2026-11-29T04:30:00", "2015-06-30", 12193, None, None,
            ["0001564590-17-014900", "0001193125-16-662209", "0001193125-15-272806"], [],
            ["NO_ACCEPTANCE_TIME", "REVISED"], ["STALE_PERIOD"]),
    "E7": ("AAPL", "2026-11-29T04:30:00", "2008-09-27", 6119, None, None,
           ["0001193125-10-238044", "0001193125-10-238044", None], [],
           ["NO_ACCEPTANCE_TIME", "REVISED"], ["STALE_PERIOD"]),
    "E8": ("MSFT", "2026-11-29T04:30:00", "2022-06-30", 72738, "0.0930585807", "0.2082336724",
           ["0000950170-24-087843", "0000950170-23-035122", "0001564590-22-026876"], ["0001564590-22-026876"],
           ["MIXED_SOURCE_FILINGS"], ["STALE_PERIOD"]),
}


def places(fraction):
    """Half-even to ten places using integers only, independent of the screen's Decimal code."""
    scaled = round(fraction * 10**10)
    whole, rest = divmod(abs(scaled), 10**10)
    return f"{'-' if scaled < 0 else ''}{whole}.{rest:010d}"


def oracle(facts, moment):
    """{(start, end): (income, growth, ratio, anchors)} worked out from raw rows."""
    eastern = ZoneInfo("America/New_York")
    visible = {}
    for concept, body in facts.items():
        for row in body["units"]["USD"]:
            available = datetime.combine(date.fromisoformat(row["filed"]) + timedelta(1), time(), eastern)
            if available <= moment and row["form"] in ("10-K", "10-K/A"):
                visible.setdefault((concept, row.get("start"), row["end"]), []).append(row)

    def choose(key):
        rows = visible.get(key)
        if not rows:
            return None
        newest = max(r["filed"] for r in rows)
        values = {r["val"] for r in rows if r["filed"] == newest}
        if len(values) != 1:
            return None
        value = values.pop()
        return value, {r["accn"] for r in rows if r["val"] == value}

    result = {}
    for concept, start, end in visible:
        if concept == "NetIncomeLoss" and 350 <= (date.fromisoformat(end) - date.fromisoformat(start)).days + 1 <= 380:
            income = choose((concept, start, end))
            before = (date.fromisoformat(start) - timedelta(1)).isoformat()
            last, first = choose(("Assets", None, end)), choose(("Assets", None, before))
            growth = ratio = None
            anchors = []
            if last and first and last[1] & first[1]:
                growth = places(Fraction(last[0] - first[0], first[0]))
                if income and last[1] & first[1] & income[1]:
                    anchors = sorted(last[1] & first[1] & income[1])
                    ratio = places(Fraction(2 * income[0], last[0] + first[0]))
            result[start, end] = (str(income[0]) if income else None, growth, ratio, anchors)
    return result


class RealScreen(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.data = {ticker: load(ticker) for ticker in ("AAPL", "MSFT")}

    def company(self, ticker, moment, snapshot=None):
        if isinstance(moment, str):
            moment = at(moment) if "+" not in moment else parse_time(moment)
        return screen([snapshot or self.data[ticker][2]], moment)["companies"][0]


class WorkedExampleTests(RealScreen):
    def test_specification_examples(self):
        for name, (ticker, cutoff, end, income, growth, ratio, cited, anchors, flags, period_flags) in WORKED.items():
            with self.subTest(example=name):
                result = self.company(ticker, cutoff)
                period = [p for p in result["periods"] if p["period_end"] == end][0]
                metrics = {m["id"]: m for m in period["metrics"]}
                self.assertEqual(period["flags"], period_flags)
                self.assertEqual(metrics[NI]["value"], str(income * 10**6))
                self.assertEqual((metrics[GROWTH].get("value"), metrics[RATIO].get("value")), (growth, ratio))
                self.assertEqual([i.get("document_id") for i in metrics[RATIO]["inputs"]], cited)
                self.assertEqual(metrics[RATIO]["anchors"], anchors)
                self.assertEqual(metrics[RATIO]["flags"], flags)
                warning = ("COVERAGE_INCOMPLETE_AFTER_RETRIEVAL" if cutoff.startswith("2026-11-29")
                           else "RECONSTRUCTED_FROM_LATER_RETRIEVAL")
                self.assertIn(warning, result["warnings"])

    def test_unavailable_reasons(self):
        reasons = {}
        for name in ("E6b", "E7"):
            ticker, cutoff, end = WORKED[name][:3]
            period = [p for p in self.company(ticker, cutoff)["periods"] if p["period_end"] == end][0]
            reasons[name] = [[(r["code"], r["input"]) for r in m["reasons"]] for m in period["metrics"][1:]]
        self.assertEqual(reasons, {"E6b": [[("INCONSISTENT_VINTAGE", None)]] * 2,
                                   "E7": [[("NO_VISIBLE_VALUE", "beginning_assets")]] * 2})

    def test_coverage_at_retrieval(self):
        expected = {"AAPL": (20, 17, ["2007-09-29", "2008-09-27"], ["2015-09-26"]),
                    "MSFT": (19, 14, ["2008-06-30", "2009-06-30"], ["2015-06-30", "2016-06-30", "2017-06-30"])}
        for ticker, (total, available, missing, inconsistent) in expected.items():
            periods = self.company(ticker, EXAMPLE_CUTOFF)["periods"]
            codes = {p["period_end"]: {r["code"] for r in p["metrics"][2]["reasons"]} for p in periods}
            self.assertEqual((len(periods), sum(not c for c in codes.values())), (total, available))
            self.assertEqual([e for e, c in codes.items() if c == {"NO_VISIBLE_VALUE"}], missing)
            self.assertEqual([e for e, c in codes.items() if c == {"INCONSISTENT_VINTAGE"}], inconsistent)


class BoundaryTests(RealScreen):
    def boundaries(self, facts):
        filed = sorted({r["filed"] for c in facts.values() for r in c["units"]["USD"]
                        if r["form"] in ("10-K", "10-K/A")})
        eastern = ZoneInfo("America/New_York")
        for text in filed:
            moment = datetime.combine(date.fromisoformat(text) + timedelta(1), time(), eastern)
            moment = moment.astimezone(timezone.utc)
            yield from (moment - timedelta(seconds=1), moment)

    def test_independent_calculation_agrees_at_every_annual_filing_boundary(self):
        for ticker, (_, sources, snapshot) in self.data.items():
            facts = json.loads(sources[0].body)["facts"]["us-gaap"]
            compared = 0
            for moment in self.boundaries(facts):
                actual = {}
                for period in self.company(ticker, moment)["periods"]:
                    income, growth, ratio = period["metrics"]
                    actual[period["period_start"], period["period_end"]] = (
                        income.get("value"), growth.get("value"), ratio.get("value"), ratio["anchors"])
                self.assertEqual(actual, oracle(facts, moment), (ticker, moment))
                compared += len(actual)
            self.assertGreater(compared, 200)

    def test_deleting_everything_after_the_cutoff_changes_nothing(self):
        for ticker, (_, _, snapshot) in self.data.items():
            for cutoff in ("2009-07-23T04:00:00", "2010-01-26T05:00:00", "2016-11-01T12:00:00",
                           "2020-01-01T00:00:00", "2024-06-01T00:00:00"):
                past = {**snapshot, "values": [v for v in snapshot["values"]
                                               if parse_time(v["available_at"]) <= at(cutoff)]}
                past["snapshot_hash"] = digest({k: v for k, v in past.items() if k != "snapshot_hash"})
                self.assertLess(len(past["values"]), len(snapshot["values"]))
                full, trimmed = self.company(ticker, cutoff), self.company(ticker, cutoff, past)
                full.pop("snapshot_hash"), trimmed.pop("snapshot_hash")
                self.assertEqual(full, trimmed, (ticker, cutoff))


def comparable(company):
    """Everything that should not depend on whether the full response or the extract was loaded."""
    periods = json.loads(json.dumps(company["periods"]))
    for entry in (i for p in periods for m in p["metrics"] for i in m["inputs"]):
        entry.pop("source_url", None)
    return {"periods": periods, "latest": company["latest_annual_period_end"], "cik": company["cik"],
            "warnings": [w for w in company["warnings"] if w != "NOT_LIVE_SOURCE"]}


class ExampleReportTests(RealScreen):
    def committed(self, ticker):
        return json.loads((EXAMPLES / f"{ticker.lower()}.json").read_text())

    def test_extracts_reproduce_committed_reports(self):
        for ticker in self.data:
            report = self.committed(ticker)
            self.assertEqual((report["report_status"], report["as_of"]), ("PROVISIONAL", EXAMPLE_CUTOFF))
            company = report["companies"][0]
            provenance = json.loads((EXTRACTS / ticker.lower() / "provenance.json").read_text())
            self.assertEqual(company["snapshot_hash"], provenance["full_snapshot_hash"])
            self.assertEqual(comparable(self.company(ticker, EXAMPLE_CUTOFF)), comparable(company), ticker)

    def test_markdown_matches_committed_json(self):
        for ticker in self.data:
            self.assertEqual(to_markdown(self.committed(ticker)),
                             (EXAMPLES / f"{ticker.lower()}.md").read_text())

    def test_pinned_full_snapshots_reproduce_reports_byte_for_byte(self):
        for ticker in self.data:
            company = self.committed(ticker)["companies"][0]
            needed = [RETAINED / "normalized" / f"{company['snapshot_hash']}.json"]
            needed += [RETAINED / "raw" / f"{s['sha256']}.json" for s in company["sources"]]
            if not all(path.is_file() for path in needed):
                self.skipTest("Full retained SEC responses are not present on this machine")
            snapshot = SnapshotStore(RETAINED).load(company["snapshot_hash"])
            report = screen([snapshot], parse_time(EXAMPLE_CUTOFF))
            self.assertEqual(to_json(report), (EXAMPLES / f"{ticker.lower()}.json").read_text())


if __name__ == "__main__":
    unittest.main()
