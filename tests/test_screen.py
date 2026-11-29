"""Rule tests for the financial screen. Every company and figure here is invented."""
import contextlib
import copy
from datetime import date, datetime, timedelta, timezone
from decimal import Context, ROUND_DOWN, localcontext
import io
import json
from pathlib import Path
import random
import socket
import tempfile
import unittest
from unittest.mock import patch

from control import digest
from financials import ConceptSpec, RawSource, SnapshotStore, normalize, sec_url
from screen import ScreenError, add_months, screen
from screen_report import main, to_json, to_markdown

CIK = "9999999999"
CONCEPTS = [ConceptSpec("us-gaap", "Assets", "USD", "instant"),
            ConceptSpec("us-gaap", "NetIncomeLoss", "USD", "duration")]
NI, GROWTH, RATIO = "annual_net_income_loss", "asset_growth", "net_income_loss_to_average_assets"
YEAR = ("2022-01-01", "2022-12-31")
BEGIN, END = "2021-12-31", "2022-12-31"


def at(text):
    return datetime.fromisoformat(text).replace(tzinfo=timezone.utc)


def accession(number):
    return f"{CIK}-24-{number:06d}"


class Company:
    def __init__(self, cik=CIK):
        self.cik = cik
        self.facts = {"Assets": [], "NetIncomeLoss": []}
        self.filings = []
        # Unrelated rows so that both concepts always exist: an old balance and an old quarter.
        self.file(0, "10-Q", "2015-05-01", ni=[("2015-01-01", "2015-03-31", 1)], assets=[("2015-03-31", 1)])

    def file(self, number, form="10-K", filed="2023-02-15", ni=(), assets=(), accepted=None):
        base = {"accn": accession(number), "form": form, "filed": filed}
        self.facts["NetIncomeLoss"] += [{**base, "start": s, "end": e, "val": v} for s, e, v in ni]
        self.facts["Assets"] += [{**base, "end": e, "val": v} for e, v in assets]
        self.filings.append((base["accn"], filed, accepted or "", form))
        return self

    def standard(self, number=1, ni=110, begin=1000, end=1200, **options):
        return self.file(number, ni=[(*YEAR, ni)], assets=[(BEGIN, begin), (END, end)], **options)

    def sources(self, retrieved="2026-01-15T12:00:00+00:00", origin="fixture", concepts=CONCEPTS):
        facts = {"cik": int(self.cik), "entityName": "INVENTED CO", "facts": {"us-gaap": {
            name: {"units": {"USD": rows}} for name, rows in self.facts.items()}}}
        columns = list(zip(*self.filings))
        names = ("accessionNumber", "filingDate", "acceptanceDateTime", "form")
        submissions = {"cik": self.cik, "name": "Invented Co", "tickers": ["INVT"], "exchanges": [None],
                       "filings": {"recent": dict(zip(names, map(list, columns)))}}
        return [RawSource(role, sec_url(role, self.cik) if origin == "sec_live" else f"fixture://{role}",
                          datetime.fromisoformat(retrieved), origin, json.dumps(body).encode())
                for role, body in (("companyfacts", facts), ("submissions", submissions))]

    def snapshot(self, concepts=CONCEPTS, **options):
        return normalize(self.cik, "INVT", concepts, *self.sources(**options))


class Base(unittest.TestCase):
    def run_screen(self, company, as_of="2024-01-01T00:00:00", **options):
        return screen([company.snapshot()], at(as_of), **options)["companies"][0]

    def period(self, company, end=END, **options):
        found = [p for p in self.run_screen(company, **options)["periods"] if p["period_end"] == end]
        self.assertEqual(len(found), 1)
        return found[0]

    def metric(self, company, metric_id, **options):
        return [m for m in self.period(company, **options)["metrics"] if m["id"] == metric_id][0]

    def assert_value(self, metric, value):
        self.assertEqual((metric["status"], metric.get("value"), metric["reasons"]), ("available", value, []))

    def assert_unavailable(self, metric, *reasons):
        self.assertEqual(metric["status"], "unavailable")
        self.assertNotIn("value", metric)
        self.assertEqual([(r["code"], r["input"]) for r in metric["reasons"]], list(reasons))

    def role(self, metric, role):
        return [i for i in metric["inputs"] if i["role"] == role][0]


