"""Offline tests for financial snapshots. All company data here is invented."""
import contextlib
from datetime import datetime, timedelta, timezone
import gzip
import http.client
import io
import json
from pathlib import Path
import socket
import tempfile
import unittest
from unittest.mock import patch
import urllib.error

from control import digest, encode
from financials import (ConceptSpec, RawSource, SnapshotError, SnapshotStore, diagnose, normalize,
                        sec_url, values_as_of)
from sec_snapshot import load_fixture, main
import sec_source
from sec_source import MIN_INTERVAL, SecClient, require_user_agent

# Shape-valid dummy used only with injected transports; it is never transmitted.
DUMMY_AGENT = "Offline Test offline-test@atlas-unit-test.localdomain"
ORIGINAL, AMENDMENT, ANNUAL_2024 = "9999999999-24-000001", "9999999999-24-000002", "9999999999-25-000001"


def at(text):
    return datetime.fromisoformat(text).replace(tzinfo=timezone.utc)


class Fixture(unittest.TestCase):
    def setUp(self):
        def deny(*args, **kwargs):
            raise AssertionError("Network requested by offline test")
        for name in ("connect", "connect_ex"):
            guard = patch.object(socket.socket, name, deny)
            guard.start()
            self.addCleanup(guard.stop)
        self.cik, self.ticker, self.concepts, self.facts_source, self.filing_source = load_fixture()
        self.facts = json.loads(self.facts_source.body)
        self.filings = json.loads(self.filing_source.body)
        temp = tempfile.TemporaryDirectory()
        self.addCleanup(temp.cleanup)
        self.root = Path(temp.name)

    def replace(self, source, body):
        return RawSource(source.role, source.url, source.retrieved_at, source.origin, body)

    def sources(self):
        return (self.replace(self.facts_source, json.dumps(self.facts).encode()),
                self.replace(self.filing_source, json.dumps(self.filings).encode()))

    def build(self):
        return normalize(self.cik, self.ticker, self.concepts, *self.sources())

    def rows(self, concept="Assets"):
        return self.facts["facts"]["us-gaap"][concept]["units"]["USD"]

    def rejected(self, message):
        with self.assertRaisesRegex(SnapshotError, message):
            self.build()

    def pick(self, result, concept="Assets", end="2023-12-31"):
        found = [v for v in result["values"] if v["concept"] == concept and v["period_end"] == end]
        self.assertLessEqual(len(found), 1)
        return found[0] if found else None


