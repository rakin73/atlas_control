# Current state — Atlas Control v0.2

Implemented: actual pinned upstream assessment/order-sizing/SimBroker integration with fictional data; independent demo policy/accounting validation; local exact-preview approvals; expiry and portfolio-version checks; atomic SQLite recording; hash-linked local events; persistent response cache and concurrent monthly-cost reservations.

Financial-source snapshots (`financials.py`, `sec_source.py`, `sec_snapshot.py`): versioned schema with company/security identity, period, units, source URL, accession number, filing/acceptance/availability times, retrieval time and content hashes; raw responses stored apart from normalized values; write-once files; reload re-derives values from raw bytes; as-of queries that exclude later information, keep revisions, and classify each period from its dates (length and fiscal-year start). Source: SEC `companyfacts` + `submissions` APIs. Live retrieval is off by default and needs `--live` plus `ATLAS_SEC_USER_AGENT`. Offline `check` reports all parser incompatibilities in retained live responses. Snapshots are not connected to previews, approvals or the cost ledger.

Demonstration: hypothetical $10,000 book, two invented instruments, fixed signals, assumed 5-basis-point half-spread and $0.005/share fee. These are simulation assumptions, not a broker quote. The approval records the frozen preview; it never sends an order. The snapshot fixture is a separate invented company.

Provider/cache verification uses simulated callbacks, not real Claude/OpenAI output. Upstream calls are not yet routed through the cost ledger. Research API access and actual billing have not been exercised. Local approvals are operator records, not authenticated signatures.

Verification: 109 tests pass on macOS 27.0 arm64 / Python 3.12.5 (2026-11-28): 28 control/integration, 63 snapshot, 18 on extracts of real responses (one is skipped where the full retained responses are absent). Setup and demo succeeded on the same machine. Windows is untested.

Real-data check: Microsoft and Apple `Assets` and `NetIncomeLoss` snapshots (491 and 489 values) retained on 2026-11-29 UTC reconstruct from raw bytes; every value matches its raw row; as-of selection matches an independent calculation at every filing-date boundary. No parser mismatch found. Not compared with the filing documents. Details in `EVALUATION.md`.

Snapshot limitations:
- Real-response evidence covers two large US filers, two concepts, USD only.
- `observed_by_as_of: false` marks historical results reconstructed from a later retrieval. All historical queries on the retained snapshots are reconstructions.
- Only the `recent` block of submissions is read: 351 of 491 (MSFT) and 205 of 489 (AAPL) values have no acceptance time or filing cross-check.
- The newest filing wins whatever its form, so the selected source can be an 8-K or proxy statement (DEF 14A).
- Recent fiscal years report no fourth-quarter net income; it is not derived.
- Period thresholds are checked only on these two companies; unusual calendars show as `other` or unknown.
- Ticker, exchange and names are as reported at retrieval, not point-in-time history.
- Only entity-wide, standard-taxonomy facts are in `companyfacts` (no segment or custom-tag facts).
- Strict rejection may refuse other company histories (for example multi-currency concepts). No unit conversion or tag mapping.
- Same-day filings with different values for one period make an as-of query fail until a later filing supersedes them.
- Each snapshot is compared with its own raw bytes only; changes between retrievals are preserved but not reported.
- Full responses and snapshots live only under ignored `runs/`; hashes do not prove origin and local files can be rewritten.

Financial screen: specified in `docs/FINANCIAL_SCREEN_SPEC.md` (version 0.1, draft for owner review, 2026-11-28). Not implemented. Its worked examples are computed from raw rows and not yet checked against filing documents.

Next task: owner reviews the specification and its open questions; then implement it as a separate offline module with its acceptance and failure tests (gaps listed in spec section 11). Preserve the approval boundary and implement a single metered provider gateway before any paid research. See `NEXT_STEPS.md`.

No live market feed, broker, scheduler, deployed service or investment-performance evidence exists in this release. Do not use the full upstream application as if Atlas's controls apply to it.