class CalculationTests(Base):
    def test_three_metrics_with_sources_and_anchor(self):
        company = Company().standard()
        self.assert_value(self.metric(company, NI), "110")
        self.assert_value(self.metric(company, GROWTH), "0.2000000000")
        ratio = self.metric(company, RATIO)
        self.assert_value(ratio, "0.1000000000")
        self.assertEqual((ratio["anchors"], ratio["flags"]), ([accession(1)], ["NO_ACCEPTANCE_TIME"]))
        begin = self.role(ratio, "beginning_assets")
        self.assertEqual((begin["period_start"], begin["period_end"], begin["document_id"], begin["form"]),
                         (None, BEGIN, accession(1), "10-K"))
        self.assertEqual((self.role(ratio, "net_income")["period_start"], len(begin["content_hash"])),
                         (YEAR[0], 64))

    def test_rounding_is_half_even_at_ten_places(self):
        # growth = 5e-11 and 15e-11 are exact ties.
        for end, expected in ((20_000_000_001, "0.0000000000"), (20_000_000_003, "0.0000000002")):
            company = Company().standard(begin=20_000_000_000, end=end)
            self.assert_value(self.metric(company, GROWTH), expected)

    def test_no_negative_zero_and_negative_results(self):
        self.assert_value(self.metric(Company().standard(begin=10**12, end=10**12 - 1), GROWTH), "0.0000000000")
        company = Company().standard(ni=-110, begin=1200, end=1000)
        self.assert_value(self.metric(company, GROWTH), "-0.1666666667")
        self.assert_value(self.metric(company, RATIO), "-0.1000000000")

    def test_zero_net_income_is_a_value_not_a_gap(self):
        company = Company().standard(ni=0)
        self.assert_value(self.metric(company, NI), "0")
        self.assert_value(self.metric(company, RATIO), "0.0000000000")

    def test_ambient_decimal_context_has_no_effect(self):
        company = Company().standard(ni=1, begin=3, end=4)
        expected = self.metric(company, RATIO)["value"]
        with localcontext(Context(prec=3, rounding=ROUND_DOWN)):
            self.assertEqual(self.metric(company, RATIO)["value"], expected)
        self.assertEqual(expected, "0.2857142857")

    def test_large_values_keep_precision(self):
        company = Company().standard(begin=10**25, end=10**25 + 10**15)
        self.assert_value(self.metric(company, GROWTH), "0.0000000001")