class SchemaTests(Fixture):
    def test_snapshot_records_identity_period_provenance_and_hashes(self):
        snapshot = self.build()
        self.assertEqual(snapshot["identity"]["cik"], "9999999999")
        self.assertEqual(snapshot["identity"]["ticker"], "DEMOF")
        self.assertEqual(snapshot["identity"]["exchange"], "FIXTURE")
        self.assertEqual(len(snapshot["values"]), 7)
        value = [v for v in snapshot["values"] if v["concept"] == "Revenues"][0]
        self.assertEqual((value["period_start"], value["period_end"]), ("2023-01-01", "2023-12-31"))
        self.assertEqual((value["unit"], value["value"], value["document_id"]), ("USD", "3100000", ORIGINAL))
        self.assertEqual(value["source_url"], "fixture://sec_fixture/companyfacts.json")
        self.assertEqual(value["filed_date"], "2024-02-15")
        self.assertEqual(value["accepted_at"], "2024-02-15T21:10:00+00:00")
        self.assertEqual(value["available_at"], "2024-02-16T05:00:00+00:00")
        self.assertEqual(value["retrieved_at"], "2025-03-01T12:00:00+00:00")
        self.assertEqual(value["source_sha256"], snapshot["sources"][0]["sha256"])
        self.assertEqual(len(value["content_hash"]), 64)
        body = {k: v for k, v in snapshot.items() if k != "snapshot_hash"}
        self.assertEqual(digest(body), snapshot["snapshot_hash"])

    def test_deterministic_and_content_hash_ignores_retrieval_time(self):
        first = self.build()
        self.assertEqual(first, self.build())
        self.facts_source = RawSource("companyfacts", self.facts_source.url, at("2025-04-01T00:00:00"),
                                      "fixture", self.facts_source.body)
        later = self.build()
        self.assertNotEqual(first["snapshot_hash"], later["snapshot_hash"])
        self.assertEqual([v["content_hash"] for v in first["values"]], [v["content_hash"] for v in later["values"]])

    def test_decimal_values_keep_precision(self):
        body = self.facts_source.body.replace(b'"val": 5000000', b'"val": 12345678901234567.89')
        snapshot = normalize(self.cik, self.ticker, self.concepts, self.replace(self.facts_source, body), self.filing_source)
        self.assertIn("12345678901234567.89", [v["value"] for v in snapshot["values"]])

    def test_filing_absent_from_recent_list_has_no_acceptance_time(self):
        for column in self.filings["filings"]["recent"].values():
            column.pop()  # drop the oldest filing
        value = [v for v in self.build()["values"] if v["document_id"] == ORIGINAL][0]
        self.assertIsNone(value["accepted_at"])
        self.assertEqual(value["availability_basis"], "DAY_AFTER_FILING_ET")

    def test_naive_retrieval_time_refused(self):
        with self.assertRaises(SnapshotError):
            RawSource("companyfacts", "fixture://x", datetime(2025, 3, 1), "fixture", b"{}")

    def test_fixture_cannot_claim_sec_url_and_origins_cannot_mix(self):
        facts, filings = self.sources()
        disguised = RawSource(facts.role, sec_url(facts.role, self.cik), facts.retrieved_at, "fixture", facts.body)
        with self.assertRaisesRegex(SnapshotError, "origin"):
            normalize(self.cik, self.ticker, self.concepts, disguised, filings)
        live = RawSource(facts.role, sec_url(facts.role, self.cik), facts.retrieved_at, "sec_live", facts.body)
        with self.assertRaisesRegex(SnapshotError, "mix"):
            normalize(self.cik, self.ticker, self.concepts, live, filings)


class MissingFieldTests(Fixture):
    def test_each_required_fact_field(self):
        original = self.facts_source.body
        for field in ("end", "val", "accn", "form", "filed"):
            for replacement in ("absent", None):
                with self.subTest(field=field, replacement=replacement):
                    self.facts = json.loads(original)
                    if replacement == "absent":
                        del self.rows()[0][field]
                    else:
                        self.rows()[0][field] = None
                    with self.assertRaises(SnapshotError):
                        self.build()

    def test_duration_requires_start(self):
        del self.rows("Revenues")[0]["start"]
        self.rejected("start")

    def test_instant_refuses_start(self):
        self.rows()[0]["start"] = "2023-01-01"
        self.rejected("instant")

    def test_missing_requested_concept(self):
        del self.facts["facts"]["us-gaap"]["Revenues"]
        self.rejected("Revenues")

    def test_empty_fact_list(self):
        self.rows().clear()
        self.rejected("No facts")

    def test_missing_identity_fields(self):
        del self.facts["entityName"]
        self.rejected("entityName")

    def test_wrong_company_or_ticker(self):
        self.filings["cik"] = "1"
        self.rejected("CIK")
        self.filings["cik"] = "9999999999"
        self.ticker = "OTHER"
        self.rejected("ticker")

    def test_non_numeric_values(self):
        for bad in ("5000000", True, [1]):
            with self.subTest(bad=bad):
                self.rows()[0]["val"] = bad
                self.rejected("number")

    def test_non_finite_and_duplicate_keys(self):
        for old, new in ((b'"val": 5000000', b'"val": NaN'),
                         (b'"val": 5000000', b'"val": 5000000, "val": 1')):
            facts = self.replace(self.facts_source, self.facts_source.body.replace(old, new))
            with self.assertRaises(SnapshotError):
                normalize(self.cik, self.ticker, self.concepts, facts, self.filing_source)


class UnitTests(Fixture):
    def test_second_unit_for_a_concept_is_a_conflict(self):
        self.facts["facts"]["us-gaap"]["Assets"]["units"]["EUR"] = [dict(self.rows()[0])]
        self.rejected("Conflicting units")

    def test_unexpected_unit_is_not_converted(self):
        units = self.facts["facts"]["us-gaap"]["Assets"]["units"]
        units["shares"] = units.pop("USD")
        self.rejected("Conflicting units")


