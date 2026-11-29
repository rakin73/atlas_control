"""Regression tests on compact extracts of retained SEC responses for Apple and Microsoft.

Provenance (URLs, retrieval times, hashes of the full responses) is in each provenance.json.
Expected values were read from the raw rows; they were not checked against the filing documents.
"""
from datetime import datetime, timedelta, timezone
import hashlib
import json
from pathlib import Path
import unittest

from financials import ConceptSpec, RawSource, SnapshotStore, normalize, parse_time, values_as_of

ROOT = Path(__file__).resolve().parent.parent
EXTRACTS = ROOT / "tests/fixtures/sec_real"
RETAINED = ROOT / "runs/snapshots"
CONCEPTS = [ConceptSpec("us-gaap", "Assets", "USD", "instant"),
            ConceptSpec("us-gaap", "NetIncomeLoss", "USD", "duration")]


def at(text):
    return datetime.fromisoformat(text).replace(tzinfo=timezone.utc)


def load(ticker):
    directory = EXTRACTS / ticker.lower()
    provenance = json.loads((directory / "provenance.json").read_text())
    sources = [RawSource(ref["role"], f"fixture://sec_real/{ticker.lower()}/{ref['role']}.json",
                         parse_time(ref["retrieved_at"]), "fixture",
                         (directory / f"{ref['role']}.json").read_bytes()) for ref in provenance["full_sources"]]
    return provenance, sources, normalize(provenance["cik"], ticker, CONCEPTS, *sources)