class SelectionTests(Base):
    def test_ineligible_sources_only(self):
        for form in ("10-Q", "8-K", "DEF 14A", "10-KT", "20-F"):
            with self.subTest(form=form):
                company = (Company().file(1, ni=[(*YEAR, 110)], assets=[(END, 1200)])
                           .file(2, form, assets=[(BEGIN, 1000)]))
                self.assert_unavailable(self.metric(company, GROWTH), ("INELIGIBLE_SOURCES_ONLY", "beginning_assets"))

    def test_ineligible_annual_income_lists_no_period(self):
        for form in ("10-KT", "20-F", "8-K"):
            company = Company().file(1, form, ni=[(*YEAR, 110)])
            result = self.run_screen(company)
            self.assertEqual((result["periods"], result["reasons"]), ([], ["NO_ELIGIBLE_ANNUAL_PERIOD"]))

    def test_eligibility_applies_before_latest_revision(self):
        company = (Company().standard()
                   .file(2, "10-Q", "2023-05-01", assets=[(END, 999)])
                   .file(3, "DEF 14A", "2023-06-01", ni=[(*YEAR, 5)]))
        growth, ratio = self.metric(company, GROWTH), self.metric(company, RATIO)
        self.assert_value(growth, "0.2000000000")
        self.assert_value(ratio, "0.1000000000")
        self.assertIn("INELIGIBLE_VALUE_DIFFERS", growth["flags"])
        self.assertNotIn("REVISED", ratio["flags"])
        self.assertEqual(self.role(ratio, "net_income")["document_id"], accession(1))

    def test_older_or_equal_ineligible_values_are_not_flagged(self):
        company = (Company().standard().file(2, "10-Q", "2023-01-01", assets=[(END, 999)])
                   .file(3, "10-Q", "2023-05-01", assets=[(END, 1200)]))
        self.assertEqual(self.metric(company, GROWTH)["flags"], ["NO_ACCEPTANCE_TIME"])

    def test_latest_eligible_revision_wins_including_reversion(self):
        company = (Company().standard(1, ni=110).standard(2, ni=90, filed="2023-04-01")
                   .standard(3, ni=110, filed="2023-06-01"))
        metric = self.metric(company, NI)
        self.assert_value(metric, "110")
        self.assertEqual(metric["inputs"][0]["document_id"], accession(3))
        self.assertIn("REVISED", metric["flags"])

    def test_agreeing_same_time_filings_are_all_listed(self):
        company = Company().standard(1).standard(2, form="10-K/A")
        ratio = self.metric(company, RATIO)
        self.assert_value(ratio, "0.1000000000")
        self.assertEqual(ratio["anchors"], [accession(1), accession(2)])
        self.assertEqual(self.role(ratio, "net_income")["tied_documents"], [accession(1), accession(2)])
        self.assertIn("AMENDMENT_SOURCE", ratio["flags"])  # the cited (greatest) accession is the amendment


class AmendmentTests(Base):
    def conflicted(self):
        return (Company().standard(1, ni=100, filed="2023-02-01")
                # Same filing date, so identical availability; different acceptance times must not order them.
                .standard(2, ni=110, filed="2023-03-01", accepted="2023-03-01T14:00:00.000Z")
                .standard(3, ni=120, filed="2023-03-01", form="10-K/A", accepted="2023-03-01T20:00:00.000Z"))

    def test_same_availability_conflict_has_no_tie_break_or_fallback(self):
        company = self.conflicted()
        for metric_id in (NI, RATIO):
            metric = self.metric(company, metric_id)
            self.assert_unavailable(metric, ("AMBIGUOUS_REVISION", "net_income"))
            entry = self.role(metric, "net_income")
            self.assertEqual(entry["conflicting_documents"], [accession(2), accession(3)])
            self.assertNotIn("value", entry)
        self.assert_value(self.metric(company, GROWTH), "0.2000000000")

    def test_later_filing_resolves_conflict(self):
        company = self.conflicted().standard(4, ni=130, filed="2023-04-01", form="10-K/A")
        self.assert_value(self.metric(company, NI), "130")

    def test_existing_availability_orders_a_late_acceptance(self):
        """A later acceptance moves availability itself; that is existing behaviour, not a tie-break."""
        company = (Company().standard(1, ni=100, filed="2023-03-01")
                   .standard(2, ni=120, filed="2023-03-01", form="10-K/A", accepted="2023-03-05T15:00:00.000Z"))
        self.assert_value(self.metric(company, NI), "120")

    def test_amendment_supersedes_only_what_it_reports(self):
        company = Company().standard().file(2, "10-K/A", "2023-04-01", ni=[(*YEAR, 90)])
        self.assert_value(self.metric(company, NI), "90")
        self.assert_value(self.metric(company, GROWTH), "0.2000000000")
        ratio = self.metric(company, RATIO)
        self.assert_unavailable(ratio, ("INCONSISTENT_VINTAGE", None))
        self.assertEqual(ratio["anchors"], [])
        self.assertEqual([i["value"] for i in ratio["inputs"]], ["90", "1200", "1000"])

    def test_amendment_omitting_a_fact_keeps_earlier_value(self):
        company = Company().standard().file(2, "10-K/A", "2023-04-01", assets=[(END, 1200)])
        self.assert_value(self.metric(company, RATIO), "0.1000000000")

    def test_ineligible_filing_cannot_anchor(self):
        company = (Company().file(1, ni=[(*YEAR, 110)], assets=[(END, 1200)])
                   .file(2, filed="2022-02-15", assets=[(BEGIN, 1000)])
                   .file(3, "10-Q", "2023-05-01", ni=[(*YEAR, 110)], assets=[(BEGIN, 1000), (END, 1200)]))
        self.assert_unavailable(self.metric(company, GROWTH), ("INCONSISTENT_VINTAGE", None))

    def test_unchanged_repeats_keep_anchor(self):
        company = Company().standard().file(2, filed="2024-02-15", ni=[(*YEAR, 110)], assets=[(END, 1200)])
        ratio = self.metric(company, RATIO, as_of="2024-06-01T00:00:00")
        self.assert_value(ratio, "0.1000000000")
        self.assertEqual(ratio["anchors"], [accession(1)])
        self.assertIn("MIXED_SOURCE_FILINGS", ratio["flags"])