class RevisionTests(Fixture):
    def test_all_versions_are_preserved(self):
        versions = [v for v in self.build()["values"] if v["concept"] == "Assets" and v["period_end"] == "2023-12-31"]
        self.assertEqual([v["value"] for v in versions], ["5000000", "4800000", "4800000"])
        self.assertEqual(len({v["content_hash"] for v in versions}), 3)

    def test_as_of_selects_the_version_then_available(self):
        snapshot = self.build()
        before = self.pick(values_as_of(snapshot, at("2024-03-01T00:00:00")))
        self.assertEqual((before["value"], before["revised"], before["versions_known"]), ("5000000", False, 1))
        after = self.pick(values_as_of(snapshot, at("2024-06-01T00:00:00")))
        self.assertEqual((after["value"], after["revised"], after["document_id"]), ("4800000", True, AMENDMENT))
        latest = self.pick(values_as_of(snapshot, at("2025-03-01T12:00:00")))
        self.assertEqual((latest["document_id"], latest["versions_known"]), (ANNUAL_2024, 3))

    def test_one_filing_with_two_values_is_rejected(self):
        self.rows().append({**self.rows()[0], "val": 1})
        self.rejected("conflicting entries")

    def test_identical_duplicate_row_is_collapsed(self):
        self.rows().append(dict(self.rows()[0]))
        self.assertEqual(len(self.build()["values"]), 7)

    def test_unorderable_same_day_revisions_are_refused(self):
        self.rows().append({**self.rows()[0], "val": 1, "accn": "9999999999-24-000009"})
        snapshot = self.build()
        with self.assertRaisesRegex(SnapshotError, "Cannot order"):
            values_as_of(snapshot, at("2024-03-01T00:00:00"))
        # A later filing supersedes the ambiguous pair.
        self.assertEqual(self.pick(values_as_of(snapshot, at("2024-06-01T00:00:00")))["value"], "4800000")

    def test_new_retrieval_with_changed_history_does_not_overwrite_old(self):
        store = SnapshotStore(self.root)
        first = store.create(self.cik, self.ticker, self.concepts, *self.sources())
        self.rows()[0]["val"] = 4999999
        second = store.create(self.cik, self.ticker, self.concepts, *self.sources())
        self.assertNotEqual(first["snapshot_hash"], second["snapshot_hash"])
        self.assertEqual(store.load(first["snapshot_hash"]), first)
        self.assertEqual(store.load(second["snapshot_hash"]), second)


class FutureInformationTests(Fixture):
    def test_later_filings_are_invisible(self):
        result = values_as_of(self.build(), at("2024-03-01T00:00:00"))
        self.assertEqual({v["document_id"] for v in result["values"]}, {ORIGINAL})
        self.assertIsNone(self.pick(result, end="2024-12-31"))

    def test_value_hidden_until_filing_day_ends_in_new_york(self):
        snapshot = self.build()
        boundary = at("2024-02-16T05:00:00")
        self.assertEqual(values_as_of(snapshot, boundary - timedelta(seconds=1))["values"], [])
        self.assertEqual(len(values_as_of(snapshot, boundary)["values"]), 2)

    def test_daylight_saving_boundary(self):
        value = [v for v in self.build()["values"] if v["document_id"] == AMENDMENT][0]
        self.assertEqual(value["available_at"], "2024-05-11T04:00:00+00:00")

    def test_late_acceptance_delays_availability(self):
        self.filings["filings"]["recent"]["acceptanceDateTime"][2] = "2024-02-20T15:00:00.000Z"
        value = [v for v in self.build()["values"] if v["document_id"] == ORIGINAL][0]
        self.assertEqual(value["available_at"], "2024-02-20T15:00:00+00:00")
        self.assertEqual(value["availability_basis"], "SEC_ACCEPTANCE_TIME")

    def test_reconstruction_is_labeled(self):
        snapshot = self.build()
        self.assertFalse(values_as_of(snapshot, at("2024-06-01T00:00:00"))["observed_by_as_of"])
        self.assertTrue(values_as_of(snapshot, at("2025-03-02T00:00:00"))["observed_by_as_of"])

    def test_naive_as_of_refused(self):
        with self.assertRaises(SnapshotError):
            values_as_of(self.build(), datetime(2024, 6, 1))

    def test_filing_dated_after_retrieval(self):
        self.rows()[0]["filed"] = "2025-03-02"
        self.rejected("later than retrieval")

    def test_period_ending_after_filing(self):
        self.rows()[0]["end"] = "2024-12-31"
        self.rejected("ends after its filing")

    def test_acceptance_after_retrieval(self):
        self.filings["filings"]["recent"]["acceptanceDateTime"][2] = "2025-03-02T00:00:00.000Z"
        self.rejected("later than retrieval")

    def test_filing_date_disagreement(self):
        self.filings["filings"]["recent"]["filingDate"][2] = "2024-02-14"
        self.rejected("disagrees")


