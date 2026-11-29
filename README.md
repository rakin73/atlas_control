# Atlas Control v0.2

An approval-controlled, synthetic paper demonstration integrated with a fixed version of `virattt/ai-hedge-fund`. It demonstrates exact-preview review, portfolio-version checks, atomic recording, local history verification, and reusable research caching/cost reservations.

**This release has no live market feed, real AI inference, brokerage connection, or performance claim.** Optional SEC filing retrieval is described below and is off by default. Its two invented instruments and prices make failures reproducible. The simulated operator used by the one-command demonstration is visibly labeled. Manual commands require a separate approval.

**See the research reports in your browser:** [Atlas Research Desk setup and start commands](ui/README.md). A local, read-only React app showing the Microsoft and Apple screen reports and the evidence behind each figure. It needs Node 24.

**Working on this repository?** Start with the [VS Code and GitHub workflow guide](docs/REPOSITORY_GUIDE.md).

**Published dashboard:** <https://atlascontrol.rakin73.workers.dev/>. Current hosting settings are in [the Workers deployment record](docs/WORKERS_DEPLOYMENT.md). The Python engine stays local.

**Next engineering baseline:** [the simulated research gateway](docs/RESEARCH_GATEWAY.md) bounds fixture requests and records usage/cost receipts over the existing journal. The offline demo uses it; no real AI provider is connected.

## What's new

- Reuses actual upstream assessment, portfolio construction, order sizing, risk limits, spread/commission modeling, and the in-memory simulated broker.
- Records the owner's approval against the hash of an entire frozen preview, including the source revision, policy version, book state, orders and hypothetical fills.
- Rechecks accounting and fixed demo risk limits before approval and recording.
- Refuses expired, modified, rejected, duplicate or stale-book approvals.
- Atomically updates the paper book, proposal status and event journal in SQLite. No external order is sent during this transaction.
- Provides a persistent research-response cache, version-sensitive identity, concurrent reservation checks and uncertain-cost handling. This component is tested with simulated providers; upstream paid calls have not been routed through it.

## Quick setup on your computer

Use a new folder for this release; retain v0.1 separately. Requires Git, Python 3.11 or newer, internet for installation and package downloads. Development verification used Python 3.12 on Linux. Setup, the tests then present (28) and the demo also succeeded on 2026-11-28 on macOS 27.0 (Apple silicon, Homebrew Python 3.12.5, Git 2.45.1). Windows instructions are provided but have not been executed.

Open a terminal in the extracted `atlas_control` folder.

Mac/Linux:

```bash
python3 setup_atlas.py
```

Windows PowerShell:

```powershell
py setup_atlas.py
```

The setup script downloads upstream into `vendor/ai-hedge-fund`, checks out the evaluated commit, creates `.venv`, installs the minimal dependencies, runs Atlas tests and produces an offline demo. It does not install or launch the upstream fund app, configure credentials, or use model credits.

The source is intentionally fetched separately. Atlas does not redistribute the upstream repository in this package. Upstream uses the MIT license; consult its exact license and notices before redistribution.

For an existing matching checkout:

```bash
python3 setup_atlas.py --upstream /absolute/path/to/ai-hedge-fund
```

That checkout must have the exact evaluated commit and no modified tracked files. The script refuses to reset someone else's work. Set `ATLAS_UPSTREAM_PATH` to that path for subsequent commands. For the default `vendor/` setup, no environment variable is needed.

## Manual approval walkthrough

After setup, use `.venv/bin/python` on Mac/Linux or `.venv\Scripts\python.exe` on Windows in place of `python` below. Run commands from this project folder. No shell activation is required.

```bash
python atlas_control.py init
python atlas_control.py preview-demo
```

Inspect the displayed hypothetical orders, fees, balances, expiry and digest. Copy the returned `id` and complete `hash`. These are identifiers, not secrets.

```bash
python atlas_control.py show PROPOSAL_ID
python atlas_control.py approve PROPOSAL_ID --hash FULL_HASH --actor Rakin
python atlas_control.py commit-paper PROPOSAL_ID --hash FULL_HASH
python atlas_control.py status
python atlas_control.py verify
```

Alternatively reject it:

```bash
python atlas_control.py reject PROPOSAL_ID
```

`commit-paper` records the **exact frozen synthetic result** already shown. It does not fetch fresh quotes or call a broker. Approvals expire after 15 minutes. Another recorded proposal changes the book version and invalidates older previews. A duplicate recording is blocked. To use a separate paper book, put `--db path/to/book.sqlite3` before the command.

For the automated demonstration:

```bash
python atlas_control.py demo
```

This creates a new uniquely named demo database and summary under `runs/`, explicitly uses `SIMULATED_DEMO_OPERATOR`, and shows one fixture worker call followed by a cache hit. Real model calls and actual API expense are zero. A cache hit demonstrates the mechanism, not a measured saving on a real Claude or OpenAI bill.

## Financial-source snapshots

Snapshots record company and security identity, reporting period, units, source URL, SEC accession number, filing and availability times, retrieval time and content hashes. Raw responses are stored separately from normalized values, under `runs/snapshots/` by default. The offline fixture is an invented company, not SEC data.