class AlignmentTests(Base):
    def test_missing_or_misdated_beginning_balance(self):
        for dated in (None, "2021-12-30", "2022-01-01"):
            with self.subTest(dated=dated):
                balances = [(END, 1200)] + ([(dated, 1000)] if dated else [])
                company = Company().file(1, ni=[(*YEAR, 110)], assets=balances)
                self.assert_unavailable(self.metric(company, GROWTH), ("NO_VISIBLE_VALUE", "beginning_assets"))
                self.assert_value(self.metric(company, NI), "110")

    def test_missing_ending_balance_and_multiple_reasons(self):
        company = Company().file(1, ni=[(*YEAR, 110)])
        self.assert_unavailable(self.metric(company, RATIO), ("NO_VISIBLE_VALUE", "ending_assets"),
                                ("NO_VISIBLE_VALUE", "beginning_assets"))

    def test_non_positive_assets(self):
        for begin, end, role in ((0, 1200, "beginning_assets"), (1000, 0, "ending_assets"),
                                 (-5, 1200, "beginning_assets"), (1000, -5, "ending_assets")):
            with self.subTest(begin=begin, end=end):
                company = Company().standard(begin=begin, end=end)
                self.assert_unavailable(self.metric(company, GROWTH), ("NON_POSITIVE_ASSETS", role))
                self.assert_unavailable(self.metric(company, RATIO), ("NON_POSITIVE_ASSETS", role))
                self.assert_value(self.metric(company, NI), "110")

    def test_annual_length_boundaries(self):
        for days, listed in ((349, False), (350, True), (380, True), (381, False)):
            end = (date(2022, 1, 1) + timedelta(days=days - 1)).isoformat()
            company = Company().file(1, filed="2023-03-01", ni=[("2022-01-01", end, 1)])
            self.assertEqual(len(self.run_screen(company)["periods"]), int(listed), days)

    def test_only_quarterly_data(self):
        self.assertEqual(self.run_screen(Company())["reasons"], ["NO_ELIGIBLE_ANNUAL_PERIOD"])

    def test_year_length_flags(self):
        cases = (("2022-12-30", 364, []), ("2022-12-31", 365, []), ("2023-01-01", 366, []),
                 ("2023-01-06", 371, ["FIFTY_THREE_WEEK_YEAR"]), ("2022-12-26", 360, ["NONSTANDARD_YEAR_LENGTH"]),
                 ("2023-01-05", 370, ["NONSTANDARD_YEAR_LENGTH"]))
        for end, days, flags in cases:
            with self.subTest(days=days):
                company = Company().file(1, filed="2023-03-01", ni=[("2022-01-01", end, 110)],
                                         assets=[(BEGIN, 1000), (end, 1200)])
                period = self.period(company, end=end)
                self.assertEqual((period["period_days"], period["flags"]), (days, flags))
                # Reported figures are never annualized.
                self.assertEqual([m["value"] for m in period["metrics"]], ["110", "0.2000000000", "0.1000000000"])

    def test_overlapping_periods_including_non_adjacent(self):
        company = (Company().standard()
                   .file(2, ni=[("2022-01-02", "2023-01-01", 1), ("2021-12-25", "2022-12-24", 1)])
                   .file(3, filed="2023-03-01", ni=[("2019-01-01", "2019-12-31", 7)]))
        periods = self.run_screen(company)["periods"]
        self.assertEqual(len(periods), 4)
        for period in periods[1:]:
            for metric in period["metrics"]:
                self.assert_unavailable(metric, ("OVERLAPPING_PERIODS", None))
        # Only the first of the cluster follows a real gap after 2019; overlaps themselves are not gaps.
        self.assertEqual(["PERIOD_GAP" in p["flags"] for p in periods], [False, True, False, False])
        self.assert_value(periods[0]["metrics"][0], "7")

    def test_period_gap_flag(self):
        company = (Company().standard(filed="2025-03-01")
                   .file(2, filed="2021-02-15", ni=[("2020-01-01", "2020-12-31", 1)]))
        periods = self.run_screen(company, as_of="2025-06-01T00:00:00")["periods"]
        self.assertEqual(["PERIOD_GAP" in p["flags"] for p in periods], [False, True])
        self.assertEqual(periods[1]["metrics"][1]["value"], "0.2000000000")