class StoreTests(Fixture):
    def create(self):
        self.store = SnapshotStore(self.root)
        return self.store.create(self.cik, self.ticker, self.concepts, self.facts_source, self.filing_source)

    def test_raw_bytes_preserved_separately_and_snapshot_reloads(self):
        snapshot = self.create()
        self.assertEqual((self.root / "raw" / f"{self.facts_source.sha256}.json").read_bytes(), self.facts_source.body)
        self.assertEqual(len(list((self.root / "normalized").glob("*.json"))), 1)
        self.assertEqual(self.create(), snapshot)  # identical re-save is harmless
        self.assertEqual(self.store.load(snapshot["snapshot_hash"]), snapshot)
        self.assertEqual(list(self.root.rglob("*.tmp")), [])

    def test_rejected_response_is_retained_without_a_snapshot(self):
        self.rows().clear()
        facts, filings = self.sources()
        with self.assertRaises(SnapshotError):
            SnapshotStore(self.root).create(self.cik, self.ticker, self.concepts, facts, filings)
        self.assertEqual((self.root / "raw" / f"{facts.sha256}.json").read_bytes(), facts.body)
        self.assertEqual(len(list((self.root / "receipts").glob("*.json"))), 2)
        self.assertFalse((self.root / "normalized").exists())

    def test_altered_raw_source_detected(self):
        snapshot = self.create()
        (self.root / "raw" / f"{self.facts_source.sha256}.json").write_bytes(self.facts_source.body + b" ")
        with self.assertRaises(SnapshotError):
            self.store.load(snapshot["snapshot_hash"])
        with self.assertRaisesRegex(SnapshotError, "will not be overwritten"):
            self.create()

    def test_altered_value_detected_even_when_rehashed(self):
        snapshot = self.create()
        body = {k: v for k, v in snapshot.items() if k != "snapshot_hash"}
        body["values"][0]["value"] = "1"
        forged = {**body, "snapshot_hash": digest(body)}
        (self.root / "normalized" / f"{forged['snapshot_hash']}.json").write_text(encode(forged))
        with self.assertRaisesRegex(SnapshotError, "does not match"):
            self.store.load(forged["snapshot_hash"])

    def test_path_like_hash_refused(self):
        with self.assertRaises(SnapshotError):
            SnapshotStore(self.root).load("../raw")

    def test_offline_commands(self):
        def run(*argv):
            output = io.StringIO()
            with contextlib.redirect_stdout(output):
                main(["--store", str(self.root), *argv])
            return json.loads(output.getvalue())
        # main() installs its own network guard; setUp's patches restore the originals afterwards.
        created = run("fixture")
        self.assertEqual(created["origin"], "fixture")
        shown = run("show", created["snapshot_hash"], "--as-of", "2024-03-01T00:00:00+00:00")
        self.assertEqual(self.pick(shown)["value"], "5000000")


