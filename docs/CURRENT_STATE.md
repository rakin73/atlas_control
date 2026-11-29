# Current state — Atlas Control v0.2

Implemented: actual pinned upstream assessment/order-sizing/SimBroker integration with fictional data; independent demo policy/accounting validation; local exact-preview approvals; expiry and portfolio-version checks; atomic SQLite recording; hash-linked local events; persistent response cache and concurrent monthly-cost reservations.

Financial-source snapshots (`financials.py`, `sec_source.py`, `sec_snapshot.py`): versioned schema with company/security identity, period, units, source URL, accession number, filing/acceptance/availability times, retrieval time and content hashes; raw responses stored apart from normalized values; write-once files; reload re-derives values from raw bytes; as-of queries that exclude later information, keep revisions, and classify each period from its dates (length and fiscal-year start). Source: SEC `companyfacts` + `submissions` APIs. Live retrieval is off by default and needs `--live` plus `ATLAS_SEC_USER_AGENT`. Offline `check` reports all parser incompatibilities in retained live responses. Snapshots are not connected to previews, approvals or the cost ledger.

Demonstration: hypothetical $10,000 book, two invented instruments, fixed signals, assumed 5-basis-point half-spread and $0.005/share fee. These are simulation assumptions, not a broker quote. The approval records the frozen preview; it never sends an order. The snapshot fixture is a separate invented company.

Provider/cache verification uses simulated callbacks, not real Claude/OpenAI output. `research_gateway.py` now wraps the ledger with immutable bounded fixture requests, complete versioned cache identity, usage/cost receipts, known-cost rejection and uncertain-reservation handling; the synthetic demo uses it. Upstream paid calls are not routed through it. Research API access and actual billing have not been exercised. Local approvals are operator records, not authenticated signatures. See [the gateway contract](RESEARCH_GATEWAY.md).

Original screen verification: 162 tests passed on macOS 27.0 arm64 / Python 3.12.5 (2026-11-28): 28 control/integration, 63 snapshot, 18 on real-response extracts, 53 screen. Two compare against the full retained responses and are skipped where those are absent. Setup and demo succeeded on the same machine. Windows is untested.

The combined suite also includes three PR-route tests: 165 tests total. At pinned commit `04908ee`, GitHub CI passed 163 and skipped two retained-response checks; the local owner report records all 165 passing with retained responses. The integration PR must pass fresh CI after merging current QA.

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

Financial screen (`screen.py`, `screen_report.py`; spec 0.2 in `docs/FINANCIAL_SCREEN_SPEC.md`): offline, deterministic, Apple and Microsoft only. Annual NetIncomeLoss, asset growth and NetIncomeLoss / average Assets from 10-K and 10-K/A rows, eligibility applied before revision choice; unavailable results carry reasons; ratios require one filing reporting all inputs. At cutoff 2026-11-29T04:30Z ratios exist for 17 of 20 Apple and 14 of 19 Microsoft years. Separate from previews, approvals and the cost ledger. Reports in `examples/screen/` are provisional.

Commands:

```bash
.venv/bin/python -m unittest discover -s tests -v
.venv/bin/python screen_report.py --snapshot SNAPSHOT_HASH --as-of 2026-11-29T04:30:00+00:00 --format markdown
```

Screen gaps:
- Human filing verification remains pending. The separate AI-assisted review checked selected filing figures and arithmetic but does not satisfy the human acceptance criterion.
- A same-disk recovery backup passed local manifest, snapshot reload and report checks per the owner-side report. Owner confirmation of backup location and retention remains pending; see `docs/FINANCIAL_SCREEN_ACCEPTANCE.md` and `docs/BACKUP.md`.
- NetIncomeLoss / average Assets mixes parent income with consolidated assets where noncontrolling interests are material; universe expansion is deferred.
- No older consistent alternative for inconsistent inputs, and no acceptance-time tie-break (owner decisions).
- Every historical period is flagged stale by the 15-month heuristic; use the company-level latest-period warning for freshness.