class CutoffTests(Base):
    def test_value_appears_exactly_at_availability(self):
        company = Company().standard()
        boundary = at("2023-02-16T05:00:00")
        before = screen([company.snapshot()], boundary - timedelta(seconds=1))["companies"][0]
        self.assertEqual(before["periods"], [])
        self.assertEqual(len(screen([company.snapshot()], boundary)["companies"][0]["periods"]), 1)

    def test_later_filings_do_not_influence_anything(self):
        company = Company().standard()
        baseline = self.run_screen(company, as_of="2023-03-01T00:00:00")
        company.standard(2, ni=1, begin=2, end=3, filed="2023-06-01")
        company.file(3, "10-Q", "2023-06-01", assets=[(END, 5)])
        later = self.run_screen(company, as_of="2023-03-01T00:00:00")
        for result in (baseline, later):
            for key in ("snapshot_hash", "sources"):
                result.pop(key)
            for metric in (m for p in result["periods"] for m in p["metrics"]):
                for entry in metric["inputs"]:
                    entry.pop("source_url", None)
        self.assertEqual(baseline, later)

    def test_staleness_boundary_and_month_end(self):
        company = Company().standard()  # ends 2022-12-31; +15 months = 2024-03-31
        on_limit = self.run_screen(company, as_of="2024-03-31T12:00:00")
        self.assertEqual((on_limit["periods"][0]["flags"], "LATEST_ANNUAL_PERIOD_STALE" in on_limit["warnings"]),
                         ([], False))
        past = self.run_screen(company, as_of="2024-04-01T12:00:00")
        self.assertEqual(past["periods"][0]["flags"], ["STALE_PERIOD"])
        self.assertIn("LATEST_ANNUAL_PERIOD_STALE", past["warnings"])
        # The day is judged in New York: 02:00 UTC on 1 April is still 31 March there.
        self.assertEqual(self.period(company, as_of="2024-04-01T02:00:00")["flags"], [])

    def test_add_months_clamps(self):
        self.assertEqual(add_months(date(2023, 11, 30), 15), date(2025, 2, 28))
        self.assertEqual(add_months(date(2022, 11, 30), 15), date(2024, 2, 29))
        self.assertEqual(add_months(date(2022, 1, 31), 11), date(2022, 12, 31))

    def test_stale_threshold_configurable_and_recorded(self):
        snapshot = Company().standard().snapshot()
        report = screen([snapshot], at("2024-04-01T12:00:00"), stale_after_months=24)
        self.assertEqual(report["configuration"]["stale_after_months"], 24)
        self.assertEqual(report["companies"][0]["periods"][0]["flags"], [])
        for bad in (0, -1, 1.5, True, "15", 1201):
            with self.subTest(bad=bad), self.assertRaises(ScreenError):
                screen([snapshot], at("2024-04-01T12:00:00"), stale_after_months=bad)

    def test_only_latest_period_raises_company_staleness_warning(self):
        company = (Company().standard()
                   .file(2, filed="2024-02-15", ni=[("2023-01-01", "2023-12-31", 1)]))
        result = self.run_screen(company, as_of="2024-06-01T00:00:00")
        self.assertEqual(["STALE_PERIOD" in p["flags"] for p in result["periods"]], [True, False])
        self.assertNotIn("LATEST_ANNUAL_PERIOD_STALE", result["warnings"])
        self.assertEqual(result["latest_annual_period_end"], "2023-12-31")

    def test_retrieval_warnings(self):
        company = Company().standard()
        facts, filings = company.sources()
        later = RawSource(filings.role, filings.url, at("2026-01-15T12:00:05"), filings.origin, filings.body)
        snapshot = normalize(CIK, "INVT", CONCEPTS, facts, later)
        reconstructed, incomplete = "RECONSTRUCTED_FROM_LATER_RETRIEVAL", "COVERAGE_INCOMPLETE_AFTER_RETRIEVAL"
        for moment, expected, observed in (("2026-01-15T11:59:59", [reconstructed], False),
                                           ("2026-01-15T12:00:00", [reconstructed], False),
                                           ("2026-01-15T12:00:01", [reconstructed, incomplete], False),
                                           ("2026-01-15T12:00:05", [incomplete], True),
                                           ("2030-01-01T00:00:00", [incomplete], True)):
            result = screen([snapshot], at(moment))["companies"][0]
            found = [w for w in result["warnings"] if w in (reconstructed, incomplete)]
            self.assertEqual((found, result["observed_by_as_of"]), (expected, observed), moment)
            self.assertEqual([s["retrieved_at"] for s in result["sources"]],
                             ["2026-01-15T12:00:00+00:00", "2026-01-15T12:00:05+00:00"])