class PeriodClassificationTests(Fixture):
    def classify(self, start, end, form="10-Q"):
        """Add one invented Revenues row to the fixture and return how it is described."""
        self.rows("Revenues").append({"start": start, "end": end, "val": 1, "accn": "9999999999-25-000009",
                                      "form": form, "filed": "2025-02-20"})
        found = [v for v in values_as_of(self.build(), at("2025-03-01T00:00:00"))["values"]
                 if (v["period_start"], v["period_end"]) == (start, end)][0]
        self.rows("Revenues").pop()
        return found["period_length"], found["starts_fiscal_year"]

    def test_instants_have_no_length_or_fiscal_alignment(self):
        value = self.pick(values_as_of(self.build(), at("2025-03-01T00:00:00")))
        self.assertEqual((value["period_length"], value["period_days"], value["starts_fiscal_year"]),
                         ("instant", None, None))

    def test_length_boundaries(self):
        for end, length in (("2024-03-19", "other"), ("2024-03-20", "quarter"), ("2024-04-09", "quarter"),
                            ("2024-04-10", "other"), ("2024-06-30", "six_months"), ("2024-09-30", "nine_months"),
                            ("2024-12-14", "other"), ("2024-12-15", "annual"),
                            ("2025-01-14", "annual"), ("2025-01-15", "other")):
            with self.subTest(end=end):
                self.assertEqual(self.classify("2024-01-01", end)[0], length)

    def test_trailing_twelve_months_does_not_move_the_fiscal_year(self):
        self.assertEqual(self.classify("2023-07-01", "2024-06-30"), ("annual", False))

    def test_period_outside_any_known_fiscal_year_is_unknown(self):
        self.assertEqual(self.classify("2019-01-01", "2019-03-31"), ("quarter", None))


class DiagnosticTests(Fixture):
    def report(self):
        return diagnose(self.cik, self.ticker, self.concepts, *self.sources())

    def concept(self, report, name="Assets"):
        return [c for c in report["concepts"] if c["concept"] == name][0]

    def test_clean_input(self):
        report = self.report()
        self.assertTrue(report["compatible"])
        self.assertEqual((report["first_rejection"], report["source_problems"]), (None, []))
        assets = self.concept(report)
        self.assertEqual((assets["rows"], assets["rows_accepted"], assets["rows_in_recent_filings"]), (4, 4, 4))
        self.assertEqual((assets["units_found"], assets["problems"], assets["unrecognized_fields"]), (["USD"], [], []))

    def test_reports_every_problem_where_normalize_stops_at_one(self):
        del self.rows()[0]["filed"]
        self.rows()[1]["val"] = "text"
        self.rows()[2]["surprise"] = 1
        self.rows().append("not a row")
        self.facts["facts"]["us-gaap"]["Revenues"]["units"]["EUR"] = []
        report = self.report()
        self.assertFalse(report["compatible"])
        self.assertIn("filed", report["first_rejection"] + str(self.concept(report)["problems"]))
        assets = self.concept(report)
        self.assertEqual((assets["rows"], assets["rows_accepted"]), (5, 2))
        self.assertEqual([p["first_row"] for p in assets["problems"]], [0, 1, 4])
        self.assertEqual(assets["unrecognized_fields"], ["surprise"])
        revenues = self.concept(report, "Revenues")
        self.assertEqual(revenues["units_found"], ["EUR", "USD"])
        self.assertIn("Conflicting units", revenues["problems"][0]["message"])
        self.assertEqual(revenues["rows_accepted"], 3)

    def test_same_failure_on_different_filings_is_grouped(self):
        for row in self.rows()[:2]:
            row["filed"] = "2024-01-31"
            row["end"] = "2023-12-31"
        problems = self.concept(self.report())["problems"]
        self.assertEqual([(p["count"], p["first_row"]) for p in problems], [(2, 0)])

    def test_unknown_field_alone_stays_compatible(self):
        self.rows()[0]["surprise"] = 1
        report = self.report()
        self.assertTrue(report["compatible"])
        self.assertEqual(self.concept(report)["unrecognized_fields"], ["surprise"])

    def test_conflicting_entries_and_missing_concept(self):
        self.rows().append({**self.rows()[0], "val": 1})
        self.concepts.append(ConceptSpec("us-gaap", "Absent", "USD", "instant"))
        report = self.report()
        self.assertIn("conflicting entries", self.concept(report)["problems"][0]["message"])
        self.assertIn("Absent", self.concept(report, "Absent")["problems"][0]["message"])

    def test_bad_filing_list_and_identity_still_checks_rows(self):
        del self.filings["filings"]["recent"]["form"]
        self.filings["tickers"] = ["OTHER"]
        report = self.report()
        self.assertFalse(report["filing_cross_check"])
        self.assertEqual(len(report["source_problems"]), 2)
        self.assertEqual(self.concept(report)["rows_accepted"], 4)

    def test_unreadable_facts(self):
        report = diagnose(self.cik, self.ticker, self.concepts,
                          self.replace(self.facts_source, b"<html>"), self.filing_source)
        self.assertFalse(report["compatible"])
        self.assertIn("not valid JSON", report["source_problems"][0])
        self.assertIn("Not checked", self.concept(report)["problems"][0]["message"])