Research dashboard (`ui/`, React + TypeScript + Vite; issue #14, 2026-11-29): a locally runnable and publicly hosted read-only viewer for screen spec 0.2 JSON. It shows the committed Microsoft and Apple example reports, opens other reports through a file picker after structural validation, and traces each result to its inputs, accessions, anchors, hashes and URLs. It recalculates no financial value, cannot verify an imported file's values or origin, stores and uploads nothing, and has no AI assessment, approvals, trading or live retrieval. Setup, limits and Node 24 requirement: `ui/README.md`.

UI verification (macOS arm64, Node 24.22.3): type check, 89 frontend tests and production build pass; 14 deliberately planted defects were each caught. Dev and production builds were exercised in Chrome 158 at 1280, 390 and 320 px, light and (except 320 px) dark, with no horizontal overflow, axe violations, console errors or requests beyond localhost. Keyboard focus order and movement between results and evidence were checked in that browser run. Screen readers, physical phones, Safari, Firefox and Windows are untested. The Python suite ran 167 tests including two new UI-fixture contract tests: 165 passed and 2 retained-response checks were skipped because that worktree has no full responses.

Owner integration decision (2026-11-29): integrate the complete screen through PR #1 into QA after required checks, while preserving PROVISIONAL output and outstanding acceptance items. This is not authorization for Prod promotion, paid calls, or trading.

Subsequent owner release instruction: review completed work, merge through QA and promote to Prod after the required checks. That release instruction supersedes the earlier QA-only integration scope; research acceptance, paid calls and trading remain separate. The dashboard has since been published using Workers static assets; see [the actual deployment record](WORKERS_DEPLOYMENT.md). The earlier Pages guide describes an unused alternative.

Independent UI review (2026-11-29, Linux, Node 24.22.3): tightened import validation to require beginning assets on the day before the annual period and an inclusive day count matching the dates within 350–380 days. Three regression cases reproduced the gaps before the fix. Type checking, all 92 frontend tests and the production build pass. The Python suite passes with 165 passed and 2 retained-response tests skipped (167 total). The earlier macOS screenshots were inspected; a fresh browser run here was unavailable because the Chromium download returned HTTP 403. These checks do not verify the deployment or replace human filing acceptance.

Planned, not built: AI analyst and critic assessments, and anything in the UI beyond reading reports.

Next task: complete the human E1–E8 filing review (spec section 10, item 2), record reviewer, date and findings in `EVALUATION.md`, and confirm backup retention. The metered provider gateway may be developed with simulated callbacks while those acceptance tasks are pending. Preserve the approval boundary and implement a single metered provider gateway before any paid research. See `NEXT_STEPS.md`.

No live market feed, broker, scheduler, deployed Python/AI backend or investment-performance evidence exists in this release. The public website serves only static React assets. Do not use the full upstream application as if Atlas controls apply to it.

Independent AI-assisted review (2026-11-28): see [FINANCIAL_SCREEN_REVIEW.md](FINANCIAL_SCREEN_REVIEW.md). Linux run discovered 162 tests: 160 passed and 2 skipped because full retained responses were absent. Selected worked-example figures were cross-checked against SEC filing documents and available ratios independently recalculated. This does not fulfill the specification's human acceptance check or confirm the owner's backup. Reports remain provisional. The backup restore example now refuses an existing destination before copying.

Gateway verification (2026-11-29, Linux/Python 3.12): 186 Python tests run, 184 passed and 2 full retained-response checks skipped. The synthetic demo completed with four verified paper-journal events, one fixture call, a persistent cache hit and a SIMULATED usage receipt. No vendor call or external payment occurred. First hosted release: owner log version `7baa4910-67de-4488-b0e6-27c534af56e0`; independent live smoke checks verified company selection and evidence navigation. Those checks are separate from the earlier browser-download failure and do not replace full deployed-site or financial acceptance.