class RunTests(Base):
    def test_naive_cutoff_and_empty_run(self):
        with self.assertRaises(ValueError):
            screen([Company().standard().snapshot()], datetime(2024, 1, 1))
        with self.assertRaises(ScreenError):
            screen([], at("2024-01-01T00:00:00"))

    def test_altered_snapshot(self):
        snapshot = Company().standard().snapshot()
        snapshot["values"][0]["value"] = "2"
        with self.assertRaisesRegex(ScreenError, "hash"):
            screen([snapshot], at("2024-01-01T00:00:00"))

    def test_required_concepts(self):
        company = Company().standard()
        for concepts in (CONCEPTS[:1], CONCEPTS[1:]):
            with self.assertRaisesRegex(ScreenError, "needs us-gaap"):
                screen([company.snapshot(concepts=concepts)], at("2024-01-01T00:00:00"))
        snapshot = company.snapshot()
        snapshot["requested_concepts"][0]["unit"] = "EUR"
        snapshot["snapshot_hash"] = digest({k: v for k, v in snapshot.items() if k != "snapshot_hash"})
        with self.assertRaisesRegex(ScreenError, "needs us-gaap"):
            screen([snapshot], at("2024-01-01T00:00:00"))

    def test_duplicate_company(self):
        snapshot = Company().standard().snapshot()
        with self.assertRaisesRegex(ScreenError, "one snapshot per company"):
            screen([snapshot, copy.deepcopy(snapshot)], at("2024-01-01T00:00:00"))

    def test_unlisted_live_company_refused_and_fixture_labelled(self):
        company = Company().standard()
        with self.assertRaisesRegex(ScreenError, "universe"):
            screen([company.snapshot(origin="sec_live")], at("2024-01-01T00:00:00"))
        self.assertIn("NOT_LIVE_SOURCE", self.run_screen(company)["warnings"])

    def test_deterministic_regardless_of_input_order(self):
        first, second = Company().standard(), Company("9999999998").standard()
        for number in range(2, 6):
            first.standard(number, filed=f"2023-0{number}-01")
        moment = at("2024-01-01T00:00:00")
        expected = to_json(screen([first.snapshot(), second.snapshot()], moment))
        shuffled = first.snapshot()
        random.Random(1).shuffle(shuffled["values"])
        shuffled["snapshot_hash"] = digest({k: v for k, v in shuffled.items() if k != "snapshot_hash"})
        actual = screen([second.snapshot(), shuffled], moment)
        actual["companies"][1]["snapshot_hash"] = first.snapshot()["snapshot_hash"]
        self.assertEqual(to_json(actual), expected)
        self.assertEqual([c["cik"] for c in actual["companies"]], ["9999999998", CIK])

    def test_report_is_provisional_and_gives_no_advice(self):
        report = screen([Company().standard().snapshot()], at("2024-01-01T00:00:00"))
        self.assertEqual(report["report_status"], "PROVISIONAL")
        self.assertIn("original filings", report["provisional_reason"])

        def keys(value):
            if isinstance(value, dict):
                return set(value) | set().union(*map(keys, value.values()))
            return set().union(set(), *map(keys, value)) if isinstance(value, list) else set()
        self.assertFalse(keys(report) & {"score", "rank", "rating", "recommendation", "signal"})
        labels = " ".join(m["id"] + " " + m["label"] for m in report["companies"][0]["periods"][0]["metrics"])
        self.assertNotRegex(labels.lower(), "return|shareholder|profitab")
        self.assertTrue(any("noncontrolling" in n for n in report["notices"]))