class RetainedResponseTests(Fixture):
    """The fixture bytes stand in for live responses; nothing is retrieved."""

    def retain(self, source, role=None, when="2025-03-01T12:00:00", body=None):
        role = role or source.role
        live = RawSource(role, sec_url(role, self.cik), at(when), "sec_live", body or source.body)
        SnapshotStore(self.root).put_raw(live)
        return live

    def check(self):
        output = io.StringIO()
        concepts = [a for c in self.concepts for a in
                    ("--concept", f"{c.taxonomy}:{c.concept}:{c.unit}:{c.period_type}")]
        with contextlib.redirect_stdout(output):
            try:
                main(["--store", str(self.root), "check", "--cik", self.cik, "--ticker", self.ticker, *concepts])
                code = 0
            except SystemExit as stop:
                code = stop.code
        return code, json.loads(output.getvalue())

    def test_latest_retrieval_is_checked(self):
        older = self.retain(self.facts_source, when="2025-03-01T12:00:00")
        newer = self.retain(self.facts_source, when="2025-03-02T12:00:00", body=self.facts_source.body + b" ")
        self.retain(self.filing_source)
        self.assertNotEqual(older.sha256, newer.sha256)
        self.assertEqual(SnapshotStore(self.root).latest_live_source("companyfacts", self.cik), newer)
        code, report = self.check()
        self.assertEqual((code, report["compatible"]), (0, True))
        self.assertEqual(report["sources"][0]["sha256"], newer.sha256)
        self.assertFalse((self.root / "normalized").exists())

    def test_incompatible_response_exits_nonzero(self):
        self.retain(self.facts_source, body=b"{}")
        self.retain(self.filing_source)
        code, report = self.check()
        self.assertEqual((code, report["compatible"]), (3, False))

    def test_fixtures_are_never_treated_as_live(self):
        store = SnapshotStore(self.root)
        store.create(self.cik, self.ticker, self.concepts, self.facts_source, self.filing_source)
        with self.assertRaisesRegex(SnapshotError, "No retained live"):
            store.latest_live_source("companyfacts", self.cik)

    def test_altered_receipt_or_body_detected(self):
        live = self.retain(self.facts_source)
        store = SnapshotStore(self.root)
        raw = self.root / "raw" / f"{live.sha256}.json"
        raw.write_bytes(b"{}")
        with self.assertRaisesRegex(SnapshotError, "recorded hash"):
            store.latest_live_source("companyfacts", self.cik)
        receipt = next((self.root / "receipts").glob("*.json"))
        receipt.write_bytes(receipt.read_bytes().replace(b"2025-03-01", b"2026-03-01"))
        with self.assertRaisesRegex(SnapshotError, "altered"):
            store.latest_live_source("companyfacts", self.cik)