```bash
python sec_snapshot.py fixture
python sec_snapshot.py show SNAPSHOT_HASH --as-of 2024-06-01T00:00:00+00:00
```

`show` re-derives the snapshot from the raw bytes before printing it. `--as-of` hides values not yet available at that time and picks the latest available revision of each period.

Each as-of value also carries `period_length` (`instant`, `quarter`, `six_months`, `nine_months`, `annual` or `other`), `period_days`, and `starts_fiscal_year`. A six- or nine-month value with `starts_fiscal_year: true` is year-to-date; `null` means the available annual reports cannot say. These come from the dates. Do not use `filing_fiscal_period` (`fp`) to identify a period: it labels the filing, so quarters and prior-year comparatives often carry `FY` or another period's label.

A value counts as available at the end of its SEC filing date in New York, or at the reported acceptance time if that is later. This is deliberately late. When `observed_by_as_of` is false, the result is reconstructed from a later retrieval and is not proof of what SEC served on that date.

Normalization fails closed: a missing field or requested concept, any unit other than the expected one, one filing with conflicting entries, or dates inconsistent with filing or retrieval rejects the whole snapshot. Raw responses are kept for diagnosis.

### Optional live SEC retrieval

Disabled by default. The source is the SEC's `companyfacts` and `submissions` APIs on `data.sec.gov` ([API documentation](https://www.sec.gov/search-filings/edgar-application-programming-interfaces), [access rules](https://www.sec.gov/search-filings/edgar-search-assistance/accessing-edgar-data)). No API key is needed. Set `ATLAS_SEC_USER_AGENT` to your own name or organization followed by your contact email, then pass `--live`:

```bash
python sec_snapshot.py fetch --live --cik CIK --ticker TICKER --concept us-gaap:Assets:USD:instant
```

Atlas supplies no default contact and does not read `.env` files. The client spaces its own two requests at least 0.2 seconds apart and does not retry; it does not coordinate a rate limit across processes.

`fetch` keeps both responses even when it rejects them. To list every incompatibility without another request:

```bash
python sec_snapshot.py check --cik CIK --ticker TICKER --concept us-gaap:Assets:USD:instant
```

`check` is offline and reads the most recently retrieved live response of each kind for that CIK. For each concept it reports the units found, rows accepted, grouped rejection reasons with the first affected row, fields the parser does not recognize, and how many accepted rows appear in the recent-filings list. It creates no snapshot and relaxes no rule. It exits 0 when the parser accepts the input and 3 when it does not. Later checks are skipped when one they depend on fails, so fixing one problem can reveal another.

## Financial screen

An offline research baseline over stored snapshots for Apple and Microsoft: annual `NetIncomeLoss`, asset growth, and `NetIncomeLoss` / average `Assets`. It is not investment advice and not a shareholder-return measure. **Reports are provisional until checked against the original filings.** Rules: [specification](docs/FINANCIAL_SCREEN_SPEC.md). Examples: [Apple](examples/screen/aapl.md), [Microsoft](examples/screen/msft.md).

```bash
python screen_report.py \
  --snapshot e3046dd175f1851077c2f47cd7ed6b9d5ba890f8ebca057500c87e4496762cba \
  --snapshot d8672f42114703fef5ca444c027c95fa6506ee568f5a893fc822909ebbe81465 \
  --as-of 2026-11-29T04:30:00+00:00 --format markdown
```

To browse a report with its evidence, use the [research dashboard](ui/README.md#open-your-own-report).

Use `--format json` (default) for the full record, `--stale-months` to change the 15-month staleness heuristic, and `--store` for another snapshot folder. The pinned snapshots are not in Git; without them, tests use compact extracts and the committed example reports. See [backup and restore](docs/BACKUP.md).

## Verification

```bash
python -m unittest discover -s tests -v
```

See `docs/EVALUATION.md` for the source revision, tested scope, decision, and remaining limitations. `docs/CURRENT_STATE.md` is the short handoff. `CLAUDE.md` gives coding assistants concise project context without automatically loading a full vision document. No Claude skill has been installed by this package.

## Boundaries

Local operator labels are not authenticated identities or digital signatures. A process with write access to the database can bypass or rewrite local controls; hash-linked events can detect simple modification but are not an independently anchored audit trail. Restrict access and do not treat this as a production authorization system.

The wrapper gates its own synthetic paper workflow only. Running upstream directly remains outside these controls. Do not attach broker credentials to this environment. A future service must enforce approvals at every execution entry point.

Research reservations limit admission of new requests. A provider can bill more than an estimate, and a failed or timed-out request can still cost money. Overruns are recorded; uncertain requests retain their reservation and block automatic retries. Provider account spending controls and reconciliation are still required before paid integration. Costs are accounted in integer USD cents, so tiny calls would need a documented rounding policy.

The callback passed to the research ledger is trusted application code, not arbitrary model-generated code. A future paid adapter must report verifiable usage/cost, persist failures, and be the only allowed billing path. No background scheduler or unattended AI investment operation is enabled.