class CommandTests(Base):
    def setUp(self):
        for name in ("connect", "connect_ex"):  # restores the originals after main() installs its guard
            guard = patch.object(socket.socket, name, getattr(socket.socket, name))
            guard.start()
            self.addCleanup(guard.stop)
        temp = tempfile.TemporaryDirectory()
        self.addCleanup(temp.cleanup)
        self.root = Path(temp.name)
        self.snapshot = SnapshotStore(self.root).create(CIK, "INVT", CONCEPTS, *Company().standard().sources())

    def command(self, *extra, snapshot=None, as_of="2024-01-01T00:00:00+00:00"):
        output = io.StringIO()
        with contextlib.redirect_stdout(output):
            main(["--store", str(self.root), "--snapshot", snapshot or self.snapshot["snapshot_hash"],
                  "--as-of", as_of, *extra])
        return output.getvalue()

    def test_json_is_repeatable_and_writes_nothing(self):
        before = sorted(self.root.rglob("*"))
        first = self.command()
        self.assertEqual(first, self.command())
        self.assertEqual(json.loads(first)["companies"][0]["periods"][0]["metrics"][1]["value"], "0.2000000000")
        self.assertEqual(sorted(self.root.rglob("*")), before)
        with socket.socket() as probe, self.assertRaisesRegex(RuntimeError, "offline"):
            probe.connect(("127.0.0.1", 9))

    def test_markdown_shows_status_sources_and_reasons(self):
        text = self.command("--format", "markdown")
        for expected in ("**PROVISIONAL.**", "Retrieved 2026-01-15T12:00:00+00:00", accession(1), "2022-12-31",
                         "NetIncomeLoss / average Assets", "NOT_LIVE_SOURCE"):
            self.assertIn(expected, text)
        empty = self.command("--format", "markdown", as_of="2016-01-01T00:00:00+00:00")
        self.assertIn("NO_ELIGIBLE_ANNUAL_PERIOD", empty)

    def test_markdown_shows_unavailable_inputs(self):
        snapshot = Company().file(1, ni=[(*YEAR, 110)]).snapshot()
        text = to_markdown(screen([snapshot], at("2024-01-01T00:00:00")))
        self.assertIn("unavailable: NO_VISIBLE_VALUE (ending_assets)", text)
        self.assertIn("not selected", text)

    def test_stale_option_and_run_errors(self):
        self.assertEqual(json.loads(self.command("--stale-months", "3"))["configuration"]["stale_after_months"], 3)
        for options in ({"as_of": "2024-01-01T00:00:00"}, {"snapshot": "0" * 64}, {"snapshot": "../x"}):
            with self.subTest(options=options), self.assertRaises(ValueError):
                self.command(**options)


if __name__ == "__main__":
    unittest.main()