class LiveRetrievalTests(Fixture):
    def transport(self, url, headers):
        self.requests.append((url, headers))
        return (self.facts_source if "companyfacts" in url else self.filing_source).body

    def client(self, **options):
        self.requests = []
        return SecClient(transport=self.transport, clock=lambda: at("2025-03-01T12:00:00"), **options)

    def test_disabled_by_default_even_with_user_agent(self):
        with self.assertRaisesRegex(SnapshotError, "disabled"):
            self.client(user_agent=DUMMY_AGENT)

    def test_user_agent_required_and_placeholders_refused(self):
        for bad in (None, "", "Atlas", "person@real-domain.org", "Name name@example.com",
                    "Sample Company Name AdminContact@company.org", "A a@b.org\r\nX-Injected: 1"):
            with self.subTest(bad=bad), self.assertRaises(SnapshotError):
                self.client(live=True, user_agent=bad)
        self.assertEqual(require_user_agent(DUMMY_AGENT), DUMMY_AGENT)

    def test_fetch_command_refuses_without_flag_or_agent(self):
        arguments = ["--store", str(self.root), "fetch", "--cik", "1", "--ticker", "X",
                     "--concept", "us-gaap:Assets:USD:instant"]
        with patch.dict("os.environ", {"ATLAS_SEC_USER_AGENT": DUMMY_AGENT}):
            with self.assertRaisesRegex(SnapshotError, "disabled"):
                main(arguments)
        with patch.dict("os.environ", {}, clear=True):
            with self.assertRaisesRegex(SnapshotError, "ATLAS_SEC_USER_AGENT"):
                main(arguments + ["--live"])
        self.assertEqual(list(self.root.iterdir()), [])

    def test_enabled_client_uses_official_urls_headers_and_pacing(self):
        waits = []
        client = self.client(live=True, user_agent=DUMMY_AGENT, sleep=waits.append, monotonic=lambda: 100.0)
        facts = client.fetch("companyfacts", self.cik)
        filings = client.fetch("submissions", self.cik)
        self.assertEqual([r[0] for r in self.requests],
                         ["https://data.sec.gov/api/xbrl/companyfacts/CIK9999999999.json",
                          "https://data.sec.gov/submissions/CIK9999999999.json"])
        self.assertEqual(self.requests[0][1]["User-Agent"], DUMMY_AGENT)
        self.assertEqual(waits, [MIN_INTERVAL])
        snapshot = normalize(self.cik, self.ticker, self.concepts, facts, filings)
        self.assertEqual({s["origin"] for s in snapshot["sources"]}, {"sec_live"})
        self.assertNotIn(DUMMY_AGENT, encode(snapshot))

    def test_cik_cannot_alter_url(self):
        for bad in ("../1", "1?x=1", "0", "12345678901", -1, True):
            with self.subTest(bad=bad), self.assertRaises(SnapshotError):
                sec_url("companyfacts", bad)


class TransportTests(unittest.TestCase):
    """Exercise the real HTTPS transport against a stand-in opener; no connection is made."""

    def get(self, body=b"", *, status=200, headers=None, error=None):
        class Response(io.BytesIO):
            pass

        class Opener:
            def open(self, request, timeout):
                if error:
                    raise error
                response = Response(body)
                response.status, response.headers = status, headers or {}
                return response
        with patch.object(sec_source.urllib.request, "build_opener", return_value=Opener()) as build:
            try:
                return sec_source._https_get("https://data.sec.gov/submissions/CIK9999999999.json", {})
            finally:
                build.assert_called_once_with(sec_source._NoRedirect)

    def test_plain_and_gzip_bodies(self):
        self.assertEqual(self.get(b"{}"), b"{}")
        self.assertEqual(self.get(gzip.compress(b"{}"), headers={"Content-Encoding": "gzip"}), b"{}")

    def test_failures_become_snapshot_errors(self):
        packed = {"Content-Encoding": "gzip"}
        cases = ({"status": 203}, {"headers": {"Content-Encoding": "br"}},
                 {"body": b"not gzip", "headers": packed},
                 {"body": gzip.compress(b"{}")[:-4], "headers": packed},
                 {"body": gzip.compress(b"{}")[:10] + b"\xff" * 12, "headers": packed},
                 {"error": urllib.error.HTTPError("u", 403, "Forbidden", {}, None)},
                 {"error": urllib.error.URLError("offline")}, {"error": http.client.IncompleteRead(b"")})
        for case in cases:
            with self.subTest(case=case), self.assertRaises(SnapshotError):
                self.get(**case)

    def test_size_limit_applies_before_and_after_decompression(self):
        with patch.object(sec_source, "MAX_BYTES", 64):
            with self.assertRaisesRegex(SnapshotError, "size limit"):
                self.get(b"x" * 65)
            with self.assertRaisesRegex(SnapshotError, "size limit"):
                self.get(gzip.compress(b"x" * 65), headers={"Content-Encoding": "gzip"})

    def test_redirects_refused(self):
        self.assertIsNone(sec_source._NoRedirect().redirect_request(None, None, 302, "", {}, "https://other"))


if __name__ == "__main__":
    unittest.main()
