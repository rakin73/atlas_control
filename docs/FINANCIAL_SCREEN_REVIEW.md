# Financial screen: independent review

Reviewed 2026-11-28 America/New_York by OpenAI Codex (AI-assisted review, not human sign-off).
Base: `db46b38c6951ec28b76150153908f60662c49df2`, branch `financial-screen`.

## Decision

No blocking calculation or selection defect found in the reviewed screen implementation. Keep reports PROVISIONAL. Acceptance item 2 in FINANCIAL_SCREEN_SPEC.md explicitly requires a person; this review does not fulfill it. The retained full responses and the owner's backup are unavailable in this review environment.

## Tests independently run

On Linux / Python 3.11, with the existing clean upstream checkout pinned at `5c553b5222044f6a5527bd377b4104c50ee0ad28` and existing evaluation virtual environment:

```bash
ATLAS_UPSTREAM_PATH=/workspace/scratch/5a07ee5e58e0/upstream_ai_hedge_fund ../.atlas-eval-venv/bin/python -m unittest discover -s tests
```

162 tests discovered: 160 passed, 2 skipped, no failures. The skipped checks require the full retained SEC responses. An initial run without the upstream path produced two integration setup errors; supplying the existing pinned checkout resolved them. No paid model or broker calls were made.

Reviewed screen.py, screen_report.py, relevant financials.py selection/availability behavior, screen tests, committed examples, specification and backup procedure. Confirmed eligibility precedes revision selection, ratios require a common filing anchor, exact balance-date alignment, Decimal arithmetic, and no connection from screen results to trade approvals.

## Filing-document cross-check

Opened SEC filing documents independently of the retained companyfacts extracts. Amounts below are USD millions. Compared selected reported inputs with the specification and recalculated available ratios with Python Fraction/integer half-even rounding, independently of screen.py. All eight available ratio pairs matched the ten-decimal expected values.

| Example | NI | Ending assets | Beginning assets | Document check |
|---|---:|---:|---:|---|
| E1 | 132175 | 404548 | 359241 | Apple 2026 income statement and balance sheet |
| E2 | 133749 | 758376 | 619003 | Microsoft 2026 income statement and balance sheet |
| E3 | 96995 | 352583 | 352755 | Apple 2025 income comparative, 2024 balance comparative, 2023 balance sheet; 2023 filing also confirms common anchor NI |
| E4a | 5704 | 53851 | 39572 | Apple original 2009 filing |
| E4b | 8235 | 47501 | 36171 | Apple 2009 amendment; income and balance sheet agree |
| E5 | 16798 | 193694 | 174472 | Microsoft 2016 filing |
| E6a | 12193 | 176223 | 172384 | Microsoft 2015 filing |
| E6b | 12193 | 174472 | 172384 | Selected values confirmed across 2017, 2016 and 2015 filings; no ratio endorsed from mixed inputs |
| E7 | 6119 | 36171 | absent in snapshot | Selected 2008 figures confirmed in Apple 2010 filing; missing input remains unavailable |
| E8 | 72738 | 364840 | 333779 | Microsoft 2024 income comparative, 2023 balance comparative, 2022 anchor |

Important coverage finding: Apple's 2010 filing selected-financial-data table also reports 2007 total assets of 24878. Thus E7's missing beginning balance means absent from the normalized companyfacts snapshot, not absent from all original filing disclosures. Do not fill it from another source without a separate, provenance-preserving ingestion design. The screen is correct to leave it unavailable under its current input contract.

This check does not independently establish completeness of all companyfacts versions, historical SEC availability, or absence of other relevant restatements. No assertion of investment performance follows.

## Primary documents

- E1: https://www.sec.gov/Archives/edgar/data/320193/000032019326000026/aapl-20260926.htm (Consolidated Statements of Operations and Balance Sheets)
- E2: https://www.sec.gov/Archives/edgar/data/789019/000119312526323660/msft-20260630.htm (Income Statements and Balance Sheets)
- E3 selected NI: https://www.sec.gov/Archives/edgar/data/320193/000032019325000079/aapl-20250927.htm
- E3 selected end assets: https://www.sec.gov/Archives/edgar/data/320193/000032019324000123/aapl-20240928.htm
- E3 beginning assets and anchor: https://www.sec.gov/Archives/edgar/data/320193/000032019323000106/aapl-20230930.htm
- E4a: https://www.sec.gov/Archives/edgar/data/320193/000119312509214859/d10k.htm
- E4b: https://www.sec.gov/Archives/edgar/data/320193/000119312510012091/d10ka.htm
- E5 and E6b selected end assets: https://www.sec.gov/Archives/edgar/data/789019/000119312516662209/d187868d10k.htm
- E6a and E6b selected beginning assets: https://www.sec.gov/Archives/edgar/data/789019/000119312515272806/d918813d10k.htm
- E6b selected NI: https://www.sec.gov/Archives/edgar/data/789019/000156459017014900/msft-10k_20170630.htm
- E7: https://www.sec.gov/Archives/edgar/data/320193/000119312510238044/d10k.htm (Selected Financial Data and income statement)
- E8 selected NI: https://www.sec.gov/Archives/edgar/data/789019/000095017024087843/msft-20240630.htm
- E8 selected ending assets: https://www.sec.gov/Archives/edgar/data/789019/000095017023035122/msft-20230630.htm
- E8 beginning assets and anchor: https://www.sec.gov/Archives/edgar/data/789019/000156459022026876/msft-10k_20220630.htm

## Fix and follow-ups

Fixed BACKUP.md restore example: previously the destination-existence test guarded only mkdir; the next cp command could still overwrite an existing destination. The entire copy/verification sequence is now inside the absent-destination branch. Verified both the existing-directory refusal and fresh-directory copy/checksum paths with temporary synthetic files; no user backup was touched.

Nonblocking: Markdown aggregates metric flags into one period column and omits some JSON provenance fields. Use JSON for complete audit details; a future renderer improvement should preserve per-metric associations and input start dates.

Before final acceptance: a person must record the filing check required by the specification, and the owner must confirm a verified backup of the pinned full responses. Do not mark either complete based on this review. Universe expansion, AI interpretation and trading integration remain deferred.
