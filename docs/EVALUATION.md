# Atlas v0.2 integration decision and evidence

Prepared November 28, 2026. This document records an engineering evaluation, not investment advice or a performance endorsement.

## Decision

Use `virattt/ai-hedge-fund` as the leading foundation, integrated through a narrow version-pinned bridge. Keep the Atlas owner-approval requirements independent of upstream UI decisions. Do not combine multiple fund/research engines until a measured requirement justifies another dependency.

Evaluated repository: https://github.com/virattt/ai-hedge-fund  
Exact commit: `5c553b5222044f6a5527bd377b4104c50ee0ad28`  
Package version declared there: `2.7.2`  
License declared there: MIT. The repository and its source remain separate from this deliverable.

## What was inspected

Core assessment and execution stages; portfolio construction; risk limits; simulated broker and cost model; persistent paper book/ledger; background paper runner; terminal confirmation screen; prompt cache and model provider interfaces; relevant upstream tests; project manifest and documentation.

The pinned source has meaningful portfolio infrastructure beyond Atlas v0.1. In particular, it separates an assessment from execution, sizes orders deterministically, applies portfolio constraints in code, and keeps paper state. Some narrative documentation may lag source behavior. Evaluate the pinned source rather than assuming every roadmap checkbox is current.

## Fit gaps addressed by this release

1. The terminal confirmation screen is a user-interface step. Paper tick/background runner paths can advance the upstream simulation without that screen. This is not a claim that upstream intended to implement authenticated owner approvals. Atlas needs its own exact-proposal record at the point of committing paper state.
2. Upstream `execute_decision` may refresh an assessment when the execution cutoff differs from the original assessment. A later real-time integration must not silently treat an old approval as approval of changed targets. Atlas v0.2 avoids this issue only by recording an entire frozen synthetic preview. It does not provide forward trading with quote refresh.
3. Prompt caching helps avoid repeated inference, but alone is not a total operating budget. Atlas adds a reusable persistent reservation/cost-accounting component. It is not yet the sole gateway for upstream model or data calls.
4. The in-memory SimBroker permits negative cash in some scenarios. Atlas's synthetic policy independently rejects negative cash, shorts, inconsistent accounting and post-cost position/exposure violations.

## Validation performed

### Upstream subset

**108 selected upstream tests passed**, with socket connections blocked and API-key environment variables removed for that process. Selected suites:

- `hedge_fund/risk/test_limits.py`
- `hedge_fund/risk/test_exposures.py`
- `hedge_fund/brokers/test_paper.py`
- `hedge_fund/paper/test_ledger.py`
- `hedge_fund/paper/test_tick.py`
- `hedge_fund/backtesting/test_fund.py`
- `hedge_fund/pipeline/test_timing.py`

These were selected offline behavior tests, not the full repository test suite, a security audit, a broker evaluation or an investment backtest with real capital. They ran in a Python 3.12/Linux evaluation environment with installed dependencies.

### Atlas integration

**28 Atlas tests passed**, including the actual pinned upstream bridge. The complete Atlas setup and demo also passed in an isolated Python 3.12 environment using the delivered dependency list.

Atlas's tests exercise the actual pinned upstream code with fictional input data and fixed analyst signals. They cover the path from assessment and order preview to independent accounting validation, recorded approval, and persistent book state. Other tests exercise expiry, modified payloads, stale book versions, rejection, duplicate/concurrent recording, altered history, repeated-request caching, concurrent requests, budget admission, uncertain failures, cache identity, and overruns.

An isolated Python environment is used to check the delivered installation recipe. The demo proves that an unapproved record is blocked; an explicitly simulated operator then approves and records the exact preview. It also demonstrates one fixed-response worker invocation followed by a cache hit. It performs zero real model calls and no paid data calls.

The assumed fictional initial capital is $10,000. Two invented instruments are marked at $100 and $200. Under the fixed positive signals and demo target exposure, the preview buys 20 and 10 shares respectively. It uses a 5-basis-point half-spread and $0.005/share commission, giving $5,997.85 cash and $9,997.85 marked value after the hypothetical fills. The $2.15 difference represents assumed trading costs; it is not an investment return result.

### Mac setup and snapshot milestone (2026-11-28)

Environment: macOS 27.0 arm64, Homebrew Python 3.12.5, Git 2.45.1.

