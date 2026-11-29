"""Contract between the screen and the UI: UI test reports must be real screen output.

The two committed examples do not reach every reason and flag, so these reports use an invented
company to produce the rest. Regenerate after a deliberate change to the report format:

    python -m tests.test_ui_fixtures
"""
from pathlib import Path
import unittest

from screen import screen
from screen_report import to_json
from tests.test_screen import Company, accession, at

FIXTURES = Path(__file__).resolve().parent.parent / "ui/src/test/fixtures"


def edge_cases():
    """Every metric reason, period flag and metric flag, plus negative net income."""
    company = Company()
    # 2014: assets exist only in a 10-Q.
    company.file(1, filed="2015-02-15", ni=[("2014-01-01", "2014-12-31", -25)])
    company.file(2, "10-Q", filed="2015-03-01", assets=[("2013-12-31", 400), ("2014-12-31", 500)])
    # 2016, after a gap: two filings on one day disagree about ending assets.
    company.file(3, filed="2017-02-15", ni=[("2016-01-01", "2016-12-31", 50)],
                 assets=[("2015-12-31", 600), ("2016-12-31", 700)])
    company.file(4, filed="2017-02-15", assets=[("2016-12-31", 701)])
    # 360 days, ending on a zero balance.
    company.file(5, filed="2018-02-15", ni=[("2017-01-01", "2017-12-26", 10)], assets=[("2017-12-26", 0)])
    # Two overlapping periods.
    company.file(6, filed="2019-03-15", ni=[("2018-01-01", "2018-12-31", 11), ("2018-02-01", "2019-01-31", 12)])
    # An amendment changes net income only, so the ratio loses its common filing.
    company.file(7, filed="2021-02-15", ni=[("2020-01-01", "2020-12-31", 80)],
                 assets=[("2019-12-31", 900), ("2020-12-31", 1000)])
    company.file(8, "10-K/A", filed="2021-06-01", ni=[("2020-01-01", "2020-12-31", 90)],
                 accepted="2021-06-01T10:00:00.000Z")
    # 53 weeks: revised by a later 10-K, with a still later 10-Q that differs.
    company.file(9, filed="2022-02-15", ni=[("2021-01-01", "2022-01-06", 100)],
                 assets=[("2020-12-31", 1000), ("2022-01-06", 1100)])
    company.file(10, filed="2023-02-15", assets=[("2022-01-06", 1150)])
    company.file(11, "10-Q", filed="2023-05-01", assets=[("2022-01-06", 1190)])
    # No balance at either date.
    company.file(12, filed="2025-02-15", ni=[("2024-01-01", "2024-12-31", 5)])
    return screen([company.snapshot()], at("2027-01-01T00:00:00"))


def no_annual_period():
    """Only a quarter is visible, and the cutoff precedes retrieval."""
    return screen([Company().snapshot()], at("2024-01-01T00:00:00"))


REPORTS = {"edge-cases.json": edge_cases, "no-annual-period.json": no_annual_period}


class UiFixtureTests(unittest.TestCase):
    def test_ui_fixtures_are_current_screen_output(self):
        for name, build in REPORTS.items():
            with self.subTest(name=name):
                self.assertEqual((FIXTURES / name).read_text(), to_json(build()))

    def test_edge_cases_cover_every_reason_and_flag(self):
        company = edge_cases()["companies"][0]
        periods = company["periods"]
        metrics = [m for p in periods for m in p["metrics"]]
        self.assertEqual({r["code"] for m in metrics for r in m["reasons"]}, {
            "OVERLAPPING_PERIODS", "NO_VISIBLE_VALUE", "INELIGIBLE_SOURCES_ONLY", "AMBIGUOUS_REVISION",
            "NON_POSITIVE_ASSETS", "INCONSISTENT_VINTAGE"})
        self.assertEqual({f for p in periods for f in p["flags"]}, {
            "STALE_PERIOD", "FIFTY_THREE_WEEK_YEAR", "NONSTANDARD_YEAR_LENGTH", "PERIOD_GAP"})
        self.assertEqual({f for m in metrics for f in m["flags"]}, {
            "REVISED", "AMENDMENT_SOURCE", "NO_ACCEPTANCE_TIME", "INELIGIBLE_VALUE_DIFFERS",
            "MIXED_SOURCE_FILINGS"})


if __name__ == "__main__":
    FIXTURES.mkdir(parents=True, exist_ok=True)
    for name, build in REPORTS.items():
        (FIXTURES / name).write_text(to_json(build()))
        print("wrote", FIXTURES / name)