class RealExtract(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.data = {ticker: load(ticker) for ticker in ("AAPL", "MSFT")}

    def pick(self, ticker, when, start, end):
        result = values_as_of(self.data[ticker][2], at(when) if isinstance(when, str) else when)
        found = [v for v in result["values"] if (v["period_start"], v["period_end"]) == (start, end)
                 and v["concept"] == ("Assets" if start is None else "NetIncomeLoss")]
        self.assertLessEqual(len(found), 1)
        return found[0] if found else None

    def latest(self, ticker, start, end):
        return self.pick(ticker, "2026-11-30T00:00:00", start, end)

    def assert_revision(self, ticker, start, end, boundary, before, after, accession):
        """The old value holds until the second the revising filing becomes available."""
        moment = at(boundary)
        self.assertEqual(self.pick(ticker, moment - timedelta(seconds=1), start, end)["value"], before)
        chosen = self.pick(ticker, moment, start, end)
        self.assertEqual((chosen["value"], chosen["document_id"], chosen["revised"]), (after, accession, True))


class MappingTests(RealExtract):
    def test_values_units_dates_and_accessions_match_raw_rows(self):
        for ticker, (provenance, sources, snapshot) in self.data.items():
            facts = json.loads(sources[0].body)["facts"]["us-gaap"]
            normalized = {(v["concept"], v["period_start"], v["period_end"], v["document_id"]): v
                          for v in snapshot["values"]}
            rows = [(name, row) for name, concept in facts.items() for row in concept["units"]["USD"]]
            self.assertEqual(len(rows), len(normalized))
            for name, row in rows:
                with self.subTest(ticker=ticker, concept=name, accession=row["accn"], end=row["end"]):
                    value = normalized[name, row.get("start"), row["end"], row["accn"]]
                    self.assertEqual((value["value"], value["unit"], value["form"], value["filed_date"]),
                                     (str(row["val"]), "USD", row["form"], row["filed"]))
                    self.assertEqual((value["filing_fiscal_year"], value["filing_fiscal_period"]),
                                     (row["fy"], row["fp"]))

    def test_identity(self):
        self.assertEqual({t: (d[2]["identity"]["cik"], d[2]["identity"]["entity_name"], d[2]["identity"]["exchange"])
                          for t, d in self.data.items()},
                         {"AAPL": ("0000320193", "Apple Inc.", "Nasdaq"),
                          "MSFT": ("0000789019", "MICROSOFT CORP", "Nasdaq")})

    def test_current_reports_and_proxies_may_lack_fiscal_labels(self):
        unlabeled = {(v["form"], v["filing_fiscal_period"]) for d in self.data.values() for v in d[2]["values"]
                     if v["filing_fiscal_year"] is None}
        self.assertEqual(unlabeled, {("8-K", None), ("DEF 14A", None)})

    def test_extract_is_not_presented_as_live(self):
        for _, sources, snapshot in self.data.values():
            self.assertEqual({s["origin"] for s in snapshot["sources"]}, {"fixture"})


class AvailabilityTests(RealExtract):
    def test_summer_and_winter_boundaries(self):
        summer = self.latest("MSFT", "2026-07-01", "2026-09-30")
        self.assertEqual((summer["filed_date"], summer["available_at"]), ("2026-10-28", "2026-10-29T04:00:00+00:00"))
        winter = [v for v in self.data["AAPL"][2]["values"] if v["document_id"] == "0000320193-26-000006"
                  and v["period_start"] == "2025-09-28"][0]
        self.assertEqual((winter["filed_date"], winter["available_at"]), ("2026-01-30", "2026-01-31T05:00:00+00:00"))

    def test_after_hours_acceptance_takes_next_day_filing_date(self):
        value = [v for v in self.data["AAPL"][2]["values"]
                 if v["document_id"] == "0000320193-24-000069" and v["period_start"] == "2023-12-31"][0]
        self.assertEqual((value["accepted_at"], value["filed_date"], value["available_at"]),
                         ("2024-05-02T22:04:25+00:00", "2024-05-03", "2024-05-04T04:00:00+00:00"))
        self.assertIsNone(self.pick("AAPL", "2024-05-04T03:59:59", "2023-12-31", "2024-03-30"))
        self.assertIsNotNone(self.pick("AAPL", "2024-05-04T04:00:00", "2023-12-31", "2024-03-30"))

    def test_filing_older_than_recent_list_has_no_acceptance_time(self):
        value = [v for v in self.data["AAPL"][2]["values"] if v["document_id"] == "0001193125-09-153165"][0]
        self.assertIsNone(value["accepted_at"])
        self.assertEqual(value["availability_basis"], "DAY_AFTER_FILING_ET")

    def test_historical_queries_keep_the_reconstruction_warning(self):
        for ticker, (_, sources, snapshot) in self.data.items():
            retrieved = max(s.retrieved_at for s in sources)
            self.assertFalse(values_as_of(snapshot, at("2017-01-01T00:00:00"))["observed_by_as_of"])
            self.assertFalse(values_as_of(snapshot, retrieved - timedelta(microseconds=1))["observed_by_as_of"])
            self.assertTrue(values_as_of(snapshot, retrieved)["observed_by_as_of"])


class RevisionTests(RealExtract):
    def test_apple_amended_annual_report(self):
        self.assert_revision("AAPL", "2008-09-28", "2009-09-26", "2010-01-26T05:00:00",
                             "5704000000", "8235000000", "0001193125-10-012091")
        self.assert_revision("AAPL", None, "2008-09-27", "2010-01-26T05:00:00",
                             "39572000000", "36171000000", "0001193125-10-012091")

    def test_apple_quarter_restated_a_year_later(self):
        self.assert_revision("AAPL", "2009-03-29", "2009-06-27", "2010-07-22T04:00:00",
                             "1229000000", "1828000000", "0001193125-10-162840")

    def test_microsoft_restated_year_and_balance_sheet(self):
        self.assert_revision("MSFT", "2016-07-01", "2017-06-30", "2018-08-04T04:00:00",
                             "21204000000", "25489000000", "0001564590-18-019062")
        self.assert_revision("MSFT", None, "2017-06-30", "2017-10-27T04:00:00",
                             "241086000000", "250312000000", "0001564590-17-020171")

    def test_later_proxy_statement_becomes_the_selected_source(self):
        """Documents current policy: the newest filing wins, whatever its form."""
        value = self.latest("MSFT", "2021-07-01", "2022-06-30")
        self.assertEqual((value["form"], value["value"], value["revised"]), ("DEF 14A", "72738000000", False))


class PeriodTests(RealExtract):
    def assert_period(self, ticker, start, end, value, length, days, starts):
        found = self.latest(ticker, start, end)
        self.assertEqual((found["value"], found["period_length"], found["period_days"], found["starts_fiscal_year"]),
                         (value, length, days, starts))

    def test_apple_quarters_year_to_date_and_annual(self):
        for expected in (("2025-09-28", "2026-03-28", "six_months", 182, True),
                         ("2025-12-28", "2026-03-28", "quarter", 91, False),
                         ("2025-09-28", "2026-06-27", "nine_months", 273, True),
                         ("2026-03-29", "2026-06-27", "quarter", 91, False),
                         ("2025-09-28", "2025-12-27", "quarter", 91, True),
                         ("2025-09-28", "2026-09-26", "annual", 364, True)):
            found = self.latest("AAPL", *expected[:2])
            self.assertEqual((found["period_length"], found["period_days"], found["starts_fiscal_year"]), expected[2:])
        self.assert_period("AAPL", "2025-09-28", "2026-06-27", "101464000000", "nine_months", 273, True)
        self.assert_period("AAPL", "2026-03-29", "2026-06-27", "29789000000", "quarter", 91, False)

    def test_apple_53_week_year(self):
        long_year = self.latest("AAPL", "2022-09-25", "2023-09-30")
        long_quarter = self.latest("AAPL", "2022-09-25", "2022-12-31")
        self.assertEqual((long_year["period_length"], long_year["period_days"]), ("annual", 371))
        self.assertEqual((long_quarter["period_length"], long_quarter["period_days"],
                          long_quarter["starts_fiscal_year"]), ("quarter", 98, True))

    def test_microsoft_quarter_and_year_to_date(self):
        self.assert_period("MSFT", "2016-07-01", "2016-12-31", "11934000000", "six_months", 184, True)
        self.assert_period("MSFT", "2016-10-01", "2016-12-31", "6267000000", "quarter", 92, False)
        self.assert_period("MSFT", "2026-07-01", "2026-09-30", "36629000000", "quarter", 92, True)

    def test_fiscal_labels_do_not_identify_the_period(self):
        values = self.data["MSFT"][2]["values"]
        fourth_quarter = [v for v in values if v["period_start"] == "2017-04-01"
                          and v["document_id"] == "0001564590-17-014900"][0]
        self.assertEqual(fourth_quarter["filing_fiscal_period"], "FY")
        self.assertEqual(self.latest("MSFT", "2017-04-01", "2017-06-30")["period_length"], "quarter")
        # The FY2027 first-quarter report repeats a balance from the FY2026 year end.
        comparative = [v for v in values if v["period_end"] == "2026-06-30" and v["concept"] == "Assets"
                       and v["document_id"] == "0001193125-26-436133"][0]
        self.assertEqual((comparative["filing_fiscal_year"], comparative["filing_fiscal_period"]), (2027, "Q1"))

    def test_fiscal_calendar_uses_only_filings_available_then(self):
        periods = (("2008-09-28", "2009-06-27"), ("2009-03-29", "2009-06-27"))
        # Only the quarterly report is available: nothing yet shows where the fiscal year starts.
        for period in periods:
            self.assertIsNone(self.pick("AAPL", "2009-07-23T04:00:00", *period)["starts_fiscal_year"])
        # The annual report establishes it from the moment it becomes available.
        self.assertTrue(self.pick("AAPL", "2009-10-28T04:00:00", *periods[0])["starts_fiscal_year"])
        self.assertFalse(self.pick("AAPL", "2009-10-28T04:00:00", *periods[1])["starts_fiscal_year"])


@unittest.skipUnless(all((RETAINED / "raw" / f"{ref['sha256']}.json").is_file()
                         for t in ("aapl", "msft")
                         for ref in json.loads((EXTRACTS / t / "provenance.json").read_text())["full_sources"]),
                     "Full retained SEC responses are not present on this machine")
class ProvenanceTests(RealExtract):
    def test_extract_traces_to_retained_responses(self):
        for ticker, (provenance, sources, snapshot) in self.data.items():
            full = []
            for ref in provenance["full_sources"]:
                body = (RETAINED / "raw" / f"{ref['sha256']}.json").read_bytes()
                self.assertEqual((hashlib.sha256(body).hexdigest(), len(body)), (ref["sha256"], ref["bytes"]))
                full.append(json.loads(body))
            extract = [json.loads(s.body) for s in sources]
            wanted = {tuple(p) for p in provenance["selected_periods"]}
            for concept, content in extract[0]["facts"]["us-gaap"].items():
                # Every row of each selected period, unchanged, so no revision is left out.
                expected = [r for r in full[0]["facts"]["us-gaap"][concept]["units"]["USD"]
                            if (concept, r.get("start"), r["end"]) in wanted]
                self.assertEqual(content["units"]["USD"], expected)
            recent = full[1]["filings"]["recent"]
            columns = list(extract[1]["filings"]["recent"])
            rows = set(zip(*(recent[c] for c in columns)))
            self.assertLessEqual(set(zip(*(extract[1]["filings"]["recent"][c] for c in columns))), rows)
            used = {v["document_id"] for v in snapshot["values"]}
            self.assertEqual(set(extract[1]["filings"]["recent"]["accessionNumber"]),
                             used & set(recent["accessionNumber"]))
            retained = SnapshotStore(RETAINED).load(provenance["full_snapshot_hash"])
            self.assertLessEqual({v["content_hash"] for v in snapshot["values"]},
                                 {v["content_hash"] for v in retained["values"]})


if __name__ == "__main__":
    unittest.main()