First run of `setup_atlas.py`: cloned upstream at the pinned commit, created `.venv`, installed `requirements.txt`, passed 28 of 28 tests and completed the offline demo (4 events verified, 0 real model calls). A duplicated checkout command in the script was removed afterwards; the fresh-download path was not rerun after that edit.

After adding financial-source snapshots: **76 tests passed** (28 earlier, 48 new). New tests use an invented fixture and injected transports, covering missing fields, conflicting units, revisions, future information, storage re-derivation, live-retrieval gating and transport error handling. The demo passed again and the upstream checkout remained clean at the pinned commit. No request was sent to SEC data APIs, so compatibility with real responses is unverified. The SEC documentation pages were read to choose the endpoints and access rules.

A later change added the offline `check` diagnostic, bringing the total to **87 passed** (59 snapshot tests). Its tests use fixture bytes stored as stand-ins for live responses.

The 108-test upstream subset above was not rerun on the Mac.

### Retained real SEC responses (2026-11-28 local, offline)

Inputs, retrieved by the owner and read from `runs/snapshots/` without any new request:

| Company | CIK | Retrieved (UTC) | `companyfacts` SHA-256 | `submissions` SHA-256 | Snapshot | Values |
|---|---|---|---|---|---|---|
| Microsoft | 0000789019 | 2026-11-29 04:16:10 | `8c1903c041f5c27e…` | `562abb0a5e834bd4…` | `d8672f42114703fe…` | 491 |
| Apple | 0000320193 | 2026-11-29 04:16:49 | `f085735b4d08fb11…` | `11b7ed95c9b13eb0…` | `e3046dd175f18510…` | 489 |

Full hashes are in `tests/fixtures/sec_real/*/provenance.json`.

Verified, using throwaway scripts that compare against raw JSON without Atlas's parser unless noted:

- All 6 raw files and 6 retrieval receipts in the store match their hashes (receipts also their sizes). All 3 snapshots, including the invented fixture, re-derive from raw bytes (Atlas's loader). `check` reports both companies compatible, no unrecognized row fields.
- All 980 values map one-to-one to raw rows: value, unit (only `USD` present), start and end dates, accession, form, filed date, `fy`, `fp`, source URL and hash. Identity matches. Instants have no start; durations do; no period ends after its filing date.
- Availability: every value equals the end of its filing date in New York. Where an acceptance time exists it matches `submissions` and precedes availability by at least 2.4 hours whether read as UTC or Eastern.
- Timestamp meaning: read as UTC, 148 of 149 Apple and all 86 Microsoft 10-K/10-Q/8-K entries in `recent` fit the usual 17:30 Eastern filing-date cutoff (from general EDGAR knowledge, not re-verified against SEC documentation). Reading them as Eastern does not fit. Exception: Apple 8-K `0000320193-20-000060` shows 18:55 New York with a same-day filing date; unexplained, and no snapshot value uses it. 20 Apple filings behind 121 values were accepted after hours and dated the next day.
- Revisions: 197 Microsoft and 195 Apple concept-periods; 14 and 8 changed value. At the instant of and one second before every filing-date boundary, selected value, accession, version count and revision flag matched an independent calculation (15,721 and 14,451 selections). No same-day conflicting values. Every historical result carried `observed_by_as_of: false`.
- Examples: Apple FY2009 net income 5,704 to 8,235 (USD millions) via 10-K/A `0001193125-10-012091`; Microsoft FY2017 21,204 to 25,489 via 10-K `0001564590-18-019062`.
- Periods: all durations fall into quarter (90–98 days), six months (182–189), nine months (273–280) or annual (364–371). Every six- and nine-month period starts a fiscal year. SEC `frame` annotations, where present, agree on quarter versus annual. In 27 Microsoft and 26 Apple cases where one filing's contiguous quarters span a longer period, they sum to it exactly.
- `fp`/`fy` do not identify the period: 100 Microsoft and 96 Apple quarter-length rows are labeled `FY`; `fy` differs from the period's end year (calendar) in 380 and 308 values, partly because fiscal and calendar years differ. 8-K and DEF 14A rows can have neither label.

Change made: `values_as_of` now adds `period_length`, `period_days` and `starts_fiscal_year`, derived from dates and only from filings available at the query time. Stored snapshots and hashes are unchanged. No normalization or validation rule changed.

Tests: **109 passed**. The 18 real-extract tests use rows copied unchanged from the responses above (about 40 KB, loaded as fixtures, never as live). One provenance test checks them against the full responses and is skipped when those are absent; the skip path was exercised. While writing tests, two initial expectations failed because the expectations were wrong (a fiscal start asserted before any annual report was available, and a 349-day period asserted as annual); the tests were corrected.

Not verified: values against the filing documents or financial statements; whether SEC served these values on historical dates; other companies, concepts, units or filer types; the older paged `submissions` files; live retrieval run by the assistant.

### Offline financial screen (2026-11-28)

Implemented spec `atlas-screen-spec-0.2` in `screen.py` and `screen_report.py`. No change to `financials.py`, `control.py`, `policy.py`, `upstream.py`, `atlas_control.py`, `sec_source.py` or `sec_snapshot.py` (hashes compared before and after), nor to the retained store.

**162 tests passed** (109 earlier, 53 new). Real-response extracts were extended with every annual-length net-income row and the boundary balances (rows unchanged, provenance recorded).

Checks:

- Worked examples E1–E8 reproduce.
- A separate calculation from raw extract rows (integer and fraction arithmetic) agrees on values, availability and anchors at the instant of and one second before every annual-filing boundary.
- Extracts and the pinned full snapshots gave identical screen results, flags and inputs at every filing boundary (140 Apple, 146 Microsoft instants; one-off script).
- Removing all later rows leaves historical results unchanged at five cutoffs per company.
- The pinned snapshots reproduce `examples/screen/*.json` byte for byte (test skipped without them).
- Eleven deliberate defects (selection order, form matching, anchor, tie-break, cutoff, denominator, date alignment, staleness, rounding, overlap, coverage warning) each made tests fail, with a passing baseline before and after. A first attempt was invalid because cached bytecode contaminated its baseline; it was rerun with caching disabled.
- Backup, verification and restore were rehearsed into a temporary folder; a modified copy was detected. No lasting backup was made.

Not verified: any figure against the filing documents; any company beyond these two.

## Important remaining limitations

- Financial-source ingestion is checked on retained responses for only two companies and two concepts. No source-entailment verification, real agent comparison or demonstrated investment edge.
- No paid research adapters attached to the cost ledger; real token usage and invoices are unverified.
- No live market feed, forward-paper clock, venue connectivity or real-money order path.
- Operator labels are records, not authenticated identities. Anyone controlling this local application/database can alter it or invoke approval commands. There is no production authorization service.
- Hash-linked local history detects some edits but is not a tamper-proof or externally anchored audit store; a local administrator can rewrite/truncate/rebuild it.
- SQLite transactions protect local recording, not an external broker. Live integration requires broker-specific idempotency and reconciliation.
- A private `_shares` restoration shim is used because the pinned SimBroker lacks a public initial-holdings constructor. The exact-source check and integration tests guard this assumption; upgrading upstream requires explicit review.
- Tracked source changes and commit drift are blocked. This is a compatibility check, not verification that every possible untracked file or installed dependency is trustworthy.
- No claim is made that more agents improve decisions or that a cache mechanism reduces any particular bill by a specified percentage.

## Next engineering gate

Human verification of the deterministic financial-screen baseline against filings should precede live multi-agent evaluation. Before any paid research, every billing path must pass through a bounded gateway with provider usage records and reconciliation. Before any real broker, authenticated owner approvals must bind the exact executable proposal, and the integration must handle changed quotes, stale evidence, partial fills and uncertain submission outcomes.

Independent AI-assisted review (2026-11-28): see [FINANCIAL_SCREEN_REVIEW.md](FINANCIAL_SCREEN_REVIEW.md). Linux run discovered 162 tests: 160 passed and 2 skipped because full retained responses were absent. Selected worked-example figures were cross-checked against SEC filing documents and available ratios independently recalculated. This does not fulfill the specification's human acceptance check or confirm the owner's backup. Reports remain provisional. The backup restore example now refuses an existing destination before copying.

## Owner authorization for QA integration — 2026-11-29

The owner requested merging the needed financial-screen implementation through PR #1. Integrate after current-QA synchronization and required CI, while retaining PROVISIONAL reports. The human filing worksheet and backup-retention confirmation remain open. This is development integration, not a completed human verification, investment-performance result, or authorization for paid research, trading or promotion to Prod. The reported same-disk recovery copy passed its manifest check, both pinned snapshot reloads and all four report comparisons; the owner still needs to confirm its location and retention.
